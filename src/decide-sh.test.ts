import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

// container/hooks/lib/decide.sh asks the group's decision model typed questions.
// A fake `curl` on PATH records the body it was sent and answers with
// FAKE_REPLY, so these tests see exactly what the script sends and returns.

const SCRIPT = path.resolve(process.cwd(), 'container', 'hooks', 'lib', 'decide.sh');
let tmp: string;
let log: string;
let sent: string;

const REQUEST = {
  state: 'Maintainer: please leave this issue to me, bot.',
  questions: { stand_down: { type: 'noul', instructions: 'A person asked the bot not to work on this issue.' } },
};

function run(env: Record<string, string>, args: string[] = ['intake'], input: object | string = REQUEST) {
  const proc = spawnSync('bash', [SCRIPT, ...args], {
    input: typeof input === 'string' ? input : JSON.stringify(input),
    env: { PATH: `${tmp}:${process.env.PATH ?? ''}`, DECISIONS_LOG: log, FAKE_SENT: sent, ...env },
    encoding: 'utf-8',
  });
  return { status: proc.status, out: JSON.parse(proc.stdout) as Record<string, unknown> };
}
const logLines = (): Array<Record<string, unknown>> =>
  fs.existsSync(log)
    ? fs
        .readFileSync(log, 'utf-8')
        .split('\n')
        .filter(Boolean)
        .map((l) => JSON.parse(l))
    : [];

beforeEach(() => {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'decide-'));
  log = path.join(tmp, 'decisions.jsonl');
  sent = path.join(tmp, 'sent.json');
  fs.writeFileSync(path.join(tmp, 'curl'), '#!/bin/sh\ncat > "$FAKE_SENT"\nprintf %s "$FAKE_REPLY"\n', { mode: 0o755 });
});
afterEach(() => fs.rmSync(tmp, { recursive: true, force: true }));

const SHADOW = { NANOCLAW_DECISIONS: 'shadow', NANOCLAW_DECISION_MODEL: 'openai/gpt-6-luna-decisions' };

describe('decide.sh', () => {
  it('makes no call and records nothing unless the install opts in to shadow', () => {
    const r = run({ NANOCLAW_DECISION_MODEL: 'm' });
    expect(r.status).toBe(0);
    expect(r.out).toMatchObject({ answered: false, error: 'decisions are off' });
    expect(fs.existsSync(sent)).toBe(false);
    expect(logLines()).toEqual([]);
  });

  it('sends the request with the group decision model and returns the typed answers', () => {
    const reply = {
      answers: { stand_down: { type: 'noul', noul: 0.96 }, route: { type: 'refusal' } },
      usage: { cost: 0 },
    };
    const r = run({ ...SHADOW, FAKE_REPLY: JSON.stringify(reply) }, ['intake', 'dispatched', 'owner/repo#12']);
    expect(JSON.parse(fs.readFileSync(sent, 'utf-8'))).toEqual({ ...REQUEST, model: 'openai/gpt-6-luna-decisions' });
    expect(r.out).toMatchObject({
      answered: true,
      model: 'openai/gpt-6-luna-decisions',
      answers: { stand_down: { type: 'noul', noul: 0.96 } },
      refused: ['route'],
      error: null,
    });
    expect(logLines()).toEqual([
      expect.objectContaining({
        workflow: 'intake',
        mode: 'shadow',
        answered: true,
        current: 'dispatched',
        ref: 'owner/repo#12',
      }),
    ]);
    expect(logLines()[0]).not.toHaveProperty('request');
  });

  it('fails closed on an API error, and records it', () => {
    const r = run({ ...SHADOW, FAKE_REPLY: JSON.stringify({ error: { message: 'Model blocked by guardrail' } }) });
    expect(r.status).toBe(0);
    expect(r.out).toMatchObject({ answered: false, answers: {}, error: 'Model blocked by guardrail' });
    expect(logLines()).toEqual([
      expect.objectContaining({ answered: false, error: 'Model blocked by guardrail', request: REQUEST }),
    ]);
  });

  it('keeps the request of a timed-out call, so the question can be asked again', () => {
    fs.writeFileSync(path.join(tmp, 'curl'), '#!/bin/sh\necho "curl: (28) Operation timed out" >&2\nexit 28\n', {
      mode: 0o755,
    });
    expect(run(SHADOW, ['router', 'act', 'owner/repo#3']).out).toMatchObject({ answered: false });
    expect(logLines()).toEqual([
      expect.objectContaining({ workflow: 'router', ref: 'owner/repo#3', request: REQUEST }),
    ]);
  });

  it('fails closed on a reply that is not JSON', () => {
    expect(run({ ...SHADOW, FAKE_REPLY: '<html>502</html>' }).out).toMatchObject({
      answered: false,
      error: 'reply is not JSON',
    });
  });

  it('puts the workflows named in NANOCLAW_DECISIONS_ACT in mode act, and only when decisions are on', () => {
    const mode = (env: Record<string, string>, workflow: string) =>
      spawnSync('bash', [SCRIPT, '--mode', workflow], {
        env: { PATH: process.env.PATH ?? '', ...env },
        encoding: 'utf-8',
      }).stdout;
    const act = { NANOCLAW_DECISIONS_ACT: ' router, post-guard ' };
    expect(mode({ ...SHADOW, ...act }, 'router')).toBe('act\n');
    expect(mode({ ...SHADOW, ...act }, 'post-guard')).toBe('act\n');
    expect(mode({ ...SHADOW, ...act }, 'review-judge')).toBe('shadow\n');
    expect(mode({ ...SHADOW, ...act }, 'route')).toBe('shadow\n');
    expect(mode(act, 'router')).toBe('off\n');
  });

  it('records an act call with mode act', () => {
    const reply = { answers: { route: { type: 'choice', choice: 'plan', confidence: 0.9 } } };
    const r = run({ ...SHADOW, NANOCLAW_DECISIONS_ACT: 'router', FAKE_REPLY: JSON.stringify(reply) }, [
      'router',
      'act',
    ]);
    expect(r.out).toMatchObject({ answered: true, answers: { route: { choice: 'plan' } } });
    expect(logLines()).toEqual([expect.objectContaining({ workflow: 'router', mode: 'act', current: 'act' })]);
  });

  it('sends nothing for a request without questions', () => {
    const r = run(SHADOW, ['intake'], { state: 'x' });
    expect(r.out).toMatchObject({ answered: false, error: 'request needs state and questions' });
    expect(fs.existsSync(sent)).toBe(false);
  });
});
