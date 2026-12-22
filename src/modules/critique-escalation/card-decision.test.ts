// Tests for the critique-card shadow decision: the state the host builds for a
// card it raised, and the detached decide.sh call in the session's container.
import { EventEmitter } from 'events';

import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { MailboxHistoryMessage } from '../../mailbox/types.js';
import type { Session } from '../../types.js';

let execSpec: { bin: string; argsTty: string[]; argsPlain: string[] } | null = null;
const execSpecMock = vi.fn((_sessionId: string, command: string[]) =>
  execSpec ? { ...execSpec, argsPlain: [...execSpec.argsPlain, ...command] } : null,
);
vi.mock('../../container-runner.js', () => ({
  sessionExecSpec: (sessionId: string, command: string[]) => execSpecMock(sessionId, command),
}));

let inbound: MailboxHistoryMessage[] = [];
let outbound: MailboxHistoryMessage[] = [];
vi.mock('../../session-manager.js', () => ({
  withExistingMailboxSession: (_ag: string, _s: string, action: (m: unknown) => unknown) =>
    Promise.resolve(action({ getInboundHistory: () => inbound, getOutboundHistory: () => outbound })),
}));

interface FakeChild extends EventEmitter {
  stdin: { written: string; on: () => void; end: (s: string) => void };
  unref: () => void;
  unrefed: boolean;
}
const children: FakeChild[] = [];
const spawnMock = vi.fn((_bin: string, _args: string[], _opts: unknown) => {
  const child = new EventEmitter() as FakeChild;
  child.stdin = {
    written: '',
    on: () => undefined,
    end: (s: string) => {
      child.stdin.written = s;
    },
  };
  child.unrefed = false;
  child.unref = () => {
    child.unrefed = true;
  };
  children.push(child);
  return child;
});
vi.mock('child_process', () => ({ spawn: (...a: [string, string[], unknown]) => spawnMock(...a) }));

const { cardDecisionRequest, recordCardDecision } = await import('./card-decision.js');

const DENIED = Date.parse('2026-01-01T10:00:00Z');
const NOW = DENIED + 30 * 60_000;
const at = (min: number): string => new Date(DENIED + min * 60_000).toISOString();
const card = {
  title: 'agent could not self-heal',
  blocked: 'PR creation',
  unmet_requirement: 'missing critique stages: PLAN_REVIEW',
  target: 'owner/repo#12',
  minutes_since_denial: 30,
  nudges_sent: 3,
  nudges_received: 1,
  critic_failures_since_denial: 2,
  last_critic_error: '429 Too Many Requests',
};
const session = { id: 'sess-1', agent_group_id: 'ag-1' } as Session;

beforeEach(() => {
  execSpec = null;
  inbound = [];
  outbound = [];
  children.length = 0;
  spawnMock.mockClear();
  execSpecMock.mockClear();
});

