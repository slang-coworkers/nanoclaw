/**
 * Host sweep — the periodic resync over all session mailboxes.
 *
 * The per-session body lives in src/reconcile-session.ts (`reconcileSession`,
 * the ReconcileFn shape from src/reconcile.ts); execution runs through the
 * keyed workqueue (src/reconcile-queue.ts), RECONCILE_CONCURRENCY sessions
 * at a time. This module owns the resync floor: every 60s it enqueues the
 * singleton duties and every active session, then re-arms once the tick's
 * work has drained — so queue loss costs latency, never correctness, and an
 * explicit enqueue between ticks can never be lost to a concurrent sweep.
 * The re-exports below keep the long-standing import surface of this module
 * stable.
 */
import { INSTALL_SLUG } from './config.js';
import { retryPendingAdoptions, stopOrphanedSessions } from './container-runner.js';
import { ensureEgressNetwork } from './egress-lockdown.js';
import { getActiveSessions, getClosedSessionIdsInUnpausedGroups } from './db/sessions.js';
import { peekSessionDriver } from './drivers/index.js';
import type { SessionWatch } from './drivers/types.js';
import { log } from './log.js';
import { registerReconcileEnqueue } from './reconcile-feeds.js';
import { createReconcileQueue, type InProcessReconcileQueue } from './reconcile-queue.js';
import { reconcileSession, unretiredClosedSessions } from './reconcile-session.js';
import { sweepStats } from './sweep-stats.js';
import { sessionKey } from './reconcile.js';

export {
  ABSOLUTE_CEILING_MS,
  CLAIM_STUCK_MS,
  _redriveBouncedA2aForTesting,
  _resetStuckProcessingRowsForTesting,
  decideStuckAction,
  parseSqliteUtc,
  shouldCloseTaskSession,
  type StuckDecision,
} from './reconcile-session.js';

const SWEEP_INTERVAL_MS = 60_000;

/**
 * Sessions reconciled in parallel. Each reconcile is one session's mailbox
 * round trip plus a few central reads; on a remote mailbox that is network
 * latency, and serially it made a tick scale as sessions × latency (300
 * sessions × 40 ms/hop ≈ 25 s per tick). Keys never overlap with themselves
 * (the queue serializes per key), sessions are independent by the mailbox
 * contract, and the singleton duties tolerate running alongside sessions
 * (spawn re-heals the egress network itself; the scans are central queries,
 * and the two cost reconcilers reach sessions only through `wakeContainer`,
 * whose `wakePromises` map dedups concurrent wakes per session). 8 is a modest
 * fan-out for a remote store; local SQLite is synchronous IO and neither gains
 * nor loses.
 */
export const RECONCILE_CONCURRENCY = 8;

/**
 * Closed sessions the closed-session mail scan enqueues per tick. Each costs
 * one inbound.db open (outbound.db too only when mail is pending), so the
 * first walk after a host start — about 5,000 closed sessions on prod — is
 * spread over that many minutes / 100 instead of blocking one tick.
 */
export const CLOSED_SESSION_MAIL_BATCH = 100;

let running = false;
let queue: InProcessReconcileQueue | null = null;
let runtimeWatch: SessionWatch | null = null;

/** Coalesced enqueue for the event feeds; drops harmlessly once stopped. */
function feedEnqueue(sessionId: string): void {
  const feedQueue = queue;
  if (running && feedQueue) feedQueue.add(sessionKey(sessionId));
}

/**
 * Reconcile promptly when the runtime reports a session ended: due mail on a
 * dead session waits one queue turn instead of the next resync tick. Arms
 * only against a driver that already exists — the sweep never instantiates
 * one, so suites (and hosts) that never selected a runtime are untouched.
 * Events are hints (they may drop, duplicate, or reference foreign keys);
 * the enqueue re-reads truth, so all of that is safe by construction.
 */
function armRuntimeWatch(): void {
  const driver = peekSessionDriver();
  // Raw test fakes may lack watchSessions; never crash on them.
  if (!driver || typeof driver.watchSessions !== 'function') return;
  /* eslint-disable no-catch-all/no-catch-all -- a watch backend that cannot subscribe costs latency (the resync floor covers it), never the boot */
  try {
    runtimeWatch = driver.watchSessions(INSTALL_SLUG, (event) => {
      if (event.kind !== 'terminal' || !event.key.sessionId) return;
      feedEnqueue(event.key.sessionId);
    });
  } catch (err) {
    log.warn('Runtime watch feed unavailable — the resync floor covers it', { err });
  }
  /* eslint-enable no-catch-all/no-catch-all */
}

