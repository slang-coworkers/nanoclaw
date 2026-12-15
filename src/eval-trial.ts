import { withExistingMailboxSession } from './session-manager.js';

const TRIAL_REPOSITORY_RE = /Trial repository: ([\w.-]+\/[\w.-]+)/;

/**
 * Return the repository named on a `Trial repository: <owner>/<name>` line in the oldest of
 * `contents` (newest first, as the inbound history lists them) that has one, or '' when none
 * does. Consider a fix trial whose task prompt, written by the eval runner, carries the line
 * `Trial repository: slang-coworkers/slang-trial-ab12`: the result is that repository.
 */
export function trialRepositoryOf(contents: readonly string[]): string {
  const named = contents.flatMap((content) => TRIAL_REPOSITORY_RE.exec(content)?.[1] ?? []);
  return named.at(-1) ?? '';
}

/**
 * Return the repository a fix trial works in, read from the session's inbound history (see
 * trialRepositoryOf), or '' when the session has no mailbox or no message names one. The
 * eval gate lets a trial use only this repository, because every other trial repository
 * starts at another base commit, and a later one can already hold this task's fix.
 */
export async function trialRepository(agentGroupId: string, sessionId: string): Promise<string> {
  const history = await withExistingMailboxSession(agentGroupId, sessionId, (mailbox) => mailbox.getInboundHistory(50));
  return trialRepositoryOf((history ?? []).map((message) => message.content));
}
