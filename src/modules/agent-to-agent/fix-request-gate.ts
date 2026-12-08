/**
 * Fix on request — a2a.send refuses a fresh fixer session on a GitHub issue
 * thread unless a maintainer asked for a fix.
 *
 * Maintainers asked that the bot open PRs only when someone asks for one: an
 * unrequested PR costs review time even when nobody wanted the change. Triage
 * stays automatic; a fix starts when a maintainer adds the fix label
 * (`bot-fix`) or comments `@nv-slang-bot fix` on the issue, and the webhook
 * records that request in `fix_requests` (src/db/fix-requests.ts).
 *
 * Consider the triager finishing shader-slang/slang#13500 and sending its
 * `[Triage handoff]` to the slang-fixer group on `gh-issue-shader-slang/slang-13500`.
 * The fixer has no session on that thread, so the router reports the `fresh`
 * route. With no fix_requests row for shader-slang/slang#13500, a2a.send denies
 * the send and the triager is told how a maintainer asks for a fix. After a
 * maintainer adds `bot-fix`, the same handoff is delivered.
 *
 * The gate covers new sessions only. A fixer session that already sits on the
 * thread keeps receiving its messages (the router reports such a send as
 * `fresh`, and resolveSession then reuses the session, as in item-ownership.ts),
 * and PR threads (`gh-pr-`) are not gated: a comment on a PR addresses the PR's
 * own work.
 */
import { ISSUE_FIX_REQUEST_REPOS } from '../../config.js';
import { getAgentGroup } from '../../db/agent-groups.js';
import { listFixRequests } from '../../db/fix-requests.js';
import { findSessionByAgentThread } from '../../db/sessions.js';
import { parseGhWorkItem, type GhWorkItem } from './item-ownership.js';

/** A coworker type whose name ends with this suffix opens PRs (`slang-fixer`, `slangpy-fixer`). */
const FIXER_TYPE_SUFFIX = '-fixer';

/**
 * Is the fix gate on for `repo` (`owner/name`)? `repos` holds the lower-case
 * entries of ISSUE_FIX_REQUEST_REPOS: `*` matches every repo, `none` no repo.
 */
export function fixGateCoversRepo(repo: string, repos: readonly string[] = ISSUE_FIX_REQUEST_REPOS): boolean {
  if (repos.includes('none')) return false;
  return repos.includes('*') || repos.includes(repo.toLowerCase());
}

/**
 * Return the issue that a fresh session of `targetAgentGroupId` on `threadId`
 * would work on without a maintainer's fix request, or null when the send may
 * go ahead. It is null when the thread is not a `gh-issue-` thread, when the
 * target group is not a fixer, when the gate does not cover the repo, when the
 * group already has a session on the thread, and when a fix request exists.
 * Throws on a database error, so the guard fails closed.
 */
export async function findUnrequestedFix(
  targetAgentGroupId: string,
  threadId: string | null | undefined,
  repos?: readonly string[],
): Promise<GhWorkItem | null> {
  const thread = threadId?.trim();
  if (!thread?.startsWith('gh-issue-')) return null;
  const item = parseGhWorkItem(thread);
  if (!item) return null;
  const type = (await getAgentGroup(targetAgentGroupId))?.coworker_type ?? '';
  if (!type.endsWith(FIXER_TYPE_SUFFIX)) return null;
  const repo = `${item.owner}/${item.repo}`;
  if (!fixGateCoversRepo(repo, repos ?? ISSUE_FIX_REQUEST_REPOS)) return null;
  if (await findSessionByAgentThread(targetAgentGroupId, thread)) return null;
  const requests = await listFixRequests(repo, item.number);
  return requests.length > 0 ? null : item;
}
