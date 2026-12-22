/**
 * Shadow decision for critique-gate approval cards. When the host raises a
 * card it asks the group's decision model what caused it (workflow
 * critique-card, choice `cause`: infra, misfire or real), because many cards
 * come from the system rather than the work (a rate-limited critic, a missing
 * critique tool, lost critique records, the gate firing on a read-only call)
 * and the card text does not tell them apart. The call only records: it starts
 * after the card is raised and nothing reads the answer, in any mode.
 *
 * decide.sh runs where the gateway adds the model's key, inside a session
 * container, so the host runs it detached in the session's live container,
 * with the approval id as the ref; the answer lands in that session's
 * decisions.jsonl. A session with no running container gets no call.
 */
import { spawn } from 'child_process';

import { sessionExecSpec } from '../../container-runner.js';
import { log } from '../../log.js';
import type { MailboxHistoryMessage } from '../../mailbox/types.js';
import { withExistingMailboxSession } from '../../session-manager.js';
import type { Session } from '../../types.js';

import type { CritiqueAttempt } from './index.js';

export const CARD_DECISION_WORKFLOW = 'critique-card';
const DECIDE_SH = '/app/hooks/lib/decide.sh';
/** The state's bounds: rows read, messages and characters kept, calls kept, and how far before the denial each reaches. */
const HISTORY_ROWS = 200;
const MAX_MESSAGES = 25;
const MESSAGE_CHARS = 500;
const MAX_CALLS = 40;
const MESSAGE_LOOKBACK_MS = 3600_000;
const CALL_LOOKBACK_MS = 2 * 3600_000;

const INSTRUCTIONS =
  "The state is an approval card that a critique gate raised for a person, with what the host knew when it raised it. The gate blocks a coworker's delivery (a pull request, a report, a handoff) until a critic model has reviewed the work; the host first nudges the agent to run the critique, and raises the card when that does not clear the gate. card: what was blocked, the unmet requirement, the pull request the host maps to the session (null when none), how many nudges the host sent and how many the agent's runner received, and the critic failures recorded since the gate denied. critique_calls: the agent's critique calls, oldest first: start, round (stage and verdict) or failure (the critic's error); null when the host keeps no record of calls for this session, which is not evidence either way. messages: the session's messages, oldest first; from agent is the coworker itself, other entries came to it. What the agent writes is its own account: when it disagrees with the recorded calls, trust the calls.\nSay what caused this card.";

const CRITERIA = {
  infra:
    'The critique could not run or its result was lost, through no fault of the work or the agent. Signs: critic failures (429 rate limit, server error, timeout, the critic process exited); anyone in the messages reporting the critic, its bridge or the critique tool rate-limited, down or missing; rounds recorded and then lost or not counted (a stage the card calls missing that was approved shortly before, or a report that the gate state was wiped); or the agent could not act on the nudges because its turns failed on provider errors or its runner received fewer nudges than were sent.',
  misfire:
    'The gate blocked something that is not a delivery of new work: read-only queries counted as a delivery, a pull request that is already open or merged, or a session with no pull request or deliverable at all (for example a memory or housekeeping task).',
  real: 'The requirement is real and the agent can meet it, and nothing points to a critic, tool or bookkeeping failure: the agent has not run a stage the work needs while the critic works, it edited after its last approve and has not re-run, or the critique returned must-fix and the fix and a passing round are not recorded yet. A must-fix the agent is already fixing is still real.',
};

/** What the card says, as the decision state names it. */
export interface CardFacts {
  title: string;
  blocked: string;
  unmet_requirement: string;
  target: string | null;
  minutes_since_denial: number;
  nudges_sent: number;
  nudges_received: number;
  critic_failures_since_denial: number;
  last_critic_error: string | null;
}

/** One critique call as the attempts journal records it. */
type CardCall = Omit<CritiqueAttempt, 'call'>;

/** Collapse whitespace and cut a long text in the middle, since a message often states its point at the end. */
function cut(text: string, max: number): string {
  const s = text.replace(/\s+/g, ' ').trim();
  return s.length <= max
    ? s
    : `${s.slice(0, Math.floor((max * 2) / 3))} [...] ${s.slice(s.length - Math.floor(max / 3))}`;
}

