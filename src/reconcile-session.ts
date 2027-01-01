/**
 * Per-session reconcile — one session's maintenance pass, extracted from the
 * host sweep so it can run per key instead of only inside the global tick.
 * `reconcileSession(sessionId)` is the `ReconcileFn` shape from
 * src/reconcile.ts: level-triggered, reads current state, a missing session
 * is a clean no-op, and a closed session only has its leftover inbound mail
 * retired (see "stuck inbound retirement" below).
 *
 * Stuck / idle detection (replaces the old IDLE_TIMEOUT setTimeout + 10-min
 * heartbeat threshold):
 *
 *   If the container isn't running and a 'processing' row is left over (it
 *   crashed, or a restart killed it mid-turn), the trigger is still 'pending'.
 *   When it is due, this pass wakes a fresh container; the runner's startup
 *   cleanup drops the stale claim and the turn runs again, with no try
 *   charged. Only when no container starts (the wake is held or fails) does
 *   the pass reset the row itself: backoff + tries++.
 *
 *   If the container IS running:
 *     1. Absolute ceiling: heartbeat age > max(30 min, current_bash_timeout)
 *        → kill. Covers the "alive but silent for 30 min" case. Extended
 *        only while Bash is declared as running longer, honouring the
 *        user's own timeout directive. A turn in flight is then requeued
 *        exactly as in 2 (backoff + tries++, 'failed' after MAX_TRIES); an
 *        idle container has nothing to requeue. When no heartbeat file
 *        exists yet, falls back to the tracked container spawn time so a
 *        container that goes idle without ever
 *        reaching an SDK event —
 *        and so never writes a heartbeat — still ages out instead of
 *        living forever (see decideStuckAction's grace-period comment).
 *
 *        Deferred while there is fresh work: a message claimed within the
 *        claim tolerance, or due unclaimed messages that all arrived within
 *        it, so a new message does not stop the container about to answer it.
 *
 *     2. Message-scoped stuck: for each 'processing' row, tolerance =
 *        max(60s, current_bash_timeout_ms_if_Bash_running). If
 *        (claim_age > tolerance) AND (heartbeat_mtime <= status_changed)
 *        → kill + reset this message + tries++. Semantics: "container
 *        claimed a message and went quiet past tolerance since the claim."
 */
import fs from 'fs';

import { getSessionClaim } from './db/coordination.js';
import { getSession, isTaskThread, updateSession } from './db/sessions.js';
import { getAgentGroup } from './db/agent-groups.js';
import { getSourceFor } from './db/a2a-session-sources.js';
import { ABSOLUTE_CEILING_MS_RAW, CLAIM_STUCK_MS_RAW } from './config.js';
import { log } from './log.js';
import {
  heartbeatMtimeMs,
  openInboundDb,
  openOutboundDb,
  openOutboundDbRw,
  withExistingMailboxSession,
  writeSessionMessage,
} from './session-manager.js';
import {
  claudeMdStaleForSession,
  getContainerStartedAtMs,
  hasHostRuntime,
  isContainerRunning,
  killContainer,
  mayHaveUnregisteredContainer,
  recomposeAndUpdateHash,
} from './container-runner.js';
import { hostGpuPassthroughApplied } from './drivers/index.js';
import { checkGpuProbe } from './gpu-probe-check.js';
import { requestWake } from './request-wake.js';
import type { Session } from './types.js';
import { getAgentMailbox, type ContainerState, type InboundMailbox, type OutboundMailbox } from './mailbox/index.js';
import type { MailboxReclaimResult } from './mailbox/types.js';
// Raw SQLite handles for the one host path the mailbox surface does not cover:
// the a2a bounce/redrive sweep reads and clears 'bounced-*' processing_ack rows,
// a status the MailboxSession ProcessingStatus union cannot express.
import type { SessionDbHandle } from './mailbox/sqlite/session-db.js';
import {
  deleteBouncedClaims,
  getBouncedClaims,
  getBouncedTriggerRow,
  getIdleBounceSince,
  markMessageFailed,
  retryWithBackoff,
  rollBackHotJournal,
} from './mailbox/sqlite/session-db.js';
import { inboundDbPath, outboundDbPath } from './mailbox/sqlite/paths.js';
import { _resetSweepStatsForTesting, sweepStats } from './sweep-stats.js';

const DAY_MS = 24 * 60 * 60 * 1000;

// One global env override per timer, read once at host start like every other
// NANOCLAW_* setting. Anything that is not a whole number of ms inside
// [min, 24 h] is refused with a warning and the built-in default is used.
function envOverrideMs(name: string, raw: string, defaultMs: number, minMs: number): number {
  if (raw === '') return defaultMs;
  const parsed = /^\d+$/.test(raw) ? Number(raw) : NaN;
  if (Number.isNaN(parsed) || parsed < minMs || parsed > DAY_MS) {
    log.warn(`Ignoring ${name}=${raw}: expected an integer between ${minMs} and ${DAY_MS} ms; using ${defaultMs}`);
    return defaultMs;
  }
  return parsed;
}

// Absolute idle ceiling for a running container. If the heartbeat file hasn't
// been touched in this long, the container is either stuck or doing genuinely
// nothing — kill and restart on the next inbound. Respects CONTAINER_TIMEOUT
// from the process env (default 30 min); NANOCLAW_ABSOLUTE_CEILING_MS
// (60 s .. 24 h) overrides it.
export const ABSOLUTE_CEILING_MS = envOverrideMs(
  'NANOCLAW_ABSOLUTE_CEILING_MS',
  ABSOLUTE_CEILING_MS_RAW,
  parseInt(process.env.CONTAINER_TIMEOUT || '1800000', 10),
  60 * 1000,
);
// A session that never goes ABSOLUTE_CEILING_MS without work (an hourly task, a
// busy chat) keeps one container for days. That container runs the agent-runner
// code it started with and never gets the host's container-down maintenance
// (mailbox space reclaim, bounce redrive). So a container older than
// CONTAINER_MAX_AGE_MS is stopped between turns: no claim in flight, no tool
// running, and no SDK event for RECYCLE_QUIET_MS, which is past the runner's
// 20-minute idle end. The next due message starts a fresh container.
export const CONTAINER_MAX_AGE_MS = DAY_MS;
export const RECYCLE_QUIET_MS = 30 * 60 * 1000;
// Stuck tolerance window applied per 'processing' claim — "did we see any
// signs of life since this message was claimed?" Override with
// NANOCLAW_CLAIM_STUCK_MS (10 s .. 24 h).
export const CLAIM_STUCK_MS = envOverrideMs('NANOCLAW_CLAIM_STUCK_MS', CLAIM_STUCK_MS_RAW, 60 * 1000, 10 * 1000);
const MAX_TRIES = 5;
const BACKOFF_BASE_MS = 5000;

// --- a2a bounce-redrive budgets (see redriveBouncedA2a) ------------------
// A bounced a2a handoff (recipient turn errored on a transient/unknown provider
// fault) is re-armed on its OWN budget, separate from the generic MAX_TRIES
// path above — a transient auth outage can last far longer than the ~2.5 min
// the generic path allows, so these ceilings are deliberately much larger.
// 'bounced-transient' (known outage signature) gets the long budget;
// 'bounced-unknown' (isError but unrecognized) gets a short one so a truly
// permanent failure that dodged the denylist cannot hide for hours.
const A2A_MAX_TRIES = 12;
const A2A_UNKNOWN_MAX_TRIES = 2;
const A2A_BACKOFF_BASE_MS = 60_000; // 1 min, doubling …
const A2A_BACKOFF_CAP_MS = 3_600_000; // … capped at 1h per step (multi-hour total).
// A bounced task run (channel_type is not 'agent') gets a short budget with the
// same backoff (1, 2, 4 min), then fails, because a recurring series does not
// advance while its row waits. Mirrors TASK_BOUNCE_MAX_TRIES in the agent-runner,
// which fails the row itself once its `tries` reaches the cap.
const TASK_BOUNCE_MAX_TRIES = 3;
// Only a stopped container's bounce can be redriven (the redrive writes the
// container's outbound.db), so an idle container that has held a bounce this
// long is stopped instead of parking the row until the absolute ceiling.
const BOUNCED_IDLE_STOP_MS = 2 * 60_000;

