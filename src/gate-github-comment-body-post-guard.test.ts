// Tests for the shadow post guard in container/hooks/gate-github-comment-body.sh
// (+ lib/github_comment_body.py): with NANOCLAW_DECISIONS=shadow the gate sends the text a call
// would post to lib/decide.sh (workflow `post-guard`) in the background, with its own verdict as
// the current outcome, and its exit code and output stay the same.
//
// A fake `curl` on PATH records the request decide.sh sends and answers with FAKE_REPLY after
// FAKE_SLEEP seconds; decide.sh then appends one line to DECISIONS_LOG. The call is detached, so
// each test waits for that line.

import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

const SCRIPT = path.resolve(process.cwd(), 'container', 'hooks', 'gate-github-comment-body.sh');
const LIB = path.resolve(process.cwd(), 'container', 'hooks', 'lib', 'github_comment_body.py');
const hasPython = spawnSync('python3', ['--version']).status === 0;
const hasJq = spawnSync('jq', ['--version']).status === 0;

const SHADOW = { NANOCLAW_DECISIONS: 'shadow', NANOCLAW_DECISION_MODEL: 'test/decision-model' };
const REPLY = {
  answers: { internal_leak: { type: 'noul', noul: 0.92 }, broken_post: { type: 'noul', noul: 0.03 } },
};
const COMMENT = 'Fixed in the linked PR; the build on host.example.internal passes now.\n';

let tmp: string;
let log: string;
let sent: string;

beforeEach(() => {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'gate-post-guard-'));
  log = path.join(tmp, 'decisions.jsonl');
  sent = path.join(tmp, 'sent.json');
  fs.mkdirSync(path.join(tmp, 'bin'));
  fs.writeFileSync(
    path.join(tmp, 'bin', 'curl'),
    '#!/bin/sh\ncat > "$FAKE_SENT"\nsleep "${FAKE_SLEEP:-0}"\nprintf %s "$FAKE_REPLY"\n',
    { mode: 0o755 },
  );
});

afterEach(() => {
  fs.rmSync(tmp, { recursive: true, force: true });
});

function run(toolName: string, toolInput: object, env: Record<string, string> = {}, argv: string[] = [SCRIPT]) {
  const started = Date.now();
  const proc = spawnSync(argv[0].endsWith('.py') ? 'python3' : 'bash', argv, {
    input: JSON.stringify({ tool_name: toolName, tool_input: toolInput, cwd: tmp }),
    env: {
      PATH: `${path.join(tmp, 'bin')}:${process.env.PATH || ''}`,
      HOME: tmp,
      DECISIONS_LOG: log,
      FAKE_SENT: sent,
      FAKE_REPLY: JSON.stringify(REPLY),
      ...env,
    },
    encoding: 'utf-8',
  });
  return { status: proc.status ?? -1, stderr: (proc.stderr ?? '').trim(), ms: Date.now() - started };
}

const bash = (command: string, env: Record<string, string> = {}) => run('Bash', { command }, env);

function file(name: string, text: string): string {
  const p = path.join(tmp, name);
  fs.writeFileSync(p, text);
  return p;
}

/** The decisions.jsonl lines once decide.sh has written `n` of them; throws after `ms`. */
async function logged(n = 1, ms = 6000): Promise<Array<Record<string, unknown>>> {
  const end = Date.now() + ms;
  for (;;) {
    const lines = fs.existsSync(log) ? fs.readFileSync(log, 'utf-8').split('\n').filter(Boolean) : [];
    if (lines.length >= n) return lines.map((l) => JSON.parse(l));
    if (Date.now() > end) throw new Error(`decisions.jsonl has ${lines.length} of ${n} lines after ${ms} ms`);
    await new Promise((r) => setTimeout(r, 25));
  }
}
const request = () => JSON.parse(fs.readFileSync(sent, 'utf-8'));
const settle = () => new Promise((r) => setTimeout(r, 500));