describe('cardDecisionRequest', () => {
  it('asks one choice question, cause: infra, misfire or real', () => {
    const req = cardDecisionRequest(card, [], [], [], DENIED, NOW) as {
      questions: { cause: { type: string; criteria: Record<string, string> } };
    };
    expect(req.questions.cause.type).toBe('choice');
    expect(Object.keys(req.questions.cause.criteria)).toEqual(['infra', 'misfire', 'real']);
  });

  it('keeps the critique calls from two hours before the denial to the card, and null when there is no record', () => {
    const calls = [
      { event: 'round', atMs: DENIED - 3 * 3600_000, stage: 'PLAN_REVIEW', verdict: 'approve', error: '' },
      { event: 'failure', atMs: DENIED + 60_000, stage: '', verdict: '', error: '429' },
      { event: 'start', atMs: NOW + 60_000, stage: 'PLAN_REVIEW', verdict: '', error: '' },
    ];
    const state = (cardDecisionRequest(card, calls, [], [], DENIED, NOW) as { state: Record<string, unknown> }).state;
    expect(state.card).toEqual(card);
    expect(state.critique_calls).toEqual([{ at: at(1), event: 'failure', error: '429' }]);
    const none = (cardDecisionRequest(card, null, [], [], DENIED, NOW) as { state: Record<string, unknown> }).state;
    expect(none.critique_calls).toBeNull();
  });

  it("keeps the session's chat, webhooks and the agent's notes from an hour before the denial, oldest first, without the gate's nudges", () => {
    inbound = [
      { timestamp: at(5), kind: 'chat', content: JSON.stringify({ text: 'CRITIQUE GATE BLOCKED your PR creation' }) },
      { timestamp: at(-90), kind: 'chat', content: JSON.stringify({ text: 'too early' }) },
      { timestamp: at(2), kind: 'system', content: '{"type":"cli_response"}' },
      { timestamp: at(-10), kind: 'webhook', content: '{"event":"github.pr_merged"}' },
      { timestamp: at(-20), kind: 'chat', content: JSON.stringify({ text: 'the critic returns 429' }) },
    ];
    outbound = [
      { timestamp: at(3), kind: 'chat', content: JSON.stringify({ text: `start ${'x'.repeat(2000)} end` }) },
      { timestamp: at(4), kind: 'system', content: '{"action":"cli_request"}' },
      { timestamp: at(1), kind: 'task_log', content: JSON.stringify({ text: 'subagents running' }) },
    ];
    const state = (
      cardDecisionRequest(card, [], inbound, outbound, DENIED, NOW) as {
        state: { messages: Array<{ at: string; from: string; text: string }> };
      }
    ).state;
    expect(state.messages.map((m) => [m.from, m.text.slice(0, 22)])).toEqual([
      ['chat', 'the critic returns 429'],
      ['webhook', '{"event":"github.pr_me'],
      ['agent', 'subagents running'],
      ['agent', 'start xxxxxxxxxxxxxxxx'],
    ]);
    const long = state.messages[3].text;
    expect(long.length).toBeLessThanOrEqual(510);
    expect(long).toContain(' [...] ');
    expect(long.endsWith(' end')).toBe(true);
  });
});

describe('recordCardDecision', () => {
  it('makes no call when the session has no running container', async () => {
    await recordCardDecision(session, 'appr-1', card, [], DENIED);
    expect(execSpecMock).toHaveBeenCalledOnce();
    expect(spawnMock).not.toHaveBeenCalled();
  });

  it("runs decide.sh detached in the session's container, with the card's title as the outcome and the approval id as the ref", async () => {
    execSpec = { bin: 'docker', argsTty: [], argsPlain: ['exec', '-i', 'ctr'] };
    inbound = [{ timestamp: at(-5), kind: 'chat', content: JSON.stringify({ text: 'hello' }) }];
    await recordCardDecision(session, 'appr-1', card, [], DENIED);
    expect(execSpecMock).toHaveBeenCalledWith('sess-1', [
      'bash',
      '/app/hooks/lib/decide.sh',
      'critique-card',
      'agent could not self-heal',
      'appr-1',
    ]);
    expect(spawnMock).toHaveBeenCalledOnce();
    const [bin, args, opts] = spawnMock.mock.calls[0];
    expect(bin).toBe('docker');
    expect(args.slice(0, 3)).toEqual(['exec', '-i', 'ctr']);
    expect(opts).toMatchObject({ detached: true });
    const sent = JSON.parse(children[0].stdin.written);
    expect(sent.state.card).toEqual(card);
    expect(sent.state.messages).toHaveLength(1);
    expect(sent.questions.cause.type).toBe('choice');
    expect(children[0].unrefed).toBe(true);
  });

  it('never throws, even when the container cannot be reached', async () => {
    execSpecMock.mockImplementationOnce(() => {
      throw new Error('runtime gone');
    });
    await expect(recordCardDecision(session, 'appr-1', card, [], DENIED)).resolves.toBeUndefined();
    execSpec = { bin: 'docker', argsTty: [], argsPlain: [] };
    await recordCardDecision(session, 'appr-1', card, [], DENIED);
    expect(() => children[0].emit('error', new Error('ENOENT'))).not.toThrow();
  });
});