// --- quiet-session skip -------------------------------------------------------
// A tick reconciles every active session with synchronous SQLite work (two DB
// opens, ack sync, due count, recurrence, SLA — ~8 ms each). At ~2,600 active
// sessions that is ~21 s of blocked JS thread per tick, measured with a CPU
// profile on prod 2026-09-27; the bursts starved the OneCLI spawn timeout and
// GitHub's webhook deadline. Nearly all of those sessions are quiet: no
// container, no file change since the last pass, no scheduled row coming due.
// Remember what the last full pass saw and skip such a session for the price
// of two stat() calls.
//
// Skipping is a latency choice, never a correctness one:
//   - any inbound/outbound write moves an mtime → full pass on the next tick
//     (the router's own writes also enqueue the session explicitly);
//   - a scheduled row becomes due with NO write → `nextDueAtMs`, read on the
//     last full pass, forces the pass when its time comes;
//   - a running container is never skipped (its SLA check is time-based);
//   - a full pass runs at least every QUIET_FULL_PASS_MS regardless.
export const QUIET_FULL_PASS_MS = 10 * 60_000;

export interface QuietSnapshot {
  inboundMtimeMs: number;
  outboundMtimeMs: number;
  /** Epoch ms of the earliest scheduled row; +Infinity when none. */
  nextDueAtMs: number;
  passAtMs: number;
}

const quietSessions = new Map<string, QuietSnapshot>();

export function _resetQuietSessionsForTesting(): void {
  quietSessions.clear();
  _resetSweepStatsForTesting();
}

/** Pure decision: can this pass be skipped given what the last full pass recorded? */
export function shouldSkipQuietSession(
  prev: QuietSnapshot | undefined,
  inboundMtimeMs: number,
  outboundMtimeMs: number,
  nowMs: number,
): boolean {
  if (!prev) return false;
  // A missing file is never "quiet" — let the full pass see (and log) it.
  if (inboundMtimeMs === 0 || outboundMtimeMs === 0) return false;
  if (inboundMtimeMs !== prev.inboundMtimeMs || outboundMtimeMs !== prev.outboundMtimeMs) return false;
  if (nowMs >= prev.nextDueAtMs) return false;
  if (nowMs - prev.passAtMs >= QUIET_FULL_PASS_MS) return false;
  return true;
}

function fileMtimeMs(p: string): number {
  try {
    return fs.statSync(p).mtimeMs;
  } catch {
    return 0;
  }
}

/**
 * Parse a timestamp that may be in SQLite datetime('now') format
 * ("YYYY-MM-DD HH:MM:SS", always UTC but missing indicator) or
 * ISO 8601 ("...T...Z"). Date.parse treats space-separated strings
 * as local time — this normalises to UTC first.
 */
export function parseSqliteUtc(s: string): number {
  // SQLite TIMESTAMP columns store UTC without a timezone marker.
  // Date.parse treats timezoneless ISO strings as local time, so on non-UTC
  // hosts every timestamp looks (TZ offset) hours stale — leading to
  // spurious kill-claim decisions on freshly-claimed messages. Append "Z"
  // when no zone marker is present so Date.parse interprets as UTC.
  if (/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(s)) {
    return Date.parse(s.replace(' ', 'T') + 'Z');
  }
  return Date.parse(/[zZ]|[+-]\d{2}:?\d{2}$/.test(s) ? s : s + 'Z');
}

export type StuckDecision =
  | { action: 'ok' }
  | { action: 'kill-ceiling'; heartbeatAgeMs: number; ceilingMs: number }
  | { action: 'kill-claim'; messageId: string; claimAgeMs: number; toleranceMs: number }
  | { action: 'recycle-aged'; containerAgeMs: number; quietMs: number };

/**
 * Pure decision for whether a running container should be killed this sweep
 * tick. Inputs are all deterministic; filesystem and mailbox reads happen in the
 * caller.
 */
export function decideStuckAction(args: {
  now: number;
  heartbeatMtimeMs: number; // 0 when heartbeat file absent
  containerStartedAtMs?: number; // fallback when heartbeat file absent
  containerState: ContainerState | null;
  claims: Array<{ messageId: string; statusChanged: string }>;
  /** Due trigger messages the container has not claimed yet. */
  unclaimedDue?: Array<{ messageId: string; dueSince: string }>;
}): StuckDecision {
  const { now, heartbeatMtimeMs, containerStartedAtMs, containerState, claims, unclaimedDue = [] } = args;
  const declaredBashMs = bashTimeoutMs(containerState);
  const tolerance = Math.max(CLAIM_STUCK_MS, declaredBashMs ?? 0);
  const isFresh = (iso: string): boolean => {
    const at = parseSqliteUtc(iso);
    if (Number.isNaN(at)) return false;
    const age = now - at;
    return age >= 0 && age <= tolerance;
  };

  // Ceiling check prefers the heartbeat file's mtime. A freshly-spawned
  // container hasn't had any SDK activity yet so no heartbeat file exists —
  // if we treated that as infinitely stale we'd kill every container within
  // seconds of spawn. But "no heartbeat file" isn't only a spawn-grace-period
  // signal: a container can also finish its one turn (or find nothing to do)
  // without its poll loop ever reaching an SDK event, in which case a
  // heartbeat file is never created for the rest of that container's life,
  // and it sits alive-but-idle forever, immune to this check. Falling back
  // to the container's spawn timestamp gives fresh spawns the same grace
  // period as before (age starts at ~0) while still aging out a
  // container that never ticks. Genuinely-dead containers that never wrote a
  // heartbeat AND have no session record are caught by the separate
  // "container process not running" cleanup path, not here. If a fresh
  // container is hanging at the gate (claimed a message but never did
  // anything) the claim-stuck check below handles it independently of this
  // fallback.
  const effectiveHeartbeatMs = heartbeatMtimeMs !== 0 ? heartbeatMtimeMs : (containerStartedAtMs ?? 0);
  if (effectiveHeartbeatMs !== 0) {
    const heartbeatAge = now - effectiveHeartbeatMs;
    const ceiling = Math.max(ABSOLUTE_CEILING_MS, declaredBashMs ?? 0);
    // Fresh work defers the ceiling. All unclaimed messages must be fresh, so
    // new arrivals cannot keep alive a container that is not picking work up.
    const freshWork =
      claims.some((c) => isFresh(c.statusChanged)) ||
      (unclaimedDue.length > 0 && unclaimedDue.every((m) => isFresh(m.dueSince)));
    if (heartbeatAge > ceiling && !freshWork) {
      return { action: 'kill-ceiling', heartbeatAgeMs: heartbeatAge, ceilingMs: ceiling };
    }
  }

  for (const claim of claims) {
    const claimedAt = parseSqliteUtc(claim.statusChanged);
    if (Number.isNaN(claimedAt)) continue;
    const claimAge = now - claimedAt;
    if (claimAge <= tolerance) continue;
    if (heartbeatMtimeMs > claimedAt) continue;
    return { action: 'kill-claim', messageId: claim.messageId, claimAgeMs: claimAge, toleranceMs: tolerance };
  }

  const containerAgeMs = containerStartedAtMs === undefined ? 0 : now - containerStartedAtMs;
  const quietMs = effectiveHeartbeatMs === 0 ? 0 : now - effectiveHeartbeatMs;
  if (
    containerAgeMs >= CONTAINER_MAX_AGE_MS &&
    claims.length === 0 &&
    !containerState?.currentTool &&
    quietMs >= RECYCLE_QUIET_MS
  ) {
    return { action: 'recycle-aged', containerAgeMs, quietMs };
  }

  return { action: 'ok' };
}

/** A per-task session with no live tasks and no running container is spent → close it. */
export function shouldCloseTaskSession(
  threadId: string | null,
  containerRunning: boolean,
  liveTaskCount: number,
): boolean {
  return isTaskThread(threadId) && !containerRunning && liveTaskCount === 0;
}

/**
 * Reconcile one session against current state. A missing session is a no-op;
 * a closed one only has its leftover inbound mail retired.
 */
export async function reconcileSession(sessionId: string): Promise<void> {
  const session = await getSession(sessionId);
  if (!session) return;
  if (session.status === 'closed') {
    await retireClosedSessionMail(session);
    return;
  }
  await reconcileActiveSession(session);
}

