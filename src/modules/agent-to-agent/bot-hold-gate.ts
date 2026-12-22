/**
 * Bot hold — the bot does no work on a GitHub issue or pull request that carries
 * the hold label (`no-bot` by default).
 *
 * Consider a maintainer who adds `no-bot` to shader-slang/slang#13500 while the
 * triager works on it. The webhook records the hold (src/db/bot-holds.ts) and
 * stops every session that works on the item (stopHeldItemSessions), and it
 * drops every later delivery about the item. When the triager's last
 * `[Triage handoff]` to the fixer on `gh-issue-shader-slang/slang-13500` then
 * reaches a2a.send, the send is denied (findHeldItem). Removing the label, or
 * adding `bot-ok`, lifts the hold; work then starts again in new sessions.
 *
 * An issue that is opened with the label never reaches the bot: the new-issue
 * label gate in webhook-github.ts drops it.
 */
import { killContainer } from '../../container-runner.js';
import { getActiveBotHold, type ActiveBotHold } from '../../db/bot-holds.js';
import { updateSession } from '../../db/sessions.js';
import { log } from '../../log.js';
import { findItemSessions, parseGhWorkItem, type GhWorkItem } from './item-ownership.js';

/**
 * Return the held item that a send on `threadId` would work on, or null when the
 * thread names no GitHub item or the item is not held. Throws on a database
 * error, so the guard fails closed.
 */
export async function findHeldItem(
  threadId: string | null | undefined,
): Promise<{ item: GhWorkItem; hold: ActiveBotHold } | null> {
  const item = parseGhWorkItem(threadId);
  if (!item) return null;
  const hold = await getActiveBotHold(`${item.owner}/${item.repo}`, item.number);
  return hold ? { item, hold } : null;
}

/**
 * Close every active session that works on the held item `repo`#`number` and
 * stop its container, and return their ids. A closed session is never woken
 * again, the way an admin's Stop on a runaway card ends a session
 * (src/modules/runaway), so the pending messages of a stopped session do not
 * restart the work.
 */
export async function stopHeldItemSessions(repo: string, number: number): Promise<string[]> {
  const [owner, name] = repo.split('/');
  const item: GhWorkItem = { owner, repo: name, number, key: `${repo}#${number}` };
  const sessions = await findItemSessions(item);
  for (const s of sessions) {
    await updateSession(s.id, { status: 'closed', container_status: 'stopped' });
    killContainer(s.id, 'bot-hold');
  }
  if (sessions.length)
    log.info('Bot hold: stopped the sessions on a held item', { item: item.key, sessions: sessions.map((s) => s.id) });
  return sessions.map((s) => s.id);
}
