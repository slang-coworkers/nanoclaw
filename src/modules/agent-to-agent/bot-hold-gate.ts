/**
 * Bot hold — a2a.send refuses a fresh coworker session on a GitHub issue or pull
 * request that carries the hold label (`no-bot` by default).
 *
 * Consider a maintainer who adds `no-bot` to shader-slang/slang#13500 while the
 * triager works on it. The webhook records the hold (src/db/bot-holds.ts). When
 * the triager then sends its `[Triage handoff]` to the fixer on
 * `gh-issue-shader-slang/slang-13500`, the fixer has no session there, so the send
 * would start one, and a2a.send denies it. Removing the label, or adding `bot-ok`,
 * lifts the hold.
 *
 * Sends into a session that already exists still arrive, so a running chain can
 * be told to stop. An issue that is opened with the label never reaches the bot:
 * the new-issue label gate in webhook-github.ts drops it.
 */
import { getActiveBotHold, type ActiveBotHold } from '../../db/bot-holds.js';
import { findSessionByAgentThread } from '../../db/sessions.js';
import { parseGhWorkItem, type GhWorkItem } from './item-ownership.js';

/**
 * Return the held item that a new session of `targetAgentGroupId` on `threadId`
 * would work on, or null: when the thread names no GitHub item, when the group
 * already has a session on the thread (the router reports that send as `fresh`
 * too, then reuses the session), or when the item is not held. Throws on a
 * database error, so the guard fails closed.
 */
export async function findHeldItem(
  targetAgentGroupId: string,
  threadId: string | null | undefined,
): Promise<{ item: GhWorkItem; hold: ActiveBotHold } | null> {
  const item = parseGhWorkItem(threadId);
  if (!item) return null;
  if (await findSessionByAgentThread(targetAgentGroupId, threadId!.trim())) return null;
  const hold = await getActiveBotHold(`${item.owner}/${item.repo}`, item.number);
  return hold ? { item, hold } : null;
}