// --- stuck inbound retirement ------------------------------------------------
// A pending trigger row that nothing will consume keeps its session "due" for
// good: the sweep wakes the session for it after every container exit, and an
// operator scan counts it as stuck work. Two kinds of row reach that state, and
// the host retires both through markMessageFailed, the same `failed` status
// the claim-retry budget ends in. Every select in the wake path (countDueMessages,
// getNextDueAt, the runner's getPendingMessages) and the retry paths
// (getMessageForRetry, getBouncedTriggerRow) reads `pending` only, so a failed
// row is never redriven.
//
//   - passed over: an active session's runner kept consuming newer work for
//     STUCK_INBOUND_PASSED_OVER_MS after the row fell due and never took it.
//     Prod 2026-11-16: a late `ask_user_question` answer (47 days) and a
//     hand-written recompose ping (160 days), both `system` rows stored as
//     triggers, which the runner's poll loop never reads.
//   - session closed: a closed session never runs again (wakeContainer refuses
//     it), so its pending trigger rows can only ever be dead. Retired, not
//     moved to a live session for the thread: a closed session is final by
//     design (an admin's runaway Stop, a spent task session, a gh-thread merge
//     whose rows were already copied into the canonical session), so moving
//     the mail would undo the Stop or deliver the merged rows twice. The host
//     never reopens a session: every lookup that routes new mail
//     (findSessionForAgent, findSessionByAgentThread, findSystemSession, the
//     a2a reply target) takes active sessions only, so the next message for
//     the thread starts a new session. A row still reaches a closed session
//     when its writer resolved the session just before the close, so a row is
//     retired only once it has been due for CLOSED_SESSION_MAIL_MIN_AGE_MS.
//
// Neither touches a paused group: its mail waits for the unpause.

/**
 * How long a session's runner may pass over a due trigger row, while it goes
 * on consuming newer work, before the host retires the row. On prod
 * (2026-11-16) every active session in an unpaused group was either passed
 * over by 0 days (nothing newer consumed: held by a cost stop, or simply
 * waiting) or by 47+ days (the two system rows above). A week sits far above
 * any legitimate skip — the runner reads an on-wake row only on a fresh
 * container's first poll, and an on-wake notice is always written just before
 * the kill that makes the next poll a first one — and still clears a stuck
 * row within a week.
 */
export const STUCK_INBOUND_PASSED_OVER_MS = 7 * DAY_MS;

/**
 * How long a trigger row must have been due in a closed session before the
 * host retires it. The host itself writes rows into a session as it closes:
 * consider a spent task session whose CLAUDE.md went stale. One reconcile pass
 * runs refreshStaleClaudeMd, which kills the container and writes a
 * `claudemd-refresh` notice due in 5 s; the container exits at once, and the
 * next pass, with nothing yet due and no live task, closes the session. On
 * prod (2026-11-16) 41 of the 401 closed-session rows were such late arrivals,
 * all under a day old; none was between 1 and 7 days old, and the rest were
 * older than 7 days. A week therefore leaves the backlog's count unchanged
 * while giving an operator a full week, weekends included, to recover a
 * session that was closed by mistake before its mail is retired.
 */
export const CLOSED_SESSION_MAIL_MIN_AGE_MS = 7 * DAY_MS;

export type InboundRetireReason = 'passed-over' | 'session-closed';

/**
 * Retire this session's pending trigger rows that nothing will consume, and
 * log one line per row with the reason. Returns how many were retired.
 *
 * For `passed-over`, only rows the runner has passed over for
 * STUCK_INBOUND_PASSED_OVER_MS, and never a row with a processing_ack: a
 * `processing` or `bounced-*` claim belongs to the claim-retry and a2a-redrive
 * budgets, which end in `failed` themselves. For `session-closed`, every
 * pending trigger row due for CLOSED_SESSION_MAIL_MIN_AGE_MS, claimed or not:
 * a closed session has no runner and the sweep runs no redrive for it, so a
 * claim left there is as dead as the row.
 */
export function retireStuckInbound(
  mailbox: Pick<InboundMailbox, 'getPendingTriggerRows' | 'markMessageFailed'> &
    Pick<OutboundMailbox, 'getAckedMessageIds'>,
  session: Pick<Session, 'id' | 'agent_group_id'>,
  reason: InboundRetireReason,
): number {
  if (!mailbox.getPendingTriggerRows) return 0;
  const rows =
    reason === 'passed-over'
      ? mailbox.getPendingTriggerRows({ passedOverMs: STUCK_INBOUND_PASSED_OVER_MS })
      : mailbox.getPendingTriggerRows({ dueForMs: CLOSED_SESSION_MAIL_MIN_AGE_MS });
  if (rows.length === 0) return 0;
  let claimed = new Set<string>();
  if (reason === 'passed-over') {
    if (!mailbox.getAckedMessageIds) return 0;
    claimed = mailbox.getAckedMessageIds(rows.map((row) => row.id));
  }
  let retired = 0;
  for (const row of rows) {
    if (claimed.has(row.id)) continue;
    mailbox.markMessageFailed(row.id);
    retired++;
    log.warn('Retired stuck inbound message', {
      sessionId: session.id,
      agentGroupId: session.agent_group_id,
      messageId: row.id,
      kind: row.kind,
      dueAt: row.dueAt,
      reason,
    });
  }
  return retired;
}

// When the sweep's closed-session scan (host-sweep.ts) should next enqueue a
// closed session this process has already checked: never again once its
// pending trigger rows are all retired, or else once the earliest-due remaining
// row has been due for CLOSED_SESSION_MAIL_MIN_AGE_MS. A session missing from the map is
// checked on the next scan, and a later write into a closed session enqueues
// it again through the mail-write feed.
const closedMailNextCheckMs = new Map<string, number>();

/** Closed-session ids the scan should enqueue at `now`: those unchecked or due a recheck, at most `limit`. */
export function unretiredClosedSessions(closedIds: readonly string[], limit: number, now = Date.now()): string[] {
  const out: string[] = [];
  for (const id of closedIds) {
    if (out.length >= limit) break;
    if (!((closedMailNextCheckMs.get(id) ?? 0) > now)) out.push(id);
  }
  return out;
}

export function _resetClosedMailForTesting(): void {
  closedMailNextCheckMs.clear();
}

/**
 * Retire a closed session's leftover pending trigger rows that have been due
 * for CLOSED_SESSION_MAIL_MIN_AGE_MS (reason `session-closed`), and schedule
 * the scan's next look for when the earliest-due remaining row is old enough.
 * Skipped, and left for a later pass, while the group is paused or a container
 * for the session is still running — that container could still claim a row.
 * Acks the runner already wrote are applied first, so a row it consumed is
 * recorded `completed`, not retired.
 */
async function retireClosedSessionMail(session: Session): Promise<void> {
  const agentGroup = await getAgentGroup(session.agent_group_id);
  if (!agentGroup) {
    closedMailNextCheckMs.set(session.id, Number.POSITIVE_INFINITY);
    return;
  }
  if (agentGroup.paused || isContainerRunning(session.id)) return;
  try {
    let nextCheckMs = Number.POSITIVE_INFINITY;
    await withExistingMailboxSession(agentGroup.id, session.id, (mailbox) => {
      // Most closed sessions hold nothing; check before opening outbound.db.
      if (!mailbox.getPendingTriggerRows?.().length) return;
      mailbox.applyProcessingAcks(mailbox.getTerminalProcessingAcks());
      retireStuckInbound(mailbox, session, 'session-closed');
      for (const row of mailbox.getPendingTriggerRows?.() ?? []) {
        nextCheckMs = Math.min(nextCheckMs, parseSqliteUtc(row.dueAt) + CLOSED_SESSION_MAIL_MIN_AGE_MS);
      }
    });
    closedMailNextCheckMs.set(session.id, nextCheckMs);
    // eslint-disable-next-line no-catch-all/no-catch-all -- one unreadable mailbox must not fail the pass; left unretired, the next scan retries it
  } catch (err) {
    log.error('Closed-session mail retirement failed', { sessionId: session.id, err });
  }
}

