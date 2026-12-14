/**
 * `ncl sessions replay-failed`: re-arm the turns a provider outage failed.
 *
 * Only a2a hand-offs and task runs bounce for a retry (`bounceEligible` in the
 * agent-runner's poll-loop); a webhook or chat turn whose provider call fails
 * is acked `failed` and nothing retries it. The operator replays such turns
 * with this verb once the provider answers again.
 */
import { isContainerRunningOrStarting } from '../container-runner.js';
import { getAgentGroup } from '../db/agent-groups.js';
import { getActiveSessions } from '../db/sessions.js';
import type { SessionDbHandle } from '../mailbox/sqlite/session-db.js';
import { openInboundDb, openOutboundDbRw } from '../session-manager.js';

/** Seconds between the first wakes of successive sessions, so a replay does not start every container at once. */
const REPLAY_STAGGER_SEC = 20;

export interface FailedTurn {
  id: string;
  kind: string;
  channel_type: string | null;
}

/**
 * Return one session's failed turns that arrived at or after `since`; given a
 * writable `outDb`, also re-arm them: drop each turn's `failed` ack, then set
 * its row back to `pending`, due at `processAfter`, with one more try.
 *
 * The ack goes first because syncProcessingAcks copies a remaining `failed` ack
 * back onto the row. A fire of a recurring series stays failed, because the
 * series has already scheduled its next fire. Pass `outDb` only while no
 * container runs, because outbound.db then has no other writer.
 */
export function replayFailedInSession(
  inDb: SessionDbHandle,
  outDb: SessionDbHandle | null,
  since: string,
  processAfter: string,
): FailedTurn[] {
  const turns = inDb
    .prepare(
      `SELECT id, kind, channel_type FROM messages_in m
        WHERE status = 'failed' AND failure_class = 'turn' AND timestamp >= ? AND recurrence IS NULL
          AND NOT EXISTS (SELECT 1 FROM messages_in s WHERE s.series_id = m.series_id AND s.recurrence IS NOT NULL)
        ORDER BY seq`,
    )
    .all(since) as FailedTurn[];
  if (!outDb) return turns;
  const dropAck = outDb.prepare("DELETE FROM processing_ack WHERE message_id = ? AND status = 'failed'");
  const rearm = inDb.prepare(
    `UPDATE messages_in SET status = 'pending', failure_class = NULL, tries = tries + 1, process_after = ?
      WHERE id = ? AND status = 'failed'`,
  );
  for (const turn of turns) dropAck.run(turn.id);
  for (const turn of turns) rearm.run(processAfter, turn.id);
  return turns;
}

/**
 * Find, and with `apply` re-arm, the failed turns since `since` in every active
 * session (or one group's). A session whose container is running or starting is
 * reported as `deferred` and left alone; running the verb again after the
 * container stops replays those turns.
 */
export async function replayFailedTurns(args: Record<string, unknown>): Promise<unknown> {
  const sinceMs = Date.parse(String(args.since));
  if (Number.isNaN(sinceMs)) throw new Error(`--since must be an ISO time, got ${String(args.since)}`);
  const since = new Date(sinceMs).toISOString();
  const apply = args.apply === true;
  const turns: Array<FailedTurn & { session_id: string; group: string; outcome: string }> = [];
  let wave = 0;
  for (const session of await getActiveSessions()) {
    const group = (await getAgentGroup(session.agent_group_id))?.folder ?? session.agent_group_id;
    if (args.group !== undefined && args.group !== group && args.group !== session.agent_group_id) continue;
    // From this check to the last write nothing awaits, so no wake can start a
    // container while the verb writes the session's outbound.db.
    const live = isContainerRunningOrStarting(session.id);
    const writable = apply && !live;
    const processAfter = new Date(Date.now() + (wave + 1) * REPLAY_STAGGER_SEC * 1000).toISOString();
    const inDb = openInboundDb(session.agent_group_id, session.id);
    const outDb = writable ? openOutboundDbRw(session.agent_group_id, session.id) : null;
    let found: FailedTurn[];
    try {
      found = replayFailedInSession(inDb, outDb, since, processAfter);
    } finally {
      inDb.close();
      outDb?.close();
    }
    if (found.length > 0 && writable) wave++;
    const outcome = live ? 'deferred' : apply ? 'replayed' : 'would-replay';
    for (const turn of found) turns.push({ ...turn, session_id: session.id, group, outcome });
  }
  return { since, apply, turns };
}