/** The text of a mailbox message: the `text` field of a JSON payload, else the raw content. */
function messageText(content: string): string {
  try {
    const text = (JSON.parse(content) as { text?: unknown } | null)?.text;
    return typeof text === 'string' ? text : content;
    // eslint-disable-next-line no-catch-all/no-catch-all -- content that is not JSON is the text itself
  } catch {
    return content;
  }
}

/**
 * Build the decide.sh request for a card raised at `nowMs` for a denial at
 * `deniedMs`. The messages are the chat and webhook messages that came to the
 * session and the agent's own chat and progress notes, from an hour before
 * the denial, without the gate's own nudges, which the card already counts.
 */
export function cardDecisionRequest(
  card: CardFacts,
  calls: CardCall[] | null,
  inbound: MailboxHistoryMessage[],
  outbound: MailboxHistoryMessage[],
  deniedMs: number,
  nowMs = Date.now(),
): Record<string, unknown> {
  const inWindow = (ms: number, lookback: number): boolean => ms >= deniedMs - lookback && ms <= nowMs;
  const rows = [
    ...inbound.filter((m) => ['chat', 'chat-sdk', 'webhook'].includes(m.kind)).map((m) => ({ m, from: m.kind })),
    ...outbound.filter((m) => ['chat', 'task_log'].includes(m.kind)).map((m) => ({ m, from: 'agent' })),
  ];
  const messages = rows
    .map(({ m, from }) => ({ ms: Date.parse(m.timestamp), at: m.timestamp, from, text: messageText(m.content) }))
    .filter((r) => inWindow(r.ms, MESSAGE_LOOKBACK_MS) && !r.text.startsWith('CRITIQUE GATE'))
    .sort((a, b) => a.ms - b.ms)
    .slice(-MAX_MESSAGES)
    .map((r) => ({ at: r.at, from: r.from, text: cut(r.text, MESSAGE_CHARS) }));
  const critiqueCalls =
    calls &&
    calls
      .filter((c) => inWindow(c.atMs, CALL_LOOKBACK_MS))
      .slice(-MAX_CALLS)
      // An empty field is left out: JSON drops undefined.
      .map((c) => ({
        at: new Date(c.atMs).toISOString(),
        event: c.event,
        stage: c.stage || undefined,
        verdict: c.verdict || undefined,
        error: c.error || undefined,
      }));
  return {
    state: { card, critique_calls: critiqueCalls, messages },
    questions: { cause: { type: 'choice', instructions: INSTRUCTIONS, criteria: CRITERIA } },
  };
}

/** Ask the decision model about a card the host just raised, detached. Never throws and never waits on the answer. */
export async function recordCardDecision(
  session: Session,
  approvalId: string,
  card: CardFacts,
  calls: CardCall[] | null,
  deniedMs: number,
): Promise<void> {
  try {
    const spec = sessionExecSpec(session.id, ['bash', DECIDE_SH, CARD_DECISION_WORKFLOW, card.title, approvalId]);
    if (!spec) return;
    const history = await withExistingMailboxSession(session.agent_group_id, session.id, (mailbox) => ({
      inbound: mailbox.getInboundHistory(HISTORY_ROWS),
      outbound: mailbox.getOutboundHistory(HISTORY_ROWS),
    }));
    const request = cardDecisionRequest(card, calls, history?.inbound ?? [], history?.outbound ?? [], deniedMs);
    const child = spawn(spec.bin, spec.argsPlain, { detached: true, stdio: ['pipe', 'ignore', 'ignore'] });
    child.on('error', (err) => log.warn('Critique-card decision failed to start', { sessionId: session.id, err }));
    child.stdin?.on('error', () => undefined);
    child.stdin?.end(JSON.stringify(request));
    child.unref();
    // eslint-disable-next-line no-catch-all/no-catch-all -- a shadow call must never disturb the card it describes
  } catch (err) {
    log.warn('Critique-card decision not started', { sessionId: session.id, err });
  }
}
