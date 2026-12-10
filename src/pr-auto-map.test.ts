// Integration tests for container/hooks/pr-auto-map.sh.
//
// A push to a branch that backs a PR moves the PR's head, so the PR's
// explanation comment (the /explain-diff-html explanation) describes a stale head
// until it is rewritten. The hook reads repo, branch and new head from git's own push report
// and reminds the agent. It also keeps the receipts the refresh gates read
// (container/hooks/lib/explain-diff-owed.sh): PR created, branch pushed,
// explanation comment written by upsert_pr_body.py. For each created PR it starts
// lib/coderabbit-review.sh in the background, which requests one CodeRabbit review.

import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

const SCRIPT = path.resolve(process.cwd(), 'container', 'hooks', 'pr-auto-map.sh');
const CODERABBIT = path.resolve(process.cwd(), 'container', 'hooks', 'lib', 'coderabbit-review.sh');

// A fake `gh` first on PATH, for every test, so no test reaches GitHub. It logs each call to
// $FAKE_GH/log and serves one PR's comments from $FAKE_GH/comments.json: `--jq` filters them,
// `-f body=…` appends one. `.coderabbit.yaml` exists when $FAKE_GH/coderabbit does; every call
// fails when $FAKE_GH/fail exists, and each call first sleeps $FAKE_GH_DELAY seconds.
// `gh pr list` prints $FAKE_GH/prs.json, or no PRs.
const FAKE_GH = `#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_GH/log"
sleep "\${FAKE_GH_DELAY:-0}"
[ -f "$FAKE_GH/fail" ] && { echo 'HTTP 502: Bad Gateway' >&2; exit 1; }
case "$*" in *contents/.coderabbit.yaml*) [ -f "$FAKE_GH/coderabbit" ]; exit ;; esac
[ "$1 $2" = "pr list" ] && { cat "$FAKE_GH/prs.json" 2>/dev/null || echo '[]'; exit; }
comments="$FAKE_GH/comments.json" filter=. body=
[ -f "$comments" ] || echo '[]' > "$comments"
while [ $# -gt 0 ]; do
  case "$1" in --jq) filter="$2"; shift ;; -f) body="\${2#body=}"; shift ;; esac
  shift
done
if [ -n "$body" ]; then
  jq --arg b "$body" '. + [{id: (length + 1), body: $b}]' "$comments" > "$comments.tmp" && mv "$comments.tmp" "$comments"
else
  jq -r "$filter" "$comments"
fi
`;

let tmpRoot: string;
let receiptsFile: string;
let fakeGh: string;
let testPath: string;

beforeEach(() => {
  tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'pr-auto-map-test-'));
  receiptsFile = path.join(tmpRoot, 'claude', 'explain-diff-state.json');
  fakeGh = path.join(tmpRoot, 'fake-gh');
  fs.mkdirSync(path.join(fakeGh, 'bin'), { recursive: true });
  fs.writeFileSync(path.join(fakeGh, 'bin', 'gh'), FAKE_GH, { mode: 0o755 });
  testPath = `${path.join(fakeGh, 'bin')}${path.delimiter}${process.env.PATH || ''}`;
});

afterEach(() => {
  // A background review request may still be writing its gh log.
  fs.rmSync(tmpRoot, { recursive: true, force: true, maxRetries: 5 });
});

function runHook(command: string, stdout: string, stderr: string, env: Record<string, string> = {}) {
  const payload = {
    tool_name: 'Bash',
    tool_input: { command },
    tool_response: { stdout, stderr, interrupted: false },
  };
  return spawnSync('bash', [SCRIPT], {
    input: JSON.stringify(payload),
    env: {
      PATH: testPath,
      FAKE_GH: fakeGh,
      OVERLAY_MARKER_DIR: tmpRoot,
      EXPLAIN_DIFF_STATE_FILE: receiptsFile,
      ...env,
    },
    encoding: 'utf-8',
  });
}

