import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

// container/hooks/lib/requirement-followup.sh asks the decision model, in shadow mode, whether the
// new code addresses each maintainer requirement a critique round graded. track-critique.sh runs
// it detached. A fake `curl` on PATH appends each request body it is sent to FAKE_SENT and
// answers yes, so these tests see exactly what reaches the model. When mawk or busybox is
// installed it stands in for `awk`, as in the container.

const HOOKS = path.resolve(process.cwd(), 'container', 'hooks');
const FOLLOWUP = path.join(HOOKS, 'lib', 'requirement-followup.sh');
const TRACK = path.join(HOOKS, 'track-critique.sh');
const REVIEWER = 'You are an independent reviewer with read-only intent.\nReturn ONLY the structured output below.';
const URL1 = 'https://github.com/o/r/issues/1#issuecomment-11';
const URL2 = 'https://github.com/o/r/issues/1#issuecomment-12';
const MAWK = spawnSync('sh', ['-c', 'command -v mawk || command -v busybox'], { encoding: 'utf-8' })
  .stdout.trim()
  .split('\n')[0];
const REPLY = JSON.stringify({ answers: { addressed: { type: 'noul', noul: 0.9 } } });

let tmp: string;
let repo: string;
let state: string;
let sent: string;

const git = (...args: string[]) =>
  spawnSync('git', ['-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@example.com', ...args], { encoding: 'utf-8' });
function commit(file: string, text: string): void {
  fs.writeFileSync(path.join(repo, file), text);
  git('add', file);
  git('commit', '-qm', file);
}

function env(extra: Record<string, string> = {}): NodeJS.ProcessEnv {
  return {
    PATH: `${tmp}/bin:${process.env.PATH ?? ''}`,
    HOME: tmp,
    WORKFLOW_STATE_FILE: state,
    FAKE_SENT: sent,
    FAKE_REPLY: REPLY,
    NANOCLAW_DECISIONS: 'shadow',
    NANOCLAW_DECISION_MODEL: 'nvidia/nemotron-3.5-decision-8b',
    ...extra,
  };
}

function initial(requirements: string, grades: string, artifacts = `run git diff master..HEAD in ${repo}`) {
  const prompt =
    `STAGE: CODE_REVIEW\nROUND: 1/3\n${requirements}\n\nTASK (verbatim — only you have this, codex cannot read it from disk):\nfix it\n\n` +
    `WHAT I DID: fixed\nWHY: because\nARTIFACTS (read these yourself): ${artifacts}`;
  return {
    tool_name: 'mcp__codex__codex',
    tool_input: { prompt, 'developer-instructions': REVIEWER, cwd: '/workspace/agent' },
    tool_response: JSON.stringify({
      threadId: 't-1',
      content: `### Verdict\nmust-fix\n\n### Requirements\n${grades}\n\n### Must-fix\n- 1. x`,
    }),
  };
}
const reply = (grades: string) => ({
  tool_name: 'mcp__codex__codex-reply',
  tool_input: { threadId: 't-1', prompt: 'ROUND: 2/3 — addressed 1 — re-verify' },
  tool_response: JSON.stringify({ threadId: 't-1', content: `### Verdict\napprove\n\n### Requirements\n${grades}` }),
});

function followup(payload: object, extra: Record<string, string> = {}) {
  return spawnSync('bash', [FOLLOWUP, 't-1'], { input: JSON.stringify(payload), env: env(extra), encoding: 'utf-8' });
}
/** One request body the fake curl received, or one decisions.jsonl line. */
interface Logged {
  model?: string;
  state?: string;
  questions?: unknown;
  workflow?: string;
  current?: string;
}
const readLines = (f: string): Logged[] =>
  fs.existsSync(f)
    ? fs
        .readFileSync(f, 'utf-8')
        .split('\n')
        .filter(Boolean)
        .map((l) => JSON.parse(l))
    : [];
const bodies = () => readLines(sent);
const decisions = () => readLines(path.join(tmp, 'decisions.jsonl'));

beforeEach(() => {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'req-followup-'));
  repo = path.join(tmp, 'wt-1');
  state = path.join(tmp, 'workflow-state.json');
  sent = path.join(tmp, 'sent.jsonl');
  fs.mkdirSync(path.join(tmp, 'bin'));
  fs.writeFileSync(
    path.join(tmp, 'bin', 'curl'),
    '#!/bin/sh\n[ -n "${FAKE_DELAY:-}" ] && sleep "$FAKE_DELAY"\ntr -d "\\n" >> "$FAKE_SENT"\necho >> "$FAKE_SENT"\nprintf %s "$FAKE_REPLY"\n',
    { mode: 0o755 },
  );
  if (MAWK) fs.symlinkSync(MAWK, path.join(tmp, 'bin', 'awk'));
  fs.mkdirSync(repo);
  spawnSync('git', ['init', '-q', '-b', 'master', repo]);
  commit('a.cpp', 'int a = 0;\n');
  git('checkout', '-qb', 'fix');
  commit('a.cpp', 'int a = 1;\n');
  commit('b.cpp', 'int b = 2;\n');
});
afterEach(() => fs.rmSync(tmp, { recursive: true, force: true }));