export function startHostSweep(): void {
  if (running) return;
  running = true;
  queue = createReconcileQueue({
    reconcile: reconcileSession,
    concurrency: RECONCILE_CONCURRENCY,
    singletons: {
      // Re-heal the egress network so already-running agents keep their
      // gateway hop if it was detached out-of-band. Best-effort: a heal
      // failure isn't a leak (agents stay on the internal net), so log and
      // continue — never surface a throw into queue backoff. No-op when
      // lockdown is disabled.
      'singleton:egress-reheal': async () => {
        try {
          ensureEgressNetwork();
        } catch (err) {
          log.error('Egress lockdown re-heal failed', { err });
        }
      },
      // Stop containers whose session or agent group was deleted: the
      // per-session reconcile only visits sessions that still have a row.
      // Then retry adoptions a failed claim write deferred (never throws).
      'singleton:orphan-containers': async () => {
        try {
          await stopOrphanedSessions();
        } catch (err) {
          log.error('Orphaned container sweep failed', { err });
        }
        await retryPendingAdoptions();
      },
      // Finalize any "Reject with reason…" holds whose reply window elapsed
      // (admin ghosted, or the host restarted mid-capture). Central-DB scan,
      // once per tick — not per session.
      // MODULE-HOOK:approvals-reason-sweep:start
      'singleton:approvals-scan': async () => {
        try {
          const { sweepAwaitingReasonRejects } = await import('./modules/approvals/index.js');
          await sweepAwaitingReasonRejects();
        } catch (err) {
          log.error('Reject-with-reason sweep failed', { err });
        }
      },
      // MODULE-HOOK:approvals-reason-sweep:end
      // Cost-approval reconciler: 24h expiry-dismiss, card resend, and override
      // re-drive for any decision whose enqueue threw. No-op under the S1 flag.
      // Central scan, once/tick — but note the re-drive path reaches a session
      // through routeCostOverrideToSession (writeSessionMessage + requestWake),
      // so it is not purely central. That is safe alongside the session's own
      // reconcile: the wake dedups per session, and the message write is a
      // deterministic upsert that also feeds the queue.
      'singleton:cost-cards': async () => {
        try {
          const { reconcileCostCards } = await import('./modules/cost-approval/index.js');
          await reconcileCostCards();
        } catch (err) {
          log.error('Cost-approval reconcile failed', { err });
        }
      },
      // Cost-ceiling-adjustment reconciler (NanoClaw #1, "set ceiling v2"): repairs
      // half-done ledger rows (missing control-message insert, un-enqueued state,
      // wake failures) with persisted capped backoff — never a fixed give-up
      // count. Central scan, once/tick. Its own wake failures are caught and
      // persisted as next_attempt_at, so they never reach the queue's per-key
      // backoff; only an escaping error (the central query, or the
      // attempt-recording write) does.
      'singleton:cost-ceiling-adjustments': async () => {
        try {
          const { reconcileCostCeilingAdjustments } = await import('./modules/cost-ceiling-adjustment/index.js');
          await reconcileCostCeilingAdjustments();
        } catch (err) {
          log.error('Cost-ceiling-adjustment reconcile failed', { err });
        }
      },
      // Closed sessions are never enqueued as active ones, so their leftover
      // inbound mail would sit pending forever. Hand the ones this process has
      // not yet checked, or whose held rows have since aged past the floor, to
      // the per-session reconcile, a batch per tick; a write into a closed
      // session later re-enqueues it through the mail-write feed. See "stuck
      // inbound retirement" in reconcile-session.ts.
      'singleton:closed-session-mail': async () => {
        try {
          const closed = await getClosedSessionIdsInUnpausedGroups();
          for (const id of unretiredClosedSessions(closed, CLOSED_SESSION_MAIL_BATCH)) feedEnqueue(id);
        } catch (err) {
          log.error('Closed-session mail scan failed', { err });
        }
      },
      // Worktree GC coverage: every group whose directory holds checkouts, build
      // logs or run output carries the canonical hourly `worktree-gc` task, and
      // writes the host's coverage proof the supervisor's readout checks. The
      // pass decides itself whether it is due (once an hour), so most ticks
      // return at once. See src/modules/worktree-gc/index.ts.
      'singleton:worktree-gc-coverage': async () => {
        try {
          const { reconcileWorktreeGcCoverage } = await import('./modules/worktree-gc/index.js');
          await reconcileWorktreeGcCoverage();
        } catch (err) {
          log.error('Worktree GC coverage pass failed', { err });
        }
      },
      // Release parked reviewable PRs whose quiet period has elapsed (see
      // src/modules/pending-reviewable/store.ts). Central scan, once per tick.
      'singleton:quiet-reviewables': async () => {
        try {
          const { releaseQuietReviewables } = await import('./webhook-github.js');
          await releaseQuietReviewables();
        } catch (err) {
          log.error('Quiet reviewable release failed', { err });
        }
      },
      // Daily cost-ledger vs gateway drift check (opt-in, NANOCLAW_COST_DRIFT_CHECK).
      // Only decides whether a run is due; the run is detached and single-flight,
      // so it never holds a tick open. Read-only against every DB.
      'singleton:cost-drift-check': async () => {
        try {
          const { maybeStartCostDriftCheck } = await import('./modules/cost-drift-check/index.js');
          maybeStartCostDriftCheck();
        } catch (err) {
          log.error('Cost drift check scheduling failed', { err });
        }
      },
    },
  });
  // Event feeds — additive over the resync floor: mail writes and runtime
  // terminal events land as coalesced enqueues, so behavior only gets
  // faster, never different, and a lost event costs at most one tick.
  // Registering this is also what makes session-manager's existing
  // enqueueSessionReconcile calls do anything: before the port nothing was
  // registered, so every mail-write enqueue was dropped.
  registerReconcileEnqueue(feedEnqueue);
  armRuntimeWatch();
  void sweep();
}