async function reconcileActiveSession(session: Session, afterRecovery = false): Promise<void> {
  const agentGroup = await getAgentGroup(session.agent_group_id);
  if (!agentGroup) return;

  // Quiet-session skip (see QUIET_FULL_PASS_MS above). Mtimes are read BEFORE
  // the pass so a write the pass itself makes shows up as a change next tick —
  // one extra pass, never a missed one.
  const inboundMtimeMs = fileMtimeMs(inboundDbPath(agentGroup.id, session.id));
  const outboundMtimeMs = fileMtimeMs(outboundDbPath(agentGroup.id, session.id));
  if (
    !isContainerRunning(session.id) &&
    shouldSkipQuietSession(quietSessions.get(session.id), inboundMtimeMs, outboundMtimeMs, Date.now())
  ) {
    sweepStats.quietSkips++;
    return;
  }
  sweepStats.fullPasses++;
  quietSessions.delete(session.id);

  try {
    // A container killed mid-write (the CLAUDE.md restart below, an OOM, a host
    // restart) can leave a hot journal beside outbound.db, which every read-only
    // host read then fails on; the session would never be woken, because the
    // container this pass starts is the only other writer. With no container
    // that can be writing, the host is the one writer, so it rolls the journal
    // back first.
    if (!isContainerRunning(session.id)) await recoverOutboundJournal(session);

    // Runaway detection (non-blocking). NEVER stops the session — on a fresh
    // runaway episode it only surfaces an admin card; a human clicking Stop is
    // the only thing that ends the session. Module-gated: no-op when the
    // runaway module isn't installed.
    // MODULE-HOOK:runaway-detect:start
    await checkRunawayForSession(session, agentGroup.id);
    // MODULE-HOOK:runaway-detect:end

    // GPU probe vs applied passthrough: warn once per container start when the
    // host passed the GPU through but the container measured none.
    if (isContainerRunning(session.id)) checkGpuProbeForSession(session, agentGroup.id);

    // Critique-gate escalation: a session that hit the gate's denial cap
    // writes .claude/critique-escalation.json (host-visible — /workspace is
    // the session-dir mount); turn a fresh request into an admin approval
    // card. Non-blocking and module-gated like runaway.
    // MODULE-HOOK:critique-escalation:start
    try {
      const { checkCritiqueEscalation } = await import('./modules/critique-escalation/index.js');
      await checkCritiqueEscalation(session);
    } catch (err) {
      log.debug('critique escalation check skipped', { sessionId: session.id, err });
    }
    // MODULE-HOOK:critique-escalation:end

    // CLAUDE.md staleness: this session's composed document changed since its
    // container spawned (skills/overlays/instructions edited) → restart so spawn
    // republishes it. Runs per session, sharing this session's queue key with the
    // SLA check below, because the recompose → kill → notify triple is not
    // idempotent: as a global singleton it could interleave with that check
    // killing the same container and deliver the notice twice.
    //
    // Session history survives in the inbound/outbound DBs — the agent picks up
    // where it left off with updated instructions. No /clear: that wipes
    // conversation context and causes amnesia.
    await refreshStaleClaudeMd(session);

    // Reclaim bounced claims BEFORE the due-count/wake below. Ordering is
    // load-bearing, and the reason is subtle:
    //
    // A `bounced-*` processing_ack hides its message from the container's poll
    // (getPendingMessages filters on ackedIds) while messages_in stays
    // 'pending'. The container's own startup cleanup only clears
    // status='processing' (clearStaleProcessingAcks), so a container restart can
    // never reclaim a bounced row — only this path can.
    //
    // Left after the wake, it was unreachable in EVERY state: container up =>
    // the !alive gate skips it; container down => the wake sees the still-due
    // hidden message, spawns a container, and `alive` flips true before the
    // reset path is reached. The message that needs healing is exactly what
    // arms the wake that suppresses the healing. Observed in prod
    // 2026-07-17..08-04: a `*/5` task frozen 18 days behind one
    // bounced-transient ack, tries stuck at 0, while the container truthfully
    // logged "0 pending" on every poll.
    //
    // Still gated on the container being down: this DELETEs from outbound.db,
    // and exactly-one-writer per file is the invariant that makes the two-DB
    // split safe. Runs OUTSIDE the mailbox session below so its raw handles
    // never contend with the ones that session holds open on the same files.
    if (!isContainerRunning(session.id)) {
      redriveBouncedA2aForSession(session);
    } else {
      stopIdleContainerHoldingBounce(session);
    }

    let dueCount = 0;
    let shouldWake = false;
    let nextDueAt: string | null | undefined;
    const exists = await withExistingMailboxSession(agentGroup.id, session.id, async (mailbox) => {
      mailbox.applyProcessingAcks(mailbox.getTerminalProcessingAcks());
      // Before the due count, so a row the runner keeps passing over stops
      // arming a wake in this same pass.
      if (!agentGroup.paused) retireStuckInbound(mailbox, session, 'passed-over');
      dueCount = mailbox.countDueMessages();
      shouldWake = dueCount > 0 && !isContainerRunning(session.id);
      if (!shouldWake) {
        await maintainSessionMailbox(mailbox, session, agentGroup.id);
        // Read after maintenance: recurrence may have just armed the next row.
        // And if maintenance itself left something due right now (a stuck
        // row reset to pending), do not snapshot — the next tick must wake it.
        nextDueAt = mailbox.countDueMessages() > 0 ? undefined : mailbox.nextDueAt?.();
      }
      return true;
    });
    if (!exists) return;

    if (!shouldWake) {
      // Only a mailbox that can report its next timer may be skipped later;
      // a session with a live container is re-checked every tick regardless.
      if (nextDueAt !== undefined && !isContainerRunning(session.id)) {
        quietSessions.set(session.id, {
          inboundMtimeMs,
          outboundMtimeMs,
          nextDueAtMs: nextDueAt ? parseSqliteUtc(nextDueAt) : Number.POSITIVE_INFINITY,
          passAtMs: Date.now(),
        });
      }
      return;
    }

    // Waking refreshes routing through the mailbox. Keep it outside the
    // session transaction so serialized implementations do not re-enter
    // themselves while the sweep still owns the session.
    log.info('Waking container for due messages', { sessionId: session.id, count: dueCount });
    await requestWake(session, 'due-message');

    await withExistingMailboxSession(agentGroup.id, session.id, async (mailbox) => {
      await maintainSessionMailbox(mailbox, session, agentGroup.id);
    });
  } catch (err) {
    if (!afterRecovery && (await recoverResidue(err, agentGroup.id, session))) {
      // Read cleanly now: run the sweep once more so due messages wake this tick.
      await reconcileActiveSession(session, true);
      return;
    }
    log.error('Session mailbox sweep failed', {
      agentGroupId: agentGroup.id,
      sessionId: session.id,
      err,
    });
  }
}

/**
 * A container killed mid-write can leave residue that makes every host read of
 * the session fail (for SQLite, a hot outbound journal). The failure comes
 * before the due-message count, so without this the session would never be
 * woken, and its messages and tasks would wait for an unrelated inbound
 * message (upstream #4056). Clears it through the mailbox's writable path
 * (the one deleteOrphanProcessingClaims already uses) only while no runtime
 * can be writing it (`mayHaveUnregisteredContainer`). The error itself proves
 * nothing: where file locks do not cross the VM (Docker Desktop), a live
 * container mid-write reads the same as a dead one, and clearing its journal
 * corrupts the database. Spawns nothing. Never throws; true when residue was
 * cleared.
 */
async function recoverResidue(err: unknown, agentGroupId: string, session: Session): Promise<boolean> {
  try {
    if (!getAgentMailbox().isRecoverableResidue?.(err)) return false;
    if (await mayHaveUnregisteredContainer(session.id)) return false;
    const recovered = await withExistingMailboxSession(agentGroupId, session.id, (mailbox) => {
      // Checked again with no await before the writable open: a wake may have
      // started a spawn while the mailbox session opened.
      if (!mailbox.recoverResidue || hasHostRuntime(session.id)) return false;
      mailbox.recoverResidue();
      return true;
    });
    if (!recovered) return false;
    log.warn('Cleared crash residue in session storage', { agentGroupId, sessionId: session.id });
    return true;
  } catch (recoveryErr) {
    log.error('Session storage recovery failed', { agentGroupId, sessionId: session.id, err: recoveryErr });
    return false;
  }
}