function hook(command: string, stdout: string, stderr: string, env: Record<string, string> = {}): string {
  const proc = runHook(command, stdout, stderr, env);
  expect(proc.status).toBe(0);
  const out = (proc.stdout ?? '').trim();
  return out ? JSON.parse(out).hookSpecificOutput.additionalContext : '';
}

const run = (command: string, stderr: string): string => hook(command, '', stderr);

interface Receipts {
  seq: number;
  prs?: Record<string, Record<string, unknown>>;
  pushes?: Record<string, Record<string, unknown>>;
}
const receipts = (): Receipts => JSON.parse(fs.readFileSync(receiptsFile, 'utf-8')) as Receipts;

const UPSERT =
  'python3 /home/node/.claude/skills/explain-diff-html/scripts/upsert_pr_body.py --repo "$R" --pr "$N" --head "$(git -C "$WT" rev-parse HEAD)" --explanation /tmp/explain-body.md';
const upsertOut = (head: string) =>
  `EXPLAIN_DIFF_RECEIPT ${JSON.stringify({ updated: true, repo: 'shader-slang/slang', pr: 13213, chars: 9000, head })}\n`;

describe('pr-auto-map.sh — push reminds the agent to refresh the explanation comment', () => {
  it('fast-forward push from a worktree: repo, branch and new head come from the push report', () => {
    const ctx = run(
      'cd /workspace/agent/wt-slang-13073-pr2 && git push origin HEAD',
      'To https://github.com/shader-slang/slang.git\n   84be79e..555d69c  fix/issue-13073-this-mode -> fix/issue-13073-this-mode\n',
    );
    expect(ctx).toContain('Pushed 555d69c to shader-slang/slang:fix/issue-13073-this-mode');
    expect(ctx).toContain('/explain-diff-html');
  });

  it('forced update over ssh', () => {
    const ctx = run(
      'git push -f origin HEAD:fix/issue-9',
      'To github.com:slang-coworkers/slang.git\n + 1a2b3c4...9f8e7d6 HEAD -> fix/issue-9 (forced update)\n',
    );
    expect(ctx).toContain('Pushed 9f8e7d6 to slang-coworkers/slang:fix/issue-9');
  });

  it('new branch', () => {
    const ctx = run(
      'git push -u origin feat/x',
      'To https://github.com/o/r.git\n * [new branch]      feat/x -> feat/x\n',
    );
    expect(ctx).toContain('to o/r:feat/x');
  });

  it('--porcelain report (stdout): fast-forward, forced update and new branch', () => {
    const porcelain = (flag: string, to: string, summary: string) =>
      `To https://github.com/shader-slang/slang.git\n${flag}\tHEAD:${to}\t${summary}\nDone\n`;
    expect(
      hook(
        'git push --porcelain origin HEAD:fix/issue-1',
        porcelain(' ', 'refs/heads/fix/issue-1', '84be79e..555d69c'),
        '',
      ),
    ).toContain('Pushed 555d69c to shader-slang/slang:fix/issue-1');
    expect(receipts().pushes?.['shader-slang/slang:fix/issue-1']).toMatchObject({
      head: '555d69c',
      branch: 'fix/issue-1',
    });
    expect(
      hook(
        'git push --porcelain -f origin HEAD:fix/issue-1',
        porcelain('+', 'refs/heads/fix/issue-1', '4d0f21d...1902250 (forced update)'),
        '',
      ),
    ).toContain('Pushed 1902250 to shader-slang/slang:fix/issue-1');
    expect(
      hook('git push --porcelain -u origin feat/x', porcelain('*', 'refs/heads/feat/x', '[new branch]'), ''),
    ).toContain('Pushed the new head to shader-slang/slang:feat/x');
    // Up to date, rejected, and tag refs leave nothing.
    expect(
      hook(
        'git push --porcelain origin HEAD:fix/issue-1',
        porcelain('=', 'refs/heads/fix/issue-1', '[up to date]'),
        '',
      ),
    ).toBe('');
    expect(
      hook(
        'git push --porcelain origin HEAD:fix/issue-1',
        porcelain('!', 'refs/heads/fix/issue-1', '[rejected] (fetch first)'),
        '',
      ),
    ).toBe('');
    expect(hook('git push --porcelain origin v1.2.3', porcelain('*', 'refs/tags/v1.2.3', '[new tag]'), '')).toBe('');
  });

  it('stays silent when nothing moved, on dry runs, tags, and non-GitHub remotes', () => {
    expect(run('git push', 'Everything up-to-date\n')).toBe('');
    expect(run('git push --dry-run origin x', 'To https://github.com/o/r.git\n   1111111..2222222  x -> x\n')).toBe('');
    expect(
      run('git push origin v1.2.3', 'To https://github.com/o/r.git\n * [new tag]         v1.2.3 -> v1.2.3\n'),
    ).toBe('');
    expect(run('git push lab main', 'To https://gitlab.example.com/o/r.git\n   1111111..2222222  main -> main\n')).toBe(
      '',
    );
    // Nothing moved → nothing recorded.
    expect(fs.existsSync(receiptsFile)).toBe(false);
  });
});