describe.skipIf(!hasPython || !hasJq)('gate-github-comment-body.sh shadow post guard', () => {
  it('sends the posted text and target with both questions, and logs the answers as `allowed`', async () => {
    const body = file('c.md', COMMENT);
    const r = bash(`gh pr comment 7 -R example-org/widgets --body-file ${body}`, SHADOW);
    expect(r).toMatchObject({ status: 0, stderr: '' });

    const [line] = await logged();
    expect(line).toMatchObject({
      workflow: 'post-guard',
      mode: 'shadow',
      answered: true,
      current: 'allowed',
      answers: REPLY.answers,
    });
    const req = request();
    expect(req.model).toBe('test/decision-model');
    expect(req.state).toContain('example-org/widgets');
    expect(req.state).toContain(COMMENT);
    expect(Object.keys(req.questions).sort()).toEqual(['broken_post', 'internal_leak']);
    for (const q of Object.values(req.questions) as Array<Record<string, string>>) {
      expect(q.type).toBe('noul');
      expect(q.instructions.length).toBeGreaterThan(20);
    }
    // The log holds the answers, never the posted text.
    expect(fs.readFileSync(log, 'utf-8')).not.toContain('host.example.internal');
  });

  it('logs `denied` for a body the gate refuses, and the refusal is unchanged', async () => {
    const cmd = 'gh api repos/example-org/widgets/issues/7/comments -f body=@/tmp/comment.md';
    const off = bash(cmd);
    const on = bash(cmd, SHADOW);
    expect(off.status).toBe(2);
    expect(on).toMatchObject({ status: off.status, stderr: off.stderr });
    expect((await logged())[0]).toMatchObject({ workflow: 'post-guard', current: 'denied' });
    expect(request().state).toContain('@/tmp/comment.md');
    expect(request().state).toContain('example-org/widgets');
  });

  it('names the target from a GitHub MCP tool call', async () => {
    const r = run(
      'mcp__github__add_issue_comment',
      { owner: 'example-org', repo: 'widgets', issue_number: 7, body: COMMENT },
      SHADOW,
    );
    expect(r.status).toBe(0);
    expect((await logged())[0]).toMatchObject({ current: 'allowed' });
    expect(request().state).toContain('GitHub repository example-org/widgets');
  });

  it('names the target from a variable set in the command, and not from a link in the body', async () => {
    const body = file('c.md', 'See https://github.com/other-org/gadgets/pull/1 for the fix.\n');
    bash(`REPO=example-org/widgets; gh api "repos/$REPO/issues/7/comments" -F body=@${body}`, SHADOW);
    await logged();
    expect(request().state).toContain('GitHub repository example-org/widgets;');
    fs.rmSync(log);
    bash(`gh issue comment 7 --body "$(cat ${body})"`, SHADOW);
    await logged();
    expect(request().state).toContain('GitHub repository (not named in the call)');
  });

  it('sends at most a few KB of a long body', async () => {
    bash(`gh issue comment 7 --body-file ${file('long.md', 'x'.repeat(20000))}`, SHADOW);
    await logged();
    expect(request().state.length).toBeLessThan(4300);
  });

  it('returns before the decision model answers', async () => {
    const r = bash(`gh issue comment 7 --body-file ${file('c.md', COMMENT)}`, { ...SHADOW, FAKE_SLEEP: '3' });
    expect(r.status).toBe(0);
    expect(r.ms).toBeLessThan(1500);
    expect((await logged())[0]).toMatchObject({ answered: true, current: 'allowed' });
  });

  it('makes no call unless NANOCLAW_DECISIONS=shadow', async () => {
    const body = file('c.md', COMMENT);
    expect(bash(`gh issue comment 7 --body-file ${body}`).status).toBe(0);
    expect(bash(`gh issue comment 7 --body-file ${body}`, { NANOCLAW_DECISIONS: 'off' }).status).toBe(0);
    await settle();
    expect(fs.existsSync(sent)).toBe(false);
    expect(fs.existsSync(log)).toBe(false);
  });

  it('makes no call for a check rerun without --post-guard, or a call with no text to read', async () => {
    const body = file('c.md', COMMENT);
    expect(run('Bash', { command: `gh issue comment 7 --body-file ${body}` }, SHADOW, [LIB]).status).toBe(0);
    expect(bash('gh issue comment 7 --body "$(generate-comment)"', SHADOW).status).toBe(0);
    expect(bash('gh issue view 7 --comments', SHADOW).status).toBe(0);
    await settle();
    expect(fs.existsSync(log)).toBe(false);
  });

  it('gives the same exit code and output with the flag off and on', async () => {
    const memo = file('memo.md', '---\ntype: comment\ntitle: draft\n---\n\nBody.\n');
    const ok = file('ok.md', COMMENT);
    const cases: Array<[string, object]> = [
      ['Bash', { command: `gh issue comment 7 --body-file ${ok}` }],
      ['Bash', { command: `gh issue comment 7 --body-file ${memo}` }],
      ['Bash', { command: 'gh pr comment 7 --body "@/tmp/comment.md"' }],
      ['Bash', { command: `gh pr create -t T --body-file ${ok}` }],
      ['Bash', { command: 'git status' }],
      ['mcp__github__add_issue_comment', { owner: 'o', repo: 'r', issue_number: 1, body: '@/tmp/comment.md' }],
    ];
    for (const [tool, input] of cases) {
      const off = run(tool, input);
      const on = run(tool, input, SHADOW);
      expect({ status: on.status, stderr: on.stderr }).toEqual({ status: off.status, stderr: off.stderr });
    }
    // Every case but `git status` posts a body: two allowed, three denied.
    expect((await logged(5)).map((l) => l.current).sort()).toEqual([
      'allowed',
      'allowed',
      'denied',
      'denied',
      'denied',
    ]);
  });
});

