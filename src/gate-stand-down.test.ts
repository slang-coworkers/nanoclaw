// Tests for container/hooks/gate-stand-down.sh and container/hooks/lib/stand-down.sh: a send that
// starts work on a GitHub issue or pull request thread asks the decision model, in the
// background, what work the live thread lets the bot do (stand_down, limit or go_ahead), and the
// send is never blocked or delayed.
//
// A fake `gh` on PATH serves the issue and its comments and records each call; a fake `curl`
// records the request decide.sh sends and answers with FAKE_REPLY after FAKE_SLEEP seconds;
// decide.sh then appends one line to DECISIONS_LOG. The call is detached, so tests wait for it.

import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

const HOOK = path.resolve(process.cwd(), 'container', 'hooks', 'gate-stand-down.sh');
const LIB = path.resolve(process.cwd(), 'container', 'hooks', 'lib', 'stand-down.sh');
const hasJq = spawnSync('jq', ['--version']).status === 0;
const hasSetsid = spawnSync('sh', ['-c', 'command -v setsid']).status === 0;

const SHADOW = { NANOCLAW_DECISIONS: 'shadow', NANOCLAW_DECISION_MODEL: 'test/decision-model' };
const REPLY = { answers: { bot_work: { type: 'choice', choice: 'go_ahead', confidence: 0.96 } } };
const ISSUE = {
  title: 'Crash in the parser',
  state: 'open',
  body: 'Repro below.',
  user: { login: 'filer', type: 'User' },
  author_association: 'MEMBER',
  labels: [{ name: 'bug' }],
  assignees: [{ login: 'filer' }],
  milestone: null,
};
const comment = (login: string, body: string, type = 'User') => ({
  user: { login, type },
  author_association: 'MEMBER',
  created_at: '2026-01-02T03:04:05Z',
  body,
});

let tmp: string;
let log: string;
let sent: string;
let ghCalls: string;

beforeEach(() => {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'gate-stand-down-'));
  log = path.join(tmp, 'decisions.jsonl');
  sent = path.join(tmp, 'sent.json');
  ghCalls = path.join(tmp, 'gh-calls');
  fs.mkdirSync(path.join(tmp, 'bin'));
  fs.writeFileSync(
    path.join(tmp, 'bin', 'curl'),
    '#!/bin/sh\ncat > "$FAKE_SENT"\nsleep "${FAKE_SLEEP:-0}"\nprintf %s "$FAKE_REPLY"\n',
    { mode: 0o755 },
  );
  fs.writeFileSync(
    path.join(tmp, 'bin', 'gh'),
    '#!/bin/sh\necho "$*" >> "$FAKE_GH_CALLS"\n[ -n "${FAKE_GH_FAIL:-}" ] && exit 1\n' +
      'case "$*" in *comments*) cat "$FAKE_COMMENTS" ;; *) cat "$FAKE_ISSUE" ;; esac\n',
    { mode: 0o755 },
  );
  setThread(ISSUE, [comment('maintainer', 'Thanks, looking.')]);
});

afterEach(() => {
  fs.rmSync(tmp, { recursive: true, force: true });
});

function setThread(issue: object, comments: object[]): void {
  fs.writeFileSync(path.join(tmp, 'issue.json'), JSON.stringify(issue));
  fs.writeFileSync(path.join(tmp, 'comments.json'), JSON.stringify(comments));
}

function send(toolInput: object, env: Record<string, string> = {}) {
  const started = Date.now();
  const proc = spawnSync('bash', [HOOK], {
    input: JSON.stringify({ tool_name: 'mcp__nanoclaw__send_message', tool_input: toolInput }),
    env: {
      PATH: `${path.join(tmp, 'bin')}:${process.env.PATH || ''}`,
      HOME: tmp,
      DECISIONS_LOG: log,
      FAKE_SENT: sent,
      FAKE_REPLY: JSON.stringify(REPLY),
      FAKE_GH_CALLS: ghCalls,
      FAKE_ISSUE: path.join(tmp, 'issue.json'),
      FAKE_COMMENTS: path.join(tmp, 'comments.json'),
      ...env,
    },
    encoding: 'utf-8',
  });
  return { status: proc.status ?? -1, out: proc.stdout + proc.stderr, ms: Date.now() - started };
}

async function logged(ms = 6000): Promise<Record<string, unknown>> {
  const end = Date.now() + ms;
  for (;;) {
    if (fs.existsSync(log) && fs.readFileSync(log, 'utf-8').trim()) return JSON.parse(fs.readFileSync(log, 'utf-8'));
    if (Date.now() > end) throw new Error(`nothing logged after ${ms} ms`);
    await new Promise((r) => setTimeout(r, 25));
  }
}
const settle = () => new Promise((r) => setTimeout(r, 500));
const request = () => JSON.parse(fs.readFileSync(sent, 'utf-8'));
const DISPATCH = { to: 'example-triager', text: 'New issue: please triage.' };
const ON_ISSUE = { ...SHADOW, NANOCLAW_SESSION_THREAD_ID: 'gh-issue-example-org/widget-kit-42' };