describe('pr-auto-map.sh — receipts for the explanation comment refresh gates', () => {
  it('PR create: records the PR and its branch (owner: prefix dropped), keeps the reminder', () => {
    const ctx = hook(
      'gh pr create --repo shader-slang/slang --head slang-coworkers:fix/issue-13073 --title t --body-file /tmp/b.md',
      'https://github.com/shader-slang/slang/pull/13213\n',
      '',
    );
    expect(ctx).toContain('PR created: shader-slang/slang#13213');
    expect(ctx).toContain('report_pr_created(repo="shader-slang/slang", pr_number=13213)');
    const pr = receipts().prs?.['shader-slang/slang#13213'];
    expect(pr).toMatchObject({ repo: 'shader-slang/slang', number: 13213, branch: 'fix/issue-13073' });
    expect(String(pr?.created_at)).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
    expect(pr?.explained_seq).toBeUndefined();
  });

  it('PR create without --head records branch null; a variable --head is not guessed', () => {
    hook('gh pr create --fill', 'https://github.com/o/r/pull/7\n', '');
    hook('gh pr create -H "$BR" --fill', 'https://github.com/o/r/pull/8\n', '');
    expect(receipts().prs?.['o/r#7'].branch).toBeNull();
    expect(receipts().prs?.['o/r#8'].branch).toBeNull();
  });

  it('PR create piped through tail, its URL lost: the PR on its --head branch is recorded', () => {
    fs.writeFileSync(
      path.join(fakeGh, 'prs.json'),
      JSON.stringify([{ url: 'https://github.com/o/r/pull/12', headRepositoryOwner: { login: 'me' } }]),
    );
    const ctx = hook(
      'gh pr create -R o/r --head me:fix/y --fill 2>&1 | tail -2',
      '  - See `gh event listen --help` for other event types.\n  - Event subscriptions are in preview.\n',
      '',
    );
    expect(ctx).toContain('report_pr_created(repo="o/r", pr_number=12)');
    expect(receipts().prs?.['o/r#12']).toMatchObject({ repo: 'o/r', number: 12, branch: 'fix/y' });
  });

  it('push: records head and time for repo:branch', () => {
    run(
      'git push origin HEAD',
      'To https://github.com/slang-coworkers/slang.git\n   84be79e..555d69c  fix/issue-13073 -> fix/issue-13073\n',
    );
    expect(receipts().pushes?.['slang-coworkers/slang:fix/issue-13073']).toMatchObject({
      repo: 'slang-coworkers/slang',
      branch: 'fix/issue-13073',
      head: '555d69c',
      seq: 1,
    });
  });

  it('push and PR create in one command: both are recorded and both reminders survive', () => {
    const ctx = hook(
      'git push -u origin fix/x && gh pr create --fill',
      'https://github.com/o/r/pull/9\n',
      'To https://github.com/o/r.git\n * [new branch]      fix/x -> fix/x\n',
    );
    expect(ctx).toContain('PR created: o/r#9');
    expect(ctx).toContain('Pushed the new head to o/r:fix/x');
    expect(receipts().pushes?.['o/r:fix/x'].head).toBeNull();
    expect(receipts().prs?.['o/r#9']).toBeDefined();
  });

  it('upsert success: records explained_head/at for the PR, even when --repo/--pr are shell variables', () => {
    run(
      'git push',
      'To https://github.com/slang-coworkers/slang.git\n   84be79e..555d69c  fix/issue-13073 -> fix/issue-13073\n',
    );
    hook('gh pr create --fill', 'https://github.com/shader-slang/slang/pull/13213\n', '');
    expect(hook(UPSERT, upsertOut('555d69c0ffee'), '')).toBe('');
    const pr = receipts().prs?.['shader-slang/slang#13213'];
    expect(pr).toMatchObject({ explained_head: '555d69c0ffee', explained_seq: 3 });
    expect(String(pr?.explained_at)).toMatch(/Z$/);
    // The explained head is the fork branch's last push: the PR is bound to it.
    expect(pr?.branch).toBe('fix/issue-13073');
  });

  it('a receipt without repo/pr falls back to literal --repo/--pr flags', () => {
    hook(
      'python3 upsert_pr_body.py --repo o/r --pr 12 --head abc1234 --explanation /tmp/e.md',
      'EXPLAIN_DIFF_RECEIPT {"updated": true, "chars": 100, "head": "abc1234def00"}\n',
      '',
    );
    expect(receipts().prs?.['o/r#12']).toMatchObject({ explained_head: 'abc1234def00', created_at: null });
  });

  it('only a prefixed stdout receipt counts: bare JSON, stderr, and a dry-run trailer do not', () => {
    const bare = `${JSON.stringify({ updated: true, repo: 'shader-slang/slang', pr: 13213, head: '555d69c0ffee' })}\n`;
    hook(UPSERT, `## 📖 Explanation\n${bare}`, '');
    hook(UPSERT, '', upsertOut('555d69c0ffee'));
    hook(
      UPSERT,
      'EXPLAIN_DIFF_RECEIPT {"updated": false, "dry_run": true}\n',
      `## 📖 Explanation\n${upsertOut('555d69c0ffee')}`,
    );
    expect(fs.existsSync(receiptsFile)).toBe(false);
  });

  it('no receipt for --dry-run, --quiz-positions, or a failed / head-mismatch run', () => {
    hook(`${UPSERT} --dry-run`, `## 📖 Explanation\n${upsertOut('555d69c0ffee')}`, '[dry-run] 900 chars');
    hook('python3 upsert_pr_body.py --quiz-positions --head 555d69c', `C A D B C\n${upsertOut('555d69c0ffee')}`, '');
    hook(UPSERT, '', 'head mismatch: explanation written from 555d69c0ffee, PR head is 9f8e7d600000');
    hook(UPSERT, '{"updated": false}\n', '');
    expect(fs.existsSync(receiptsFile)).toBe(false);
  });

  it('a head-mismatch trailer records the live head as a push, so a silenced push still owes a refresh', () => {
    const mismatch = (head: string) =>
      `EXPLAIN_DIFF_RECEIPT ${JSON.stringify({ updated: false, head_mismatch: true, repo: 'shader-slang/slang', pr: 13213, head })}\n`;
    hook('gh pr create --head fix/issue-13073 --fill', 'https://github.com/shader-slang/slang/pull/13213\n', '');
    // The push itself went unseen (`git push -q`), then the upsert refused the stale head.
    expect(hook(UPSERT, mismatch('9f8e7d600000'), 'head mismatch on shader-slang/slang#13213: …')).toBe('');
    const r = receipts();
    expect(r.pushes?.['shader-slang/slang:fix/issue-13073']).toMatchObject({
      repo: 'shader-slang/slang',
      branch: 'fix/issue-13073',
      head: '9f8e7d600000',
      seq: 2,
      source: 'upsert head check',
    });
    expect(r.prs?.['shader-slang/slang#13213'].explained_seq).toBeUndefined();
    // A PR this session never recorded (opened earlier) gets an entry and a placeholder branch.
    hook(UPSERT.replace('"$N"', '77'), mismatch('abcdef012345').replace('13213', '77'), '');
    expect(receipts().pushes?.['shader-slang/slang:pr#77']).toMatchObject({ head: 'abcdef012345', branch: 'pr#77' });
    expect(receipts().prs?.['shader-slang/slang#77']).toMatchObject({ number: 77, branch: null });
    // A dry run's trailer and a stderr-only message never count.
    hook(`${UPSERT} --dry-run`, mismatch('1111111aaaaa'), '');
    hook(UPSERT, '', mismatch('2222222bbbbb'));
    expect(Object.keys(receipts().pushes ?? {})).toHaveLength(2);
  });

  it('a push in the same command as a successful upsert does not re-issue the push reminder', () => {
    const ctx = hook(
      `git push && ${UPSERT}`,
      upsertOut('9f8e7d6aaaaa'),
      'To https://github.com/o/slang.git\n   555d69c..9f8e7d6  fix/x -> fix/x\n',
    );
    expect(ctx).toBe('');
    const r = receipts();
    expect(r.pushes?.['o/slang:fix/x'].seq).toBe(1);
    expect(r.prs?.['shader-slang/slang#13213'].explained_seq).toBe(2);
  });

  it('a POST to an existing PR (comments/reviews) is not a PR creation', () => {
    const ctx = hook(
      'curl -X POST https://api.github.com/repos/o/r/pulls/5/comments -d @c.json',
      '{"html_url": "https://github.com/o/r/pull/5#discussion_r1"}',
      '',
    );
    expect(ctx).toBe('');
    expect(fs.existsSync(receiptsFile)).toBe(false);
  });

  it('EXPLAIN_DIFF_STATE_FILE picks the receipts path, creating its directory', () => {
    const custom = path.join(tmpRoot, 'nested', 'dir', 'receipts.json');
    const proc = spawnSync('bash', [SCRIPT], {
      input: JSON.stringify({
        tool_name: 'Bash',
        tool_input: { command: 'gh pr create --fill' },
        tool_response: { stdout: 'https://github.com/o/r/pull/1\n', stderr: '' },
      }),
      env: { PATH: testPath, FAKE_GH: fakeGh, EXPLAIN_DIFF_STATE_FILE: custom },
      encoding: 'utf-8',
    });
    expect(proc.status).toBe(0);
    expect(JSON.parse(fs.readFileSync(custom, 'utf-8')).prs['o/r#1']).toBeDefined();
  });

  it('an unwritable receipts path never breaks the reminder', () => {
    const ro = path.join(tmpRoot, 'ro');
    fs.mkdirSync(ro);
    fs.chmodSync(ro, 0o500);
    try {
      const proc = spawnSync('bash', [SCRIPT], {
        input: JSON.stringify({
          tool_name: 'Bash',
          tool_input: { command: 'gh pr create --fill' },
          tool_response: { stdout: 'https://github.com/o/r/pull/1\n', stderr: '' },
        }),
        env: { PATH: testPath, FAKE_GH: fakeGh, EXPLAIN_DIFF_STATE_FILE: path.join(ro, 'sub', 'r.json') },
        encoding: 'utf-8',
      });
      expect(proc.status).toBe(0);
      expect(proc.stdout).toContain('PR created: o/r#1');
    } finally {
      fs.chmodSync(ro, 0o700);
    }
  });
});