async function maintainSessionMailbox(
  mailbox: InboundMailbox & OutboundMailbox,
  session: Session,
  agentGroupId: string,
): Promise<void> {
  const alive = isContainerRunning(session.id);
  if (alive) {
    await enforceRunningContainerSla(mailbox, mailbox, session, agentGroupId);
  }
  // Not registered is not the same as not running: a container that survived a
  // host restart still owns its claims until it is adopted or gone. Taking them
  // would run its message twice, and the delete writes to a database it may be
  // writing. Asked only when there is a claim to clear.
  if (!alive && mailbox.getProcessingClaims().length > 0 && !(await mayHaveUnregisteredContainer(session.id))) {
    // A wake may have started during the await; its container cleans up at start.
    if (!hasHostRuntime(session.id)) {
      resetStuckProcessingRows(mailbox, mailbox, session, 'container not running');
    }
  }

  // MODULE-HOOK:scheduling-recurrence:start
  const { handleRecurrence } = await import('./modules/scheduling/recurrence.js');
  await handleRecurrence(mailbox, session);
  // MODULE-HOOK:scheduling-recurrence:end

  if (isTaskThread(session.thread_id)) {
    const spent = () =>
      shouldCloseTaskSession(session.thread_id, isContainerRunning(session.id), mailbox.countLiveTasks());
    // Nothing sweeps a closed session, so closing it under a survivor of a host
    // restart would leave that container unsupervised.
    if (
      spent() &&
      !(await mayHaveUnregisteredContainer(session.id)) &&
      // A wake may have started, or a task been added, during the await.
      !hasHostRuntime(session.id) &&
      spent()
    ) {
      await updateSession(session.id, { status: 'closed' });
      log.info('Closed spent task session', { sessionId: session.id, threadId: session.thread_id });
    }
  }

  // MODULE-HOOK:cross-session-echo-prune:start
  try {
    const { pruneEchoBacklog } = await import('./modules/cross-session-context/index.js');
    const pruned = pruneEchoBacklog(mailbox);
    if (pruned > 0) log.info('Pruned session-echo backlog', { sessionId: session.id, pruned });
  } catch (err) {
    log.error('Echo backlog prune failed', { sessionId: session.id, err });
  }
  // MODULE-HOOK:cross-session-echo-prune:end

  expireOrphanedCliResponses(mailbox, session);

  gcMailboxHistory(mailbox, session);

  await reclaimMailboxSpace(mailbox, session);
}

// --- orphaned ncl replies ------------------------------------------------------
// The in-container `ncl` polls its own inbound.db for `cli-resp-<requestId>` and
// gives up after NCL_RESPONSE_TIMEOUT_MS (container/agent-runner/src/cli/
// timeout.ts — no shared modules across the runtime split, so it is mirrored
// here and pinned by reconcile-session.cli-orphans.test.ts). A reply written
// after its requester gave up stays `pending` forever (prod 2026-10-16: 412
// rows in the Orchestrator session). Past the poll window plus a margin no live
// requester can read it, so the host — inbound.db's only writer — closes it.
export const CONTAINER_NCL_RESPONSE_TIMEOUT_MS = 30_000;
export const CLI_RESPONSE_ORPHAN_MARGIN_MS = 5 * 60_000;
export const CLI_RESPONSE_ORPHAN_MS = CONTAINER_NCL_RESPONSE_TIMEOUT_MS + CLI_RESPONSE_ORPHAN_MARGIN_MS;

export function expireOrphanedCliResponses(
  mailbox: Pick<InboundMailbox, 'expireOrphanedCliResponses'>,
  session: Pick<Session, 'id'>,
  nowMs: number = Date.now(),
): number {
  if (!mailbox.expireOrphanedCliResponses) return 0;
  try {
    const closed = mailbox.expireOrphanedCliResponses(new Date(nowMs - CLI_RESPONSE_ORPHAN_MS).toISOString());
    if (closed > 0) {
      log.info('Closed orphaned ncl replies', { sessionId: session.id, closed, olderThanMs: CLI_RESPONSE_ORPHAN_MS });
    }
    return closed;
  } catch (err) {
    log.warn('Closing orphaned ncl replies failed — will retry next pass', { sessionId: session.id, err });
    return 0;
  }
}

// --- mailbox history GC --------------------------------------------------------
// The host owns inbound.db, so the host prunes it: consumed system frames
// (cli_response & co.) and orphan `delivered` rows older than the retention
// window. Conversation rows — chat/task/webhook — are never pruned, nor is
// anything pending/processing/paused, nor the newest row (seq allocation). Once
// a day per session, on a full pass — cheap, and the write it makes simply
// costs one extra full pass the next tick. The runner prunes its own
// outbound.db on start (sqliteGcOutboundHistory). Together they cap what used
// to grow without bound (2.6 GB of cli_response rows in one session on prod,
// 2026-09-26; a 790 MB Orchestrator inbound.db on 2026-10-16).
//
// ON by default since 2026-10-16 (30 days — the same boundary the idle-session
// sweep uses). The 2026-09-28 off-by-default decision protected open issue/PR
// chains, which live in the conversation rows this GC never touches; only
// consumed system frames age out. NANOCLAW_MAILBOX_RETENTION_DAYS overrides;
// 0 turns GC (and the free-page reclaim below) off entirely. The runner reads
// the same variable with the same default (agent-runner poll-loop.ts).
export const DEFAULT_MAILBOX_RETENTION_DAYS = 30;

export function resolveMailboxRetentionDays(
  raw: string | undefined = process.env.NANOCLAW_MAILBOX_RETENTION_DAYS,
): number {
  if (raw === undefined || raw.trim() === '') return DEFAULT_MAILBOX_RETENTION_DAYS;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0) return DEFAULT_MAILBOX_RETENTION_DAYS;
  return n;
}

export const MAILBOX_RETENTION_DAYS = resolveMailboxRetentionDays();

// Consumed `ncl` replies keep a much shorter window. The requester reads its
// reply once, so a consumed reply is transport, not history, and a session that
// lists every session several times a day collects gigabytes of them within the
// main window.
// NANOCLAW_CLI_REPLY_RETENTION_HOURS overrides; 0 keeps them for the main window.
export const DEFAULT_CLI_REPLY_RETENTION_HOURS = 24;
export function resolveCliReplyRetentionHours(
  raw: string | undefined = process.env.NANOCLAW_CLI_REPLY_RETENTION_HOURS,
): number {
  if (raw === undefined || raw.trim() === '') return DEFAULT_CLI_REPLY_RETENTION_HOURS;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0) return DEFAULT_CLI_REPLY_RETENTION_HOURS;
  return n;
}
export const CLI_REPLY_RETENTION_HOURS = resolveCliReplyRetentionHours();
const MAILBOX_GC_INTERVAL_MS = 24 * 60 * 60_000;
const lastMailboxGc = new Map<string, number>();

// --- global maintenance budget ---------------------------------------------------
// The per-session interval says how OFTEN one session is cleaned; this says how
// MUCH synchronous cleanup the host does per sweep window across ALL sessions.
// Without it a host restart (empty lastMailboxGc) would make every active
// session due in the first tick and block the event loop — webhooks, delivery,
// the sweep itself — for the sum of their DELETEs. Per window: at most
// MAILBOX_MAINT_MAX_SESSIONS GC/reclaim calls and, once MAILBOX_MAINT_BUDGET_MS
// of measured work is spent, none until the next window. Sessions not reached
// stay due and are picked up on later ticks. Each call is itself bounded (GC:
// chunked deletes; reclaim: 64 MB incremental, or one capped VACUUM).
export const MAILBOX_MAINT_WINDOW_MS = 60_000;
export const MAILBOX_MAINT_MAX_SESSIONS = 3;
export const MAILBOX_MAINT_BUDGET_MS = 400;
// A session seen for the first time (cold start) becomes due at a random point
// in this spread instead of all at once.
export const MAILBOX_GC_COLD_START_SPREAD_MS = 6 * 60 * 60_000;
export const MAILBOX_RECLAIM_COLD_START_SPREAD_MS = 60 * 60_000;

const maintBudget = { windowStart: -Infinity, calls: 0, spentMs: 0 };
let jitter: () => number = Math.random;

function budgetAvailable(now: number): boolean {
  if (now - maintBudget.windowStart >= MAILBOX_MAINT_WINDOW_MS) {
    maintBudget.windowStart = now;
    maintBudget.calls = 0;
    maintBudget.spentMs = 0;
  }
  return maintBudget.calls < MAILBOX_MAINT_MAX_SESSIONS && maintBudget.spentMs < MAILBOX_MAINT_BUDGET_MS;
}

function chargeBudget(ms: number): void {
  maintBudget.calls += 1;
  maintBudget.spentMs += ms;
}

/** Remaining due time for a session; a first sighting is spread over `spreadMs`. */
function dueAt(last: Map<string, number>, id: string, now: number, intervalMs: number, spreadMs: number): number {
  let prev = last.get(id);
  if (prev === undefined) {
    prev = now - intervalMs + Math.floor(jitter() * spreadMs);
    last.set(id, prev);
  }
  return prev + intervalMs;
}