describe('requirement-followup.sh', () => {
  it('asks once per graded requirement, with the item, the cited part of the diff and the grade', () => {
    const reqs = `REQUIREMENTS:\nR1. "set a to one" — ${URL1}\nR2. "add b" — ${URL2}`;
    followup(initial(reqs, '- R1: met — a.cpp:1\n- R2: missed — nothing adds b'));

    const [r1, r2] = bodies();
    expect(bodies()).toHaveLength(2);
    expect(r1.model).toBe('nvidia/nemotron-3.5-decision-8b');
    expect(r1.questions).toEqual({
      addressed: { type: 'noul', instructions: 'The new code fully addresses this item.' },
    });
    expect(r1.state).toContain(`R1. "set a to one" — ${URL1}`);
    expect(r1.state).toContain('+int a = 1;');
    expect(r1.state).not.toContain('b.cpp');
    expect(r2.state).toContain(`R2. "add b" — ${URL2}`);
    expect(r2.state).toContain('+int b = 2;');
    expect(decisions().map((d) => [d.workflow, d.current])).toEqual([
      ['review-followup', 'addressed'],
      ['review-followup', 'open'],
    ]);
  });

  it('judges a re-verify reply against the new head, with the requirements its thread saved', () => {
    followup(initial(`REQUIREMENTS:\nR1. "set a to three" — ${URL1}`, '- R1: partial — a.cpp still sets 1'));
    commit('a.cpp', 'int a = 3;\n');
    followup(reply('- R1: met — a.cpp:1'));

    const [first, second] = bodies();
    expect(first.state).toContain('+int a = 1;');
    expect(second.state).toContain('R1. "set a to three"');
    expect(second.state).toContain('+int a = 3;');
    expect(decisions().map((d) => d.current)).toEqual(['open', 'addressed']);
  });

  it.each([
    ['the requirements are none', 'REQUIREMENTS: none — no maintainer comment', '- none', undefined],
    ['the artifacts name no git diff', `REQUIREMENTS:\nR1. "x" — ${URL1}`, '- R1: met', `${repo}/a.cpp`],
    ['the artifacts name no checkout', `REQUIREMENTS:\nR1. "x" — ${URL1}`, '- R1: met', 'run git diff master..HEAD'],
  ])('asks nothing when %s', (_why, reqs, grades, artifacts) => {
    expect(followup(initial(reqs, grades, artifacts)).status).toBe(0);
    expect(bodies()).toEqual([]);
  });

  it('asks nothing for a reply on a thread it never saw', () => {
    expect(followup(reply('- R1: met')).status).toBe(0);
    expect(bodies()).toEqual([]);
  });
});

describe('track-critique.sh runs the follow-up check only in shadow mode, without changing the round', () => {
  const PAYLOAD = () => initial(`REQUIREMENTS:\nR1. "set a to one" — ${URL1}`, '- R1: met — a.cpp:1');
  function track(mode: string, extra: Record<string, string> = {}) {
    const started = Date.now();
    const r = spawnSync('bash', [TRACK], {
      input: JSON.stringify(PAYLOAD()),
      env: env({ NANOCLAW_DECISIONS: mode, ...extra }),
      encoding: 'utf-8',
    });
    const roundState = JSON.parse(fs.readFileSync(state, 'utf-8'));
    delete roundState.last_critique_at;
    fs.rmSync(state);
    return { stdout: r.stdout, roundState, ms: Date.now() - started };
  }
  async function until(check: () => boolean): Promise<void> {
    for (let i = 0; i < 100 && !check(); i++) await new Promise((r) => setTimeout(r, 100));
  }

  it('returns the same output and state with the flag off and on, before the model answers', async () => {
    const off = track('off');
    expect(bodies()).toEqual([]);
    const on = track('shadow', { FAKE_DELAY: '3' });

    expect(on.stdout).toBe(off.stdout);
    expect(on.roundState).toEqual(off.roundState);
    expect(on.ms).toBeLessThan(2500);
    await until(() => decisions().length > 0);
    expect(decisions()).toEqual([expect.objectContaining({ workflow: 'review-followup', current: 'addressed' })]);
  });
});