describe('pr-auto-map.sh — one CodeRabbit review request per created PR', () => {
  const CREATE = 'gh pr create --base main --title t --body-file /tmp/b.md';
  const URL = 'https://github.com/o/r/pull/7';
  const COMMAND = '@coderabbitai review';
  const ghCalls = (): string[] => {
    const log = path.join(fakeGh, 'log');
    return fs.existsSync(log) ? fs.readFileSync(log, 'utf-8').split('\n').filter(Boolean) : [];
  };
  const comments = (): string[] => {
    const file = path.join(fakeGh, 'comments.json');
    return fs.existsSync(file)
      ? (JSON.parse(fs.readFileSync(file, 'utf-8')) as { body: string }[]).map((c) => c.body)
      : [];
  };
  const until = async (done: () => boolean): Promise<void> => {
    for (const end = Date.now() + 10_000; !done(); await new Promise((r) => setTimeout(r, 50))) {
      if (Date.now() > end) throw new Error(`timed out; gh calls: ${JSON.stringify(ghCalls())}`);
    }
  };
  /** Run lib/coderabbit-review.sh for o/r#7 in the foreground, as the hook does in the background. */
  const review = (env: Record<string, string> = {}) =>
    spawnSync('bash', [CODERABBIT, 'o/r', '7'], {
      env: { PATH: testPath, FAKE_GH: fakeGh, OVERLAY_MARKER_DIR: tmpRoot, ...env },
      encoding: 'utf-8',
    });
  const CHECK_YAML = 'api repos/o/r/contents/.coderabbit.yaml --silent';
  const POST = `api repos/o/r/issues/7/comments -f body=${COMMAND} --silent`;

  beforeEach(() => fs.writeFileSync(path.join(fakeGh, 'coderabbit'), ''));

  it('a PR created on a repo with .coderabbit.yaml gets the comment, after the hook has returned', async () => {
    // Each gh call takes a second; the hook returns before the first one ends.
    expect(hook(CREATE, `${URL}\n`, '', { FAKE_GH_DELAY: '1' })).toContain('PR created: o/r#7');
    expect(comments()).toEqual([]);
    await until(() => comments().length > 0);
    expect(comments()).toEqual([COMMAND]);
    expect(ghCalls()).toEqual([
      CHECK_YAML,
      expect.stringMatching(/^api --paginate repos\/o\/r\/issues\/7\/comments --jq /),
      POST,
    ]);
  });

  it('a PR that already has the comment gets no second one', () => {
    expect(review().status).toBe(0);
    expect(review().status).toBe(0);
    expect(comments()).toEqual([COMMAND]);
    expect(ghCalls().filter((c) => c === POST)).toHaveLength(1);
  });

  it('a repo without .coderabbit.yaml gets no comment', () => {
    fs.rmSync(path.join(fakeGh, 'coderabbit'));
    expect(review().status).toBe(0);
    expect(ghCalls()).toEqual([CHECK_YAML]);
  });

  it('an evaluation group makes no GitHub call', () => {
    expect(review({ EVAL_SANDBOX_ACTIVE: '1' }).status).toBe(0);
    fs.writeFileSync(path.join(tmpRoot, '.overlay-eval-sandbox'), '');
    expect(review().status).toBe(0);
    expect(ghCalls()).toEqual([]);
  });

  it('a gh failure posts nothing and shows the model nothing', async () => {
    fs.writeFileSync(path.join(fakeGh, 'fail'), '');
    const proc = runHook(CREATE, `${URL}\n`, '');
    expect(proc.status).toBe(0);
    expect(proc.stderr).toBe('');
    expect(JSON.parse(proc.stdout).hookSpecificOutput.additionalContext).toContain('PR created: o/r#7');
    await until(() => ghCalls().length > 0);
    expect(review().status).toBe(0);
    expect(ghCalls()).toEqual([CHECK_YAML, CHECK_YAML]);
    expect(comments()).toEqual([]);
  });

  it('a command that creates no PR starts no request', async () => {
    hook('git status', 'On branch main\n', '');
    hook('curl -X POST https://api.github.com/repos/o/r/pulls/7/comments -d @c.json', `{"html_url": "${URL}"}`, '');
    await new Promise((r) => setTimeout(r, 500));
    expect(ghCalls()).toEqual([]);
  });
});