export function _resetMailboxGcForTesting(opts: { jitter?: () => number } = {}): void {
  lastMailboxGc.clear();
  lastMailboxReclaim.clear();
  maintBudget.windowStart = -Infinity;
  maintBudget.calls = 0;
  maintBudget.spentMs = 0;
  jitter = opts.jitter ?? (() => 0);
}

export function gcMailboxHistory(
  mailbox: Pick<InboundMailbox, 'gcHistory'>,
  session: Pick<Session, 'id'>,
  retentionDays: number = MAILBOX_RETENTION_DAYS,
  now: number = Date.now(),
  cliReplyRetentionHours: number = CLI_REPLY_RETENTION_HOURS,
): { systemRows: number; deliveredRows: number; more?: boolean } | null {
  if (!mailbox.gcHistory || retentionDays <= 0) return null;
  if (now < dueAt(lastMailboxGc, session.id, now, MAILBOX_GC_INTERVAL_MS, MAILBOX_GC_COLD_START_SPREAD_MS)) return null;
  if (!budgetAvailable(now)) return null; // stays due; a later tick picks it up
  lastMailboxGc.set(session.id, now);
  const cutoff = new Date(now - retentionDays * 86_400_000).toISOString();
  const cliReplyCutoffIso =
    cliReplyRetentionHours > 0 ? new Date(now - cliReplyRetentionHours * 3_600_000).toISOString() : undefined;
  const started = Date.now();
  try {
    const result = mailbox.gcHistory(cutoff, { cliReplyCutoffIso });
    // Backlog left (chunk budget ran out): due again right away — the global
    // budget, not the 24 h interval, paces the rest.
    if (result.more) lastMailboxGc.set(session.id, now - MAILBOX_GC_INTERVAL_MS);
    if (result.systemRows > 0 || result.deliveredRows > 0) {
      log.info('Mailbox history GC', {
        sessionId: session.id,
        ...result,
        retentionDays,
        cliReplyRetentionHours,
        durationMs: Date.now() - started,
      });
    }
    return result;
  } catch (err) {
    log.warn('Mailbox history GC failed — will retry tomorrow', { sessionId: session.id, err });
    return null;
  } finally {
    chargeBudget(Date.now() - started);
  }
}

// --- inbound.db free-page reclaim ----------------------------------------------
// Deleted rows leave free pages; the file only shrinks when its single writer
// (the host, for inbound.db) vacuums it. Never for outbound.db — that file's
// writer is the container, which reclaims its own on start. Runs only when the
// session is quiet: no container registered here, no durable session claim
// (covers a spawn in flight and a container that survived a host restart but
// is not yet adopted), and nothing due that would wake one. The work itself is
// synchronous, so nothing in this process can spawn the container while it
// runs. At most once per RECLAIM_INTERVAL_MS per session; thresholds and the
// one-time full-VACUUM bound live in mailbox/sqlite/reclaim.ts.
const MAILBOX_RECLAIM_INTERVAL_MS = 60 * 60_000;
const lastMailboxReclaim = new Map<string, number>();

export async function reclaimMailboxSpace(
  mailbox: Pick<InboundMailbox, 'reclaimSpace' | 'countDueMessages'>,
  session: Pick<Session, 'id'>,
  deps: {
    retentionDays?: number;
    now?: number;
    containerRunning?: (sessionId: string) => boolean;
    sessionClaimed?: (sessionId: string) => Promise<boolean>;
  } = {},
): Promise<MailboxReclaimResult | null> {
  const retentionDays = deps.retentionDays ?? MAILBOX_RETENTION_DAYS;
  const now = deps.now ?? Date.now();
  if (!mailbox.reclaimSpace || retentionDays <= 0) return null;
  if (
    now < dueAt(lastMailboxReclaim, session.id, now, MAILBOX_RECLAIM_INTERVAL_MS, MAILBOX_RECLAIM_COLD_START_SPREAD_MS)
  ) {
    return null;
  }
  // A reclaim may be the one-time full VACUUM (seconds, not ms), so it only
  // starts in a window nothing else has used yet.
  if (!budgetAvailable(now) || maintBudget.calls > 0) return null;
  const running = deps.containerRunning ?? isContainerRunning;
  const claimed = deps.sessionClaimed ?? (async (id: string) => Boolean((await getSessionClaim(id))?.claimed_by));
  // Claim lookup is async; re-check the in-process state after it so the
  // synchronous reclaim starts from a fresh "quiet" reading.
  if (running(session.id) || (await claimed(session.id))) return null;
  if (running(session.id) || mailbox.countDueMessages() > 0) return null;
  if (!budgetAvailable(now) || maintBudget.calls > 0) return null; // spent while awaiting the claim
  lastMailboxReclaim.set(session.id, now);
  const started = Date.now();
  try {
    const result = mailbox.reclaimSpace();
    if (result.action === 'incremental' || result.action === 'vacuum') {
      log.info('Mailbox space reclaimed', {
        sessionId: session.id,
        file: 'inbound.db',
        ...result,
        bytesReclaimed: result.fileBytesBefore - result.fileBytesAfter,
      });
    } else if (result.action === 'skipped') {
      // A size/disk skip will not change within the hour; check again tomorrow.
      lastMailboxReclaim.set(session.id, now + 23 * 60 * 60_000);
      log.warn('Mailbox space reclaim skipped', { sessionId: session.id, file: 'inbound.db', ...result });
    }
    return result;
  } catch (err) {
    log.warn('Mailbox space reclaim failed — will retry later', { sessionId: session.id, err });
    return null;
  } finally {
    chargeBudget(Date.now() - started);
  }
}

/**
 * Runaway detection needs the raw outbound handle: it measures turn/output
 * volume straight off `messages_out`, which the mailbox surface does not
 * expose. Read-only, so it is safe alongside a live container.
 */
async function checkRunawayForSession(session: Session, agentGroupId: string): Promise<void> {
  let outDb: SessionDbHandle | null = null;
  try {
    outDb = openOutboundDb(agentGroupId, session.id);
    const [{ checkRunaway }, { runawayCardDeps }] = await Promise.all([
      import('./modules/runaway/detect.js'),
      import('./modules/runaway/index.js'),
    ]);
    await checkRunaway(session, outDb, runawayCardDeps);
  } catch (err) {
    log.debug('runaway detect skipped', { sessionId: session.id, err });
  } finally {
    outDb?.close();
  }
}

/** Read-only GPU probe check; see src/gpu-probe-check.ts. Never throws. */
function checkGpuProbeForSession(session: Session, agentGroupId: string): void {
  let outDb: SessionDbHandle | null = null;
  try {
    if (!hostGpuPassthroughApplied()) return;
    outDb = openOutboundDb(agentGroupId, session.id);
    checkGpuProbe(session.id, outDb, true);
  } catch (err) {
    log.debug('gpu probe check skipped', { sessionId: session.id, err });
  } finally {
    outDb?.close();
  }
}

/**
 * Restart this session's container when its composed CLAUDE.md has drifted from
 * the one it spawned with.
 *
 * The restart-ready gate below matters: unconditional kill +
 * notify meant a persistent compose failure killed the container every 60s and
 * announced an update that had not happened. `recomposeAndUpdateHash` logs its
 * own failure, so there is nothing to add here.
 *
 * We restart even when a turn is in flight instead of waiting for it to end. The
 * interrupted trigger stays 'pending', so the next pass wakes the fresh container
 * and the turn runs again under the new instructions, with no try charged.
 * Waiting could keep a busy session on its old instructions indefinitely, since
 * the sweep sees it between turns only by chance.
 *
 * Errors are swallowed per session. As a global loop, one broken group threw and
 * silently disabled instruction refresh for the whole fleet; keeping the guard
 * here preserves that fix now that the loop is gone.
 */
