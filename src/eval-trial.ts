import { withExistingMailboxSession } from './session-manager.js';

const TRIAL_REPOSITORY_RE = /Trial repository: ([\w.-]+\/[\w.-]+)/;
const TRIAL_ID_RE = /Evaluation trial id: ([\w.-]+#r\d+)\./;

/**
 * Return the first capture of `re` in the oldest of `contents` (newest first, as the inbound
 * history lists them) that matches, or '' when none does. The eval runner writes the lines
 * this module reads into a trial's task prompt, the oldest message of the session.
 */
function oldestCapture(contents: readonly string[], re: RegExp): string {
  const found = contents.flatMap((content) => re.exec(content)?.[1] ?? []);
  return found.at(-1) ?? '';
}

/**
 * Return the repository named on a `Trial repository: <owner>/<name>` line of the trial's
 * task prompt, or ''. Consider a fix trial whose prompt carries the line
 * `Trial repository: slang-coworkers/slang-trial-ab12`: the result is that repository.
 */
export function trialRepositoryOf(contents: readonly string[]): string {
  return oldestCapture(contents, TRIAL_REPOSITORY_RE);
}

/**
 * Return the trial id named on the `Evaluation trial id: <task>#r<k>.` line of the trial's
 * task prompt, or ''. Every kind of trial carries this line; for
 * `Evaluation trial id: slang-rev-0eb3530c1c#r1.` the result is `slang-rev-0eb3530c1c#r1`.
 */
export function trialIdOf(contents: readonly string[]): string {
  return oldestCapture(contents, TRIAL_ID_RE);
}

/**
 * Return the trial a session runs, read from its inbound history: its id and, for a fix
 * trial, its repository ('' for either when the session has no mailbox or no message names
 * one). The eval gate binds the session to both. A trial reads only its own answer
 * directory, because the trials of a job run side by side in one workspace and another
 * trial's directory can hold an answer to this task. A fix trial uses only its own
 * repository, because every other trial repository starts at another base commit, and a
 * later one can already hold this task's fix.
 */
export async function trialOf(agentGroupId: string, sessionId: string): Promise<{ id: string; repository: string }> {
  const history = await withExistingMailboxSession(agentGroupId, sessionId, (mailbox) => mailbox.getInboundHistory(50));
  const contents = (history ?? []).map((message) => message.content);
  return { id: trialIdOf(contents), repository: trialRepositoryOf(contents) };
}