describe.skipIf(!hasJq || !hasSetsid)('gate-stand-down.sh', () => {
  it('reads nothing and asks nothing unless decisions are on', async () => {
    const r = send(DISPATCH, { NANOCLAW_SESSION_THREAD_ID: 'gh-issue-example-org/widget-kit-42' });
    expect(r).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(false);
    expect(fs.existsSync(log)).toBe(false);
  });

  it('asks about the live thread of the session and logs the answer as `dispatched`', async () => {
    expect(send(DISPATCH, ON_ISSUE)).toMatchObject({ status: 0, out: '' });
    expect(await logged()).toMatchObject({
      workflow: 'stand-down',
      mode: 'shadow',
      answered: true,
      current: 'dispatched',
      ref: 'example-org/widget-kit#42',
      answers: REPLY.answers,
    });
    expect(fs.readFileSync(ghCalls, 'utf-8')).toContain('repos/example-org/widget-kit/issues/42');
    const req = request();
    expect(req.model).toBe('test/decision-model');
    expect(req.questions.bot_work.type).toBe('choice');
    expect(Object.keys(req.questions.bot_work.criteria).sort()).toEqual(['go_ahead', 'limit', 'stand_down']);
    expect(req.questions.bot_work.criteria.go_ahead).toMatch(/assignee/);
    expect(req.questions.bot_work.criteria.limit).toMatch(/fix pull request/);
    expect(req.state).toMatchObject({ title: ISSUE.title, labels: ['bug'], assignees: ['filer'], kind: 'issue' });
    expect(req.state.comments).toEqual([
      { login: 'maintainer', association: 'MEMBER', bot: false, at: '2026-01-02T03:04:05Z', body: 'Thanks, looking.' },
    ]);
  });

  it('reads the thread a send names over the session thread, pull requests included', async () => {
    send({ ...DISPATCH, thread_id: 'gh-pr-example-org/widget-kit-7' }, ON_ISSUE);
    expect(await logged()).toMatchObject({ ref: 'example-org/widget-kit#7' });
  });

  it('never delays the send, however slow the model is', async () => {
    const r = send(DISPATCH, { ...ON_ISSUE, FAKE_SLEEP: '3' });
    expect(r).toMatchObject({ status: 0, out: '' });
    expect(r.ms).toBeLessThan(2000);
    expect(await logged(8000)).toMatchObject({ workflow: 'stand-down', answered: true });
  });

  it('never blocks a send, in mode act too', async () => {
    const ask = { answers: { bot_work: { type: 'choice', choice: 'stand_down', confidence: 0.99 } } };
    const r = send(DISPATCH, { ...ON_ISSUE, NANOCLAW_DECISIONS_ACT: 'stand-down', FAKE_REPLY: JSON.stringify(ask) });
    expect(r).toMatchObject({ status: 0, out: '' });
    expect(await logged()).toMatchObject({ mode: 'act', answers: ask.answers });
  });

  it.each([
    ['a reply to the parent', { to: 'parent', text: 'done' }, ON_ISSUE],
    ['a send with no destination', { text: 'done' }, ON_ISSUE],
    ['a send on a thread that is not a GitHub issue', DISPATCH, { ...SHADOW, NANOCLAW_SESSION_THREAD_ID: 'chat-1' }],
  ])('leaves %s alone', async (_name, input, env) => {
    expect(send(input, env)).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(false);
    expect(fs.existsSync(log)).toBe(false);
  });

  it('asks nothing when the thread cannot be read', async () => {
    expect(send(DISPATCH, { ...ON_ISSUE, FAKE_GH_FAIL: '1' })).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(true);
    expect(fs.existsSync(log)).toBe(false);
  });
});

describe.skipIf(!hasJq)('stand-down.sh --request', () => {
  const build = (thread: object) =>
    JSON.parse(spawnSync('bash', [LIB, '--request'], { input: JSON.stringify(thread), encoding: 'utf-8' }).stdout);

  it('bounds the state on a long thread: the body, the first 5 and last 25 comments, each cut', () => {
    const comments = Array.from({ length: 80 }, (_, i) => comment(`user${i}`, `#${i} ` + 'x'.repeat(5000) + ' END'));
    const req = build({ issue: { ...ISSUE, body: 'y'.repeat(10_000) + ' no bot here, please' }, comments });
    expect(req.state.body.length).toBeLessThanOrEqual(4010);
    // The cut is in the middle, so an ask that closes a long text stays in.
    expect(req.state.body).toMatch(/^y+ \[\.\.\.\] y+ no bot here, please$/);
    expect(req.state.comments_total).toBe(80);
    expect(req.state.comments).toHaveLength(30);
    expect(req.state.comments.map((c: { login: string }) => c.login)).toEqual(
      [0, 1, 2, 3, 4, ...Array.from({ length: 25 }, (_, i) => 55 + i)].map((i) => `user${i}`),
    );
    for (const c of req.state.comments) {
      expect(c.body.length).toBeLessThanOrEqual(1210);
      expect(c.body.endsWith(' END')).toBe(true);
    }
    expect(JSON.stringify(req).length).toBeLessThan(50_000);
  });

  it('marks bot accounts, drops HTML comments and reads a pull request as one', () => {
    const req = build({
      issue: { ...ISSUE, pull_request: { url: 'x' }, body: 'Fix.<!-- hidden\nstate -->' },
      comments: [comment('helper[bot]', 'Summary', 'Bot'), comment('example-bot', 'Notice'), comment('dev', 'Ok')],
    });
    expect(req.state).toMatchObject({ kind: 'pull request', body: 'Fix.' });
    expect(req.state.comments.map((c: { bot: boolean }) => c.bot)).toEqual([true, true, false]);
  });
});