async function refreshStaleClaudeMd(session: Session): Promise<void> {
  try {
    const hit = await claudeMdStaleForSession(session.id);
    if (!hit) return;

    const outcome = await recomposeAndUpdateHash(session.id);
    if (outcome.kind !== 'restart-ready') return;

    log.warn('CLAUDE.md stale — restarting container so spawn republishes document and markers', {
      sessionId: session.id,
      folder: hit.folder,
      hash: outcome.hash.slice(0, 12),
    });
    killContainer(session.id, 'claude-md-stale');
    await writeSessionMessage(hit.agentGroupId, session.id, {
      id: `claudemd-refresh-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      kind: 'chat',
      timestamp: new Date().toISOString(),
      platformId: hit.agentGroupId,
      channelType: 'agent',
      threadId: session.thread_id ?? null,
      content: JSON.stringify({
        text: 'Your instructions were updated. Container restarted to apply them. If you have work in progress, resume it — otherwise no response needed.',
        sender: 'system',
        senderId: 'system',
      }),
      processAfter: new Date(Date.now() + 5000).toISOString(),
    });
  } catch (err) {
    log.error('CLAUDE.md refresh failed for session — continuing reconcile', { sessionId: session.id, err });
  }
}

/**
 * Roll back a hot journal left beside this session's outbound.db by a container
 * that was killed mid-write (see rollBackHotJournal). The caller has checked that
 * this host registers no container; a survivor awaiting adoption, a live peer's
 * container or one nothing tracks may still be writing, and where file locks do
 * not cross the VM (Docker Desktop) the rollback would undo its open
 * transaction. So the runtime is asked first (`mayHaveUnregisteredContainer`),
 * and only when a journal is there. A failure is logged and left for the next
 * pass.
 */
async function recoverOutboundJournal(session: Session): Promise<void> {
  const dbPath = outboundDbPath(session.agent_group_id, session.id);
  try {
    // An empty journal is never hot, and may sit there while nothing runs: skip the runtime call.
    if (!(fs.statSync(`${dbPath}-journal`, { throwIfNoEntry: false })?.size ?? 0)) return;
    if (await mayHaveUnregisteredContainer(session.id)) return;
    // No await from here to the writable open: a wake may have started during the one above.
    if (hasHostRuntime(session.id)) return;
    if (rollBackHotJournal(dbPath)) {
      log.warn('Rolled back a hot outbound journal left by a stopped container', { sessionId: session.id });
    }
  } catch (err) {
    log.error('Outbound journal rollback failed — retrying next pass', { sessionId: session.id, err });
  }
}

/** Open the raw handles the bounce sweep needs, run it, and always close them. */
/**
 * Stop a running container that is idle and has held a bounced claim for
 * BOUNCED_IDLE_STOP_MS, so the next pass can redrive the bounce. Consider a task
 * turn that ends on a gateway 502: the runner marks the row bounced and goes
 * idle, and without this stop the row waits for the absolute ceiling (3 h on
 * prod) before the redrive below can re-arm it.
 */
function stopIdleContainerHoldingBounce(session: Session): void {
  let since: string | null = null;
  let outDb: SessionDbHandle | null = null;
  try {
    outDb = openOutboundDb(session.agent_group_id, session.id);
    since = getIdleBounceSince(outDb);
  } catch (err) {
    log.debug('idle bounce check skipped', { sessionId: session.id, err });
  } finally {
    outDb?.close();
  }
  const ageMs = since === null ? NaN : Date.now() - parseSqliteUtc(since);
  if (Number.isNaN(ageMs) || ageMs < BOUNCED_IDLE_STOP_MS) return;
  log.info('Stopping idle container holding a bounced claim', { sessionId: session.id, bounceAgeMs: ageMs });
  killContainer(session.id, 'bounced-idle');
}

function redriveBouncedA2aForSession(session: Session): void {
  let inDb: SessionDbHandle | null = null;
  let outDb: SessionDbHandle | null = null;
  try {
    inDb = openInboundDb(session.agent_group_id, session.id);
    outDb = openOutboundDb(session.agent_group_id, session.id);
    redriveBouncedA2a(inDb, outDb, session);
  } catch (err) {
    log.debug('a2a bounce redrive skipped', { sessionId: session.id, err });
  } finally {
    inDb?.close();
    outDb?.close();
  }
}

/**
 * Redrive bounced a2a handoffs (Part b of the a2a-redrive fix).
 *
 * The container marks a transient/unknown a2a bounce with a distinct
 * processing_ack status ('bounced-transient'|'bounced-unknown') instead of
 * 'completed', which leaves the trigger `messages_in` row `pending`
 * (syncProcessingAcks ignores those statuses). Here — ONLY when the container
 * is dead (temporal single-writer, mirroring resetStuckProcessingRows) — we:
 *
 *   1. re-arm the still-pending trigger with an outage-scale backoff (so it
 *      re-delivers to the SAME recipient session on a later wake — no re-route,
 *      no duplicate row, no echo-drop interaction), OR
 *   2. dead-letter it (notify the delegator session, else escalate to an admin)
 *      once its per-class budget is spent.
 *
 * Recovery lives entirely in the session layer — no GitHub dependency.
 *
 * Operates on raw SQLite handles: 'bounced-*' is not in the mailbox surface's
 * ProcessingStatus union, so there is no MailboxSession operation for it.
 */
type DeadLetterFn = (
  recipientSession: Session,
  row: { id: string; tries: number; sourceSessionId: string | null; threadId: string | null },
  status: string,
) => void;

function redriveBouncedA2a(
  inDb: SessionDbHandle,
  outDb: SessionDbHandle,
  session: Session,
  // Injectable seams for unit testing — production passes neither.
  writableOutDb?: SessionDbHandle,
  deadLetter: DeadLetterFn = (s, r, st) =>
    deadLetterBouncedHandoff(s, r, st).catch((err) =>
      log.error('a2a dead-letter delivery failed', { sessionId: s.id, messageId: r.id, err }),
    ),
): void {
  const claims = getBouncedClaims(outDb);
  if (claims.length === 0) return;
  const now = Date.now();
  const handled: string[] = [];

  for (const { message_id, status } of claims) {
    const row = getBouncedTriggerRow(inDb, message_id);
    if (!row) {
      // Trigger no longer pending (already re-armed/failed/gone) — clear the
      // stale marker so it doesn't linger.
      handled.push(message_id);
      continue;
    }
    // Idempotency: already scheduled for a future retry — leave the marker; a
    // later tick (after process_after elapses) will clear it. Same guard as
    // resetStuckProcessingRows.
    if (row.processAfter && parseSqliteUtc(row.processAfter) > now) continue;
    // A non-a2a bounce (channel_type NULL, e.g. a scheduled task) is re-armed
    // the same way on the short task budget, and failed without a dead-letter
    // because no delegator is waiting on it.
    const isA2a = row.channelType === 'agent';
    const maxTries = !isA2a
      ? TASK_BOUNCE_MAX_TRIES
      : status === 'bounced-transient'
        ? A2A_MAX_TRIES
        : A2A_UNKNOWN_MAX_TRIES;
    if (row.tries < maxTries) {
      const backoffMs = Math.min(A2A_BACKOFF_CAP_MS, A2A_BACKOFF_BASE_MS * Math.pow(2, row.tries));
      // Re-arm FIRST (sets a future process_after + tries++), THEN clear the
      // marker below — ordering is load-bearing: clearing the ack makes the row
      // pollable again, so process_after must already be in the future or it
      // would re-fire with no backoff.
      retryWithBackoff(inDb, message_id, Math.floor(backoffMs / 1000));
      handled.push(message_id);
      log.info(isA2a ? 'Re-armed bounced a2a handoff' : 'Re-armed bounced task run', {
        sessionId: session.id,
        messageId: message_id,
        status,
        tries: row.tries,
        backoffMs,
      });
    } else {
      // Budget spent — dead-letter and fail the trigger so it stops redriving.
      markMessageFailed(inDb, message_id);
      handled.push(message_id);
      log.warn(isA2a ? 'Bounced a2a handoff dead-lettered after max redrive tries' : 'Bounced task run failed', {
        sessionId: session.id,
        messageId: message_id,
        status,
        tries: row.tries,
      });
      // Fire-and-forget the escalation — never let a delivery failure abort the
      // sweep (mirrors the recurrence/notify pattern).
      if (isA2a) deadLetter(session, row, status);
    }
  }

  // Clear the handled markers — ONLY the ids we acted on this pass (never a
  // blanket clear). Safe: container is dead (caller gates on !alive), so we are
  // the sole writer. Tests pass an already-open writable handle; production
  // opens one (the read-only outDb the sweep holds can't DELETE).
  if (handled.length > 0) {
    const ownsDb = !writableOutDb;
    let rw: SessionDbHandle | null = writableOutDb ?? null;
    try {
      if (!rw) rw = openOutboundDbRw(session.agent_group_id, session.id);
      const cleared = deleteBouncedClaims(rw, handled);
      if (cleared > 0) log.info('Cleared bounced a2a markers', { sessionId: session.id, cleared });
    } catch (err) {
      log.warn('Failed to clear bounced a2a markers', { sessionId: session.id, err });
    } finally {
      if (ownsDb) rw?.close();
    }
  }
}

/** Test-only shim: run redriveBouncedA2a with injected writable DB + dead-letter spy. */
export function _redriveBouncedA2aForTesting(
  inDb: SessionDbHandle,
  outDb: SessionDbHandle,
  session: Session,
  deadLetter: DeadLetterFn,
): void {
  redriveBouncedA2a(inDb, outDb, session, outDb, deadLetter);
}

/**
 * Dead-letter a bounced handoff: notify the delegating session if it is still
 * alive (self-heal one hop up the chain), else escalate to an admin as a
 * notification (NOT an approval gate). Includes enough context to re-drive
 * safely: recipient group/session, source session, thread, message id, retries.
 */
async function deadLetterBouncedHandoff(
  recipientSession: Session,
  row: { id: string; tries: number; sourceSessionId: string | null; threadId: string | null },
  status: string,
): Promise<void> {
  const sourceSessionId = row.sourceSessionId ?? (await getSourceFor(recipientSession.id))?.source_session_id ?? null;
  const detail =
    `[a2a-redrive] Handoff to ${recipientSession.agent_group_id} (session ${recipientSession.id}` +
    `${row.threadId ? `, thread ${row.threadId}` : ''}) bounced ${row.tries}× on transient/unknown ` +
    `provider errors (${status}) and was NOT delivered. Original message ${row.id}. ` +
    `Re-drive the handoff or escalate — it will not self-recover.`;

  const { notifyAgent, pickApprover, pickApprovalDelivery } = await import('./modules/approvals/primitive.js');

  if (sourceSessionId) {
    const sourceSession = await getSession(sourceSessionId);
    if (sourceSession && sourceSession.status === 'active') {
      // Self-heal one hop up the chain: let the delegator re-drive or escalate.
      await notifyAgent(sourceSession, detail);
      return;
    }
  }

  // No live delegator — escalate to an admin as a plain chat notification (NOT
  // an approval gate). Reuse the same approver resolution + DM delivery the
  // approvals primitive uses, but send a chat, not an ask_question card.
  const approvers = await pickApprover(recipientSession.agent_group_id);
  const delivery = await pickApprovalDelivery(approvers, '');
  if (delivery) {
    const { getDeliveryAdapter } = await import('./delivery.js');
    const adapter = getDeliveryAdapter();
    if (adapter) {
      await adapter.deliver(
        delivery.messagingGroup.channel_type,
        delivery.messagingGroup.platform_id,
        null,
        'chat',
        JSON.stringify({ text: detail }),
      );
      return;
    }
  }
  log.error('a2a dead-letter: no delegator session and no admin to escalate to', {
    sessionId: recipientSession.id,
    messageId: row.id,
  });
}

function bashTimeoutMs(state: ContainerState | null): number | null {
  if (!state || state.currentTool !== 'Bash') return null;
  return state.toolDeclaredTimeoutMs;
}

/**
 * The incarnation gate: evidence that predates the current incarnation's
 * durable claim time is not evidence against this container. A heartbeat
 * mtime older than the claim is the previous incarnation's file — treated as
 * absent, so the spawn-time fallback gives the fresh container its grace. A
 * processing claim older than the claim time was inherited from a crashed
 * predecessor — its age is measured from this incarnation's start, so the
 * fresh container gets a full tolerance window to clear it before it can
 * kill. Replaces the old wake-tick grace flag: the fence is a durable fact
 * about when this incarnation began, not volatile "we just woke it"
 * bookkeeping — it survives restarts and applies on every pass, not only the
 * one that issued the wake.
 */
async function enforceRunningContainerSla(
  inDb: InboundMailbox,
  outDb: OutboundMailbox,
  session: Session,
  agentGroupId: string,
): Promise<void> {
  let incarnationStartMs = 0;
  const claimRow = await getSessionClaim(session.id);
  if (claimRow?.claimed_at) {
    const parsed = parseSqliteUtc(claimRow.claimed_at);
    if (!Number.isNaN(parsed)) incarnationStartMs = parsed;
  }

  const rawHeartbeatMs = heartbeatMtimeMs(agentGroupId, session.id);
  const gatedHeartbeatMs = rawHeartbeatMs >= incarnationStartMs ? rawHeartbeatMs : 0;
  const gatedClaims = outDb.getProcessingClaims().map((claim) => {
    const claimedAt = parseSqliteUtc(claim.statusChanged);
    if (Number.isNaN(claimedAt) || claimedAt >= incarnationStartMs) return claim;
    return { ...claim, statusChanged: new Date(incarnationStartMs).toISOString() };
  });

  const claimedIds = new Set(gatedClaims.map((c) => c.messageId));
  const decision = decideStuckAction({
    now: Date.now(),
    heartbeatMtimeMs: gatedHeartbeatMs,
    containerStartedAtMs: getContainerStartedAtMs(session.id),
    containerState: outDb.getContainerState(),
    claims: gatedClaims,
    unclaimedDue: inDb.getDueInboundMessages().filter((m) => !claimedIds.has(m.messageId)),
  });

  if (decision.action === 'ok') return;

  if (decision.action === 'kill-ceiling') {
    // Most ceiling kills reap an idle container; warn only when one cuts off a claimed message.
    const fields = { sessionId: session.id, heartbeatAgeMs: decision.heartbeatAgeMs, ceilingMs: decision.ceilingMs };
    if (gatedClaims.length === 0) {
      log.info('Stopping idle container past absolute ceiling', fields);
    } else {
      log.warn('Killing container past absolute ceiling', { ...fields, claimsInFlight: gatedClaims.length });
    }
    killContainer(session.id, 'absolute-ceiling');
    resetStuckProcessingRows(inDb, outDb, session, 'absolute-ceiling');
    return;
  }

  if (decision.action === 'recycle-aged') {
    log.info('Recycling an aged container between turns', {
      sessionId: session.id,
      containerAgeMs: decision.containerAgeMs,
      quietMs: decision.quietMs,
    });
    killContainer(session.id, 'max-age');
    return;
  }

  log.warn('Killing container — message claimed then silent', {
    sessionId: session.id,
    messageId: decision.messageId,
    claimAgeMs: decision.claimAgeMs,
    toleranceMs: decision.toleranceMs,
  });
  killContainer(session.id, 'claim-stuck');
  resetStuckProcessingRows(inDb, outDb, session, 'claim-stuck');
}

export function _resetStuckProcessingRowsForTesting(
  inDb: InboundMailbox,
  outDb: OutboundMailbox,
  session: Session,
  reason: string,
): void {
  resetStuckProcessingRows(inDb, outDb, session, reason);
}

function resetStuckProcessingRows(
  inDb: InboundMailbox,
  outDb: OutboundMailbox,
  session: Session,
  reason: string,
): void {
  const claims = outDb.getProcessingClaims();
  const now = Date.now();
  for (const { messageId } of claims) {
    const msg = inDb.getMessageForRetry(messageId, 'pending');
    if (!msg) continue;

    // Already rescheduled for a future retry — don't bump tries again. The
    // wake path (sweep step 2) will fire when process_after elapses and a
    // fresh container will clean the orphan claim on startup.
    if (msg.processAfter && parseSqliteUtc(msg.processAfter) > now) continue;

    if (msg.tries >= MAX_TRIES) {
      inDb.markMessageFailed(msg.id);
      log.warn('Message marked as failed after max retries', {
        messageId: msg.id,
        sessionId: session.id,
        reason,
      });
    } else {
      const backoffMs = BACKOFF_BASE_MS * Math.pow(2, msg.tries);
      const backoffSec = Math.floor(backoffMs / 1000);
      inDb.retryWithBackoff(msg.id, backoffSec);
      log.info('Reset stale message with backoff', {
        messageId: msg.id,
        tries: msg.tries,
        backoffMs,
        reason,
      });
    }
  }

  // Drop the orphan 'processing' rows. Without this, the next sweep tick
  // would re-read them, see the old status_changed timestamp, conclude the
  // freshly respawned container is stuck, and SIGKILL it before its
  // agent-runner has a chance to run clearStaleProcessingAcks() on startup.
  try {
    const cleared = outDb.deleteOrphanProcessingClaims();
    if (cleared > 0) {
      log.info('Cleared orphan processing claims', { sessionId: session.id, cleared, reason });
    }
  } catch (err) {
    log.warn('Failed to clear orphan processing claims', { sessionId: session.id, err });
  }
}
