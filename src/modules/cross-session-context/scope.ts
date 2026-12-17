/**
 * Cross-session context scope — a per-agent-group switch.
 *
 * 'conversation' (the default, and what NULL means): the fan and the backfill
 * copy context between sibling sessions of the same conversation, as described
 * in fan.ts and backfill.ts.
 *
 * 'thread': each session's context stays inside its own thread. A thread has
 * one session per agent group, so the group's sessions receive no live echoes
 * and no backfill, and their messages are copied nowhere. Use it for a group
 * whose threads are independent jobs that share one chat. The explicit pull,
 * `ncl sessions history`, is not affected.
 *
 * Stored in `container_configs.cross_session_context`, set with
 * `ncl groups config update --cross-session-context thread|conversation|""`.
 * Read at each fan and backfill, so a change applies to the next message
 * without a restart.
 */
import { getContainerConfig } from '../../db/container-configs.js';

export const CROSS_SESSION_CONTEXT_SCOPES = ['conversation', 'thread'] as const;
export type CrossSessionContextScope = (typeof CROSS_SESSION_CONTEXT_SCOPES)[number];

/** Parse the CLI value: a scope, or '' for NULL (the default). Throws on anything else. */
export function parseCrossSessionContextScope(value: string): CrossSessionContextScope | null {
  if (value === '') return null;
  if ((CROSS_SESSION_CONTEXT_SCOPES as readonly string[]).includes(value)) return value as CrossSessionContextScope;
  throw new Error(
    `--cross-session-context must be one of: ${CROSS_SESSION_CONTEXT_SCOPES.join(', ')}, or "" for the default`,
  );
}

/** True when the group keeps context inside each thread: no fan, no backfill. */
export async function isThreadScoped(agentGroupId: string): Promise<boolean> {
  const row = await getContainerConfig(agentGroupId);
  return row?.cross_session_context === 'thread';
}
