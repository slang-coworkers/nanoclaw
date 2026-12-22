// Tests for container/hooks/triage-severity.sh and container/hooks/lib/issue-severity.sh: a
// triager's [Triage] report on a shader-slang/slang issue asks the decision model, in the
// background, how severe the issue is, and logs the answer beside the triager's own severity and
// priority. The send is never blocked or delayed.
//
// A fake `gh` on PATH serves the issue and records each call; a fake `curl` records the request
// decide.sh sends and answers with FAKE_REPLY after FAKE_SLEEP seconds; decide.sh then appends one
// line to DECISIONS_LOG. The call is detached, so tests wait for it.

import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

const HOOK = path.resolve(process.cwd(), 'container', 'hooks', 'triage-severity.sh');
const LIB = path.resolve(process.cwd(), 'container', 'hooks', 'lib', 'issue-severity.sh');
const hasJq = spawnSync('jq', ['--version']).status === 0;
const hasSetsid = spawnSync('sh', ['-c', 'command -v setsid']).status === 0;

const SHADOW = { NANOCLAW_DECISIONS: 'shadow', NANOCLAW_DECISION_MODEL: 'test/decision-model' };
const REPLY = { answers: { severity: { type: 'score', score: 2.1, probabilities: { '2': 0.9, '3': 0.1 } } } };
const ISSUE = {
  title: 'Crash in the parser',
  body: '<!-- template hint -->\nCompiling the shader below crashes slangc.',
  labels: [{ name: 'bug' }],
  user: { login: 'filer', type: 'User' },
};
const REPORT = {
  to: 'parent',
  text:
    '[Triage] shader-slang/slang#42: Crash in the parser\n' +
    '- **Classification:** bug / Medium / frontend (parser) / P2. Duplicate: no.\n' +
    '- **Summary:** the parser reads past the end of a generic argument list.',
};

let tmp: string;
let log: string;
let sent: string;
let ghCalls: string;

beforeEach(() => {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'triage-severity-'));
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
    '#!/bin/sh\necho "$*" >> "$FAKE_GH_CALLS"\n[ -n "${FAKE_GH_FAIL:-}" ] && exit 1\ncat "$FAKE_ISSUE"\n',
    { mode: 0o755 },
  );
  setIssue(ISSUE);
});

afterEach(() => {
  fs.rmSync(tmp, { recursive: true, force: true });
});

function setIssue(issue: object): void {
  fs.writeFileSync(path.join(tmp, 'issue.json'), JSON.stringify(issue));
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

describe.skipIf(!hasJq || !hasSetsid)('triage-severity.sh', () => {
  it('reads nothing and asks nothing unless decisions are on', async () => {
    expect(send(REPORT)).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(false);
    expect(fs.existsSync(log)).toBe(false);
  });

  it("asks about the reported issue and logs the triager's severity and priority as current", async () => {
    expect(send(REPORT, SHADOW)).toMatchObject({ status: 0, out: '' });
    expect(await logged()).toMatchObject({
      workflow: 'issue-severity',
      mode: 'shadow',
      answered: true,
      current: 'medium P2',
      ref: 'shader-slang/slang#42',
      answers: REPLY.answers,
    });
    expect(fs.readFileSync(ghCalls, 'utf-8')).toContain('repos/shader-slang/slang/issues/42');
    const req = request();
    expect(req.model).toBe('test/decision-model');
    // The state is the report alone: labels and the template's HTML comment stay out.
    expect(req.state).toEqual({ title: ISSUE.title, body: 'Compiling the shader below crashes slangc.' });
    expect(req.questions.severity.type).toBe('score');
    expect(req.questions.severity.criteria).toHaveLength(4);
    expect(req.questions.severity.criteria[0]).toMatch(/^No defect/);
    expect(req.questions.severity.criteria[3]).toMatch(/^Critical: a regression/);
  });

  it('never delays the send, however slow the model is', async () => {
    const r = send(REPORT, { ...SHADOW, FAKE_SLEEP: '3' });
    expect(r).toMatchObject({ status: 0, out: '' });
    expect(r.ms).toBeLessThan(2000);
    expect(await logged(8000)).toMatchObject({ workflow: 'issue-severity', answered: true });
  });

  it.each([
    [
      'a later [Triage] note without a classification',
      { to: 'parent', text: '[Triage] shader-slang/slang#42 — comment posted.' },
    ],
    ['a message that is not a [Triage] report', { to: 'parent', text: 'Classification: bug / high / IR / P1' }],
    [
      'an issue on a repository the question was not measured on',
      { ...REPORT, text: REPORT.text.replace('shader-slang/slang', 'example-org/widget-kit') },
    ],
  ])('leaves %s alone', async (_name, input) => {
    expect(send(input, SHADOW)).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(false);
    expect(fs.existsSync(log)).toBe(false);
  });

  it.each([
    ['the issue cannot be read', { FAKE_GH_FAIL: '1' }, ISSUE],
    ['the issue has an empty body', {}, { ...ISSUE, body: '  <!-- only the template -->\n ' }],
  ])('asks nothing when %s', async (_name, env, issue) => {
    setIssue(issue);
    expect(send(REPORT, { ...SHADOW, ...env })).toMatchObject({ status: 0, out: '' });
    await settle();
    expect(fs.existsSync(ghCalls)).toBe(true);
    expect(fs.existsSync(log)).toBe(false);
  });
});

describe.skipIf(!hasJq)('issue-severity.sh --request', () => {
  const build = (issue: object) =>
    JSON.parse(spawnSync('bash', [LIB, '--request'], { input: JSON.stringify(issue), encoding: 'utf-8' }).stdout);

  it('cuts a long body in the middle to 4000 characters, keeping its start and its end', () => {
    const req = build({ ...ISSUE, body: 'Repro: ' + 'x'.repeat(10_000) + ' worked in v2025.1' });
    expect(req.state.body.length).toBe(4006);
    expect(req.state.body).toMatch(/^Repro: x+ \[\.\.\.\] x+ worked in v2025\.1$/);
  });

  it('reads a null body as empty', () => {
    expect(build({ title: 'Only a title', body: null }).state).toEqual({ title: 'Only a title', body: '' });
  });
});