// With post-guard in NANOCLAW_DECISIONS_ACT the gate waits for the answers on a body its own
// rules allow and refuses one the model judges broken or leaking with high probability.
describe.skipIf(!hasPython || !hasJq)('gate-github-comment-body.sh post guard in mode act', () => {
  const ACT = { ...SHADOW, NANOCLAW_DECISIONS_ACT: 'post-guard' };
  const answers = (internal_leak: number, broken_post: number) =>
    JSON.stringify({
      answers: {
        internal_leak: { type: 'noul', noul: internal_leak },
        broken_post: { type: 'noul', noul: broken_post },
      },
    });
  const post = (env: Record<string, string>) =>
    bash(`gh pr comment 7 -R example-org/widgets --body-file ${file('c.md', COMMENT)}`, { ...ACT, ...env });

  it.each([
    ['a likely leak', answers(0.97, 0.01), 'internal host'],
    ['a likely broken post', answers(0.1, 0.93), 'not a real comment'],
  ])('refuses %s, and logs the call as act', (_what, reply, why) => {
    const r = post({ FAKE_REPLY: reply });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain(why);
    expect(r.stderr).toContain('Rewrite it');
    const [line] = fs
      .readFileSync(log, 'utf-8')
      .split('\n')
      .filter(Boolean)
      .map((l) => JSON.parse(l));
    expect(line).toMatchObject({ workflow: 'post-guard', mode: 'act', current: 'act' });
  });

  it.each([
    ['answers below the bars', { FAKE_REPLY: answers(0.92, 0.5) }],
    ['an error', { FAKE_REPLY: JSON.stringify({ error: { message: 'Model blocked by guardrail' } }) }],
    ['a refusal', { FAKE_REPLY: JSON.stringify({ answers: { internal_leak: { type: 'refusal' } } }) }],
  ])('allows the post on %s', (_what, env) => {
    expect(post(env)).toMatchObject({ status: 0, stderr: '' });
  });

  it('allows the post when no answer comes within 4 s, and stops the call', { timeout: 15000 }, () => {
    const r = post({ FAKE_SLEEP: '8' });
    expect(r).toMatchObject({ status: 0, stderr: '' });
    expect(r.ms).toBeLessThan(5000);
  });

  it('keeps the rules’ own refusal and asks nothing for a body they refuse', () => {
    const cmd = 'gh api repos/example-org/widgets/issues/7/comments -f body=@/tmp/comment.md';
    const off = bash(cmd);
    const on = bash(cmd, { ...ACT, FAKE_REPLY: answers(0.99, 0.99) });
    expect(on).toMatchObject({ status: 2, stderr: off.stderr });
    expect(fs.existsSync(sent)).toBe(false);
  });
});