export function stopHostSweep(): void {
  running = false;
  registerReconcileEnqueue(null);
  const stoppingWatch = runtimeWatch;
  runtimeWatch = null;
  if (stoppingWatch) {
    /* eslint-disable no-catch-all/no-catch-all -- a watch backend that is already gone must not block shutdown */
    try {
      stoppingWatch.stop();
    } catch (err) {
      log.warn('Runtime watch feed stop failed', { err });
    }
    /* eslint-enable no-catch-all/no-catch-all */
  }
  const stopping = queue;
  queue = null;
  if (stopping) void stopping.shutdown();
}

async function sweep(): Promise<void> {
  // Capture the queue for the whole tick: stopHostSweep nulls the module
  // reference mid-flight, and a stopping queue drops adds harmlessly.
  const tickQueue = queue;
  if (!running || !tickQueue) return;

  // Enqueue order matches the loop this replaces: egress re-heal, then every
  // active session, then the central scans; the orphan-container stop last. Keys START in that order; up to
  // RECONCILE_CONCURRENCY of them run at once.
  const startedAt = Date.now();
  const statsBefore = { ...sweepStats };
  let sessionCount = 0;
  tickQueue.add('singleton:egress-reheal');
  try {
    const sessions = await getActiveSessions();
    sessionCount = sessions.length;
    for (const session of sessions) {
      tickQueue.add(sessionKey(session.id));
    }
  } catch (err) {
    log.error('Host sweep error', { err });
  }
  tickQueue.add('singleton:approvals-scan');
  tickQueue.add('singleton:cost-cards');
  tickQueue.add('singleton:cost-ceiling-adjustments');
  tickQueue.add('singleton:cost-drift-check');
  tickQueue.add('singleton:closed-session-mail');
  tickQueue.add('singleton:worktree-gc-coverage');
  tickQueue.add('singleton:quiet-reviewables');
  tickQueue.add('singleton:orphan-containers');

  // The tick ends — and the next one is armed — only after everything this
  // tick enqueued has run. Delayed backoff retries don't hold the tick open.
  await tickQueue.idle();
  // One line per tick: how many sessions were visited, how many took the full
  // pass vs the quiet skip, and how long the tick held the queue. This is the
  // number to watch after the 2026-09-27 incident (a tick was ~21 s of blocked
  // JS thread at ~2,600 sessions) and the input for the metrics exporter.
  log.info('Sweep tick', {
    sessions: sessionCount,
    fullPasses: sweepStats.fullPasses - statsBefore.fullPasses,
    quietSkips: sweepStats.quietSkips - statsBefore.quietSkips,
    ms: Date.now() - startedAt,
  });
  if (!running) return;
  setTimeout(() => void sweep(), SWEEP_INTERVAL_MS);
}
