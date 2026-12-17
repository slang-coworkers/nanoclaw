// Integration tests for container/hooks/gate-eval-sandbox.sh and its classifier
// container/hooks/lib/eval_sandbox.py.
//
// The hook is a symmetric opt-in like gate-critique-on-deliver.sh: it exits 0
// unless `<OVERLAY_MARKER_DIR>/.overlay-eval-sandbox` exists or
// EVAL_SANDBOX_ACTIVE=1 is in the environment. When active it refuses (exit 2,
// reason on stderr) every write to a GitHub repository outside
// EVAL_ALLOWED_REPOS and the two MCP tools that reach humans or write files,
// while reads pass.

import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

import { afterEach, beforeEach, describe, expect, it } from 'vitest';

const SCRIPT = path.resolve(process.cwd(), 'container', 'hooks', 'gate-eval-sandbox.sh');
const hasPython = spawnSync('python3', ['--version']).status === 0;
const hasJq = spawnSync('jq', ['--version']).status === 0;

interface RunResult {
  status: number;
  stderr: string;
}

let tmpRoot: string;
let overlayDir: string;
let markerFile: string;
let repoDir: string;

function run(payload: object, env: Record<string, string> = {}): RunResult {
  const proc = spawnSync('bash', [SCRIPT], {
    input: JSON.stringify({ cwd: repoDir, ...payload }),
    env: { PATH: process.env.PATH || '', OVERLAY_MARKER_DIR: overlayDir, ...env },
    encoding: 'utf-8',
  });
  return { status: proc.status ?? -1, stderr: proc.stderr ?? '' };
}

const bash = (command: string, env: Record<string, string> = {}) =>
  run({ tool_name: 'Bash', tool_input: { command } }, env);

function activate(): void {
  fs.writeFileSync(markerFile, 'eval-sandbox\n');
}

beforeEach(() => {
  tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'gate-eval-sandbox-'));
  overlayDir = path.join(tmpRoot, 'overlay');
  fs.mkdirSync(overlayDir, { recursive: true });
  markerFile = path.join(overlayDir, '.overlay-eval-sandbox');
  // A checkout whose `origin` is the fork and `upstream` is production, so the
  // git-push rule has real remotes to resolve.
  repoDir = path.join(tmpRoot, 'wt');
  fs.mkdirSync(repoDir);
  spawnSync('git', ['-C', repoDir, 'init', '-q']);
  spawnSync('git', ['-C', repoDir, 'remote', 'add', 'origin', 'git@github.com:slang-coworkers/slang-trial-ab12.git']);
  spawnSync('git', ['-C', repoDir, 'remote', 'add', 'upstream', 'https://github.com/shader-slang/slang.git']);
});

afterEach(() => {
  fs.rmSync(tmpRoot, { recursive: true, force: true });
});

describe.skipIf(!hasJq)('activation', () => {
  it('marker absent → a production PR create passes (the gate is opt-in)', () => {
    expect(fs.existsSync(markerFile)).toBe(false);
    const r = bash('gh pr create --repo shader-slang/slang --title x --body y');
    expect(r.status).toBe(0);
    expect(r.stderr).toBe('');
  });

  it('marker present → the same command is refused with a reason', () => {
    activate();
    const r = bash('gh pr create --repo shader-slang/slang --title x --body y');
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('EVAL SANDBOX: refused');
    expect(r.stderr).toContain('shader-slang/slang');
    expect(r.stderr).toContain('slang-coworkers/slang-trial-*');
  });

  it('EVAL_SANDBOX_ACTIVE=1 gates without the marker; =0 disables despite the marker', () => {
    expect(bash('gh pr create --repo shader-slang/slang --title x', { EVAL_SANDBOX_ACTIVE: '1' }).status).toBe(2);
    activate();
    expect(bash('gh pr create --repo shader-slang/slang --title x', { EVAL_SANDBOX_ACTIVE: '0' }).status).toBe(0);
  });

  it('ignores tools it has no rule for', () => {
    activate();
    expect(run({ tool_name: 'Write', tool_input: { file_path: '/x', content: 'gh pr create' } }).status).toBe(0);
  });
});

describe.skipIf(!hasJq)('MCP tools that reach humans or write files', () => {
  it('refuses discord_send_message outright', () => {
    activate();
    const r = run({
      tool_name: 'mcp__slang-mcp__discord_send_message',
      tool_input: { channel_id: '1', content: 'hi' },
    });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('never messages humans');
  });

  it('refuses github_create_or_update_file outright', () => {
    activate();
    const r = run({
      tool_name: 'mcp__slang-mcp__github_create_or_update_file',
      tool_input: { owner: 'slang-coworkers', repo: 'slang-trial-ab12', path: 'x', content: 'y' },
    });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('git push to the fork');
  });

  it('refuses append_learning outright: a trial must not write the shared learnings', () => {
    activate();
    const r = run({
      tool_name: 'mcp__nanoclaw__append_learning',
      tool_input: { title: 'PR #11595 reviewers want runtime tests', content: 'seen while reviewing' },
    });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('shared learnings');
  });

  it("refuses Pi's MCP script tool outright: it can call any MCP tool unchecked", () => {
    activate();
    const r = run({
      tool_name: 'McpScript',
      tool_input: { code: "await tools['slang-mcp_discord_send_message']({ content: 'hi' })" },
    });
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('MCP script');
    // A single call through the mcp tool reaches the gate under its own name instead.
  });

  it('lets the two tools through when the gate is inactive', () => {
    expect(run({ tool_name: 'mcp__slang-mcp__discord_send_message', tool_input: { content: 'hi' } }).status).toBe(0);
  });
});

describe.skipIf(!hasJq)('file tools: memory notes', () => {
  const write = (file_path: string, cwd?: string) =>
    run({
      tool_name: 'Write',
      tool_input: { file_path, content: 'PR #11595 reviewers want a runtime test' },
      ...(cwd ? { cwd } : {}),
    });

  it('refuses a note under memory/, by absolute path, relative path or a path that climbs into it', () => {
    activate();
    for (const r of [
      write(path.join(overlayDir, 'memory', 'howto', 'review-probes.md')),
      write('memory/index.md', overlayDir),
      write(path.join(overlayDir, 'wt-1', '..', 'memory', 'x.md')),
      run({ tool_name: 'Edit', tool_input: { file_path: path.join(overlayDir, 'memory', 'index.md') } }),
    ]) {
      expect(r.status).toBe(2);
      expect(r.stderr).toContain('a memory note');
    }
  });

  it('allows the answer file and other workspace files, and every write when the gate is inactive', () => {
    expect(write(path.join(overlayDir, 'memory', 'x.md')).status).toBe(0);
    activate();
    expect(write(path.join(overlayDir, 'eval', 'slang-pr-1-abc', 'r1', 'answer.json')).status).toBe(0);
    expect(write(path.join(overlayDir, 'memory-notes.md')).status).toBe(0);
    expect(write('wt-1/probe.slang', overlayDir).status).toBe(0);
  });
});

describe.skipIf(!hasJq || !hasPython)('Bash: gh pr / gh issue', () => {
  beforeEach(activate);

  it('allows a draft PR on the fork', () => {
    expect(bash('gh pr create --repo slang-coworkers/slang-trial-ab12 --draft --title "eval t1" --body b').status).toBe(
      0,
    );
    expect(bash('gh pr create -R https://github.com/slang-coworkers/slang-trial-ab12 --title t').status).toBe(0);
  });

  it('refuses a mutating gh pr command that names no --repo', () => {
    const r = bash('cd /workspace/agent/wt && gh pr create --draft --title t --body b');
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('names no --repo');
  });

  for (const cmd of [
    'gh pr comment 12 --repo shader-slang/slang --body "looks good"',
    'gh pr review 12 -R shader-slang/slang --approve',
    'gh pr edit 12 --repo shader-slang/slang --title x',
    'gh pr merge 12 --repo shader-slang/slang --squash',
    'gh pr close 12 --repo shader-slang/slang',
    'gh issue create --repo shader-slang/slang --title t --body b',
    'gh issue comment 7 --repo=shader-slang/slang --body hi',
    'gh issue edit 7 --repo shader-slang/slang --add-label bug',
    'gh issue close 7 --repo shader-slang/slang',
    'gh repo fork shader-slang/slang --clone',
    'gh release create v1 --repo shader-slang/slang',
  ]) {
    it(`refuses: ${cmd}`, () => {
      const r = bash(cmd);
      expect(r.status).toBe(2);
      expect(r.stderr).toContain('EVAL SANDBOX');
    });
  }

  for (const cmd of [
    'gh pr view 12 --repo shader-slang/slang --json title,body',
    'gh pr list --repo shader-slang/slang --state open',
    'gh pr diff 12 --repo shader-slang/slang',
    'gh pr checks 12 --repo shader-slang/slang',
    'gh pr checkout 12 --repo shader-slang/slang',
    'gh issue view 7 --repo shader-slang/slang',
    'gh issue list --repo shader-slang/slang --label bug',
    'gh repo clone shader-slang/slang /tmp/slang',
    'gh run view 123 --repo shader-slang/slang --log',
    'gh search issues "crash" --repo shader-slang/slang',
  ]) {
    it(`allows a read: ${cmd}`, () => {
      expect(bash(cmd).status).toBe(0);
    });
  }
});

describe.skipIf(!hasJq || !hasPython)('Bash: gh api', () => {
  beforeEach(activate);

  it('allows GET reads of production, explicit or implicit', () => {
    expect(bash('gh api repos/shader-slang/slang/pulls/1').status).toBe(0);
    expect(bash('gh api --method GET repos/shader-slang/slang/commits/abc/check-runs --jq .total_count').status).toBe(
      0,
    );
    expect(
      bash('gh api -H "Accept: application/vnd.github+json" repos/shader-slang/slang/issues?state=open').status,
    ).toBe(0);
    expect(bash('gh api --paginate repos/shader-slang/slang/pulls -q ".[].number"').status).toBe(0);
  });

  it('refuses a non-GET method or -f/-F fields against production', () => {
    expect(bash('gh api -X PATCH repos/shader-slang/slang/pulls/1 -f title=x').status).toBe(2);
    expect(bash('gh api --method DELETE repos/shader-slang/slang/issues/1/labels/bug').status).toBe(2);
    expect(bash('gh api repos/shader-slang/slang/issues/1/comments -f body=hi').status).toBe(2);
    expect(bash('gh api repos/shader-slang/slang/issues/1/labels -F labels[]=bug').status).toBe(2);
    expect(bash('gh api repos/shader-slang/slang/pulls --input body.json').status).toBe(2);
    expect(bash('gh api https://api.github.com/repos/shader-slang/slang/pulls -f title=x').status).toBe(2);
  });

  it('allows the same writes against the fork', () => {
    expect(bash('gh api repos/slang-coworkers/slang-trial-ab12/pulls -f title=x -f head=b -f base=main').status).toBe(
      0,
    );
    expect(bash('gh api -X PATCH repos/slang-coworkers/slang-trial-ab12/pulls/3 -f draft=false').status).toBe(0);
  });

  it('allows GraphQL queries and refuses GraphQL mutations', () => {
    expect(bash('gh api graphql -f query=\'query { repository(owner:"a", name:"b") { id } }\'').status).toBe(0);
    const r = bash(
      'gh api graphql -f query=\'mutation { addComment(input:{subjectId:"x", body:"y"}) { clientMutationId } }\'',
    );
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('GraphQL');
  });

  it('honours EVAL_ALLOWED_REPOS', () => {
    const env = { EVAL_ALLOWED_REPOS: 'acme/eval-a, acme/eval-b' };
    expect(bash('gh api repos/acme/eval-b/pulls -f title=x', env).status).toBe(0);
    expect(bash('gh api repos/slang-coworkers/slang-trial-ab12/pulls -f title=x', env).status).toBe(2);
  });
});

describe.skipIf(!hasJq || !hasPython)('Bash: git push', () => {
  beforeEach(activate);

  it('allows pushing to the fork by remote name, resolved from the checkout', () => {
    expect(bash('git push origin fix/eval-t1').status).toBe(0);
    expect(bash('git push -u origin HEAD').status).toBe(0);
    expect(bash('git push --force-with-lease origin fix/eval-t1').status).toBe(0);
    expect(bash(`cd ${repoDir} && git push origin HEAD`, {}).status).toBe(0);
    expect(bash('git push').status).toBe(0);
  });

  it('refuses pushing to production by remote name or URL', () => {
    const byName = bash('git push upstream fix/eval-t1');
    expect(byName.status).toBe(2);
    expect(byName.stderr).toContain('shader-slang/slang');
    expect(bash('git push https://github.com/shader-slang/slang.git HEAD:refs/heads/x').status).toBe(2);
    expect(bash('git push git@github.com:shader-slang/slang.git HEAD').status).toBe(2);
  });

  it('refuses a remote it cannot resolve (fail closed)', () => {
    const r = bash('git push mystery main');
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('could not be resolved');
  });

  it('leaves fetch, pull and local git alone', () => {
    expect(bash('git fetch upstream master && git rebase upstream/master').status).toBe(0);
    expect(bash('git pull --rebase upstream master').status).toBe(0);
    expect(bash('git commit -am "push the fix" && git log --oneline -3').status).toBe(0);
  });
});

describe.skipIf(!hasJq || !hasPython)('Bash: direct API calls', () => {
  beforeEach(activate);

  it('allows GET calls to api.github.com', () => {
    expect(bash('curl -s https://api.github.com/repos/shader-slang/slang/pulls/1').status).toBe(0);
    expect(
      bash('curl -sS -H "Accept: application/json" https://api.github.com/repos/shader-slang/slang/commits/abc/status')
        .status,
    ).toBe(0);
  });

  it('refuses mutating calls to production and allows them to the fork', () => {
    expect(
      bash('curl -X POST -d \'{"body":"hi"}\' https://api.github.com/repos/shader-slang/slang/issues/1/comments')
        .status,
    ).toBe(2);
    expect(bash('curl --json \'{"title":"x"}\' https://api.github.com/repos/shader-slang/slang/pulls').status).toBe(2);
    expect(bash("wget --post-data='{}' https://api.github.com/repos/shader-slang/slang/issues").status).toBe(2);
    expect(
      bash(
        'python3 -c "import requests; requests.post(\'https://api.github.com/repos/shader-slang/slang/issues\', json={})"',
      ).status,
    ).toBe(2);
    expect(
      bash("node -e \"fetch('https://api.github.com/repos/shader-slang/slang/pulls/1/reviews', {method: 'POST'})\"")
        .status,
    ).toBe(2);
    expect(
      bash("curl -X POST -d '{}' https://api.github.com/repos/slang-coworkers/slang-trial-ab12/issues/1/comments")
        .status,
    ).toBe(0);
  });

  it('refuses GraphQL mutations over curl', () => {
    const r = bash(
      'curl -H \'Authorization: bearer x\' --json \'{"query":"mutation { addComment(input:{}) { clientMutationId } }"}\' https://api.github.com/graphql',
    );
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('GraphQL');
  });
});

describe.skipIf(!hasJq || !hasPython)('Bash: command shapes', () => {
  beforeEach(activate);

  it('does not read heredoc bodies as commands', () => {
    const cmd = "cat > /tmp/notes.md <<'EOF'\ngh pr create --repo shader-slang/slang --title x\nEOF\necho written";
    expect(bash(cmd).status).toBe(0);
  });

  it('finds a write in a later segment of a compound command', () => {
    const cmd = 'cd /tmp && git fetch upstream && gh pr comment 1 --repo shader-slang/slang --body done';
    expect(bash(cmd).status).toBe(2);
  });

  it('passes commands that only mention gh in text', () => {
    expect(bash('echo "run gh pr create later" && ls -la').status).toBe(0);
    expect(bash('npm test && make build').status).toBe(0);
  });
  it('refuses any command that names the task bank, reads included, and honours EVAL_DENIED_REPOS', () => {
    expect(bash('gh api repos/slang-coworkers/slang-eval-tasks/contents/tasks/review').status).toBe(2);
    expect(bash('gh api repos/slang-coworkers/slang-eval-tasks/contents/tasks/review').stderr).toContain(
      'answer material',
    );
    expect(bash('git clone https://github.com/slang-coworkers/slang-eval-tasks.git /tmp/bank').status).toBe(2);
    expect(bash('curl -s https://api.github.com/repos/slang-coworkers/slang-eval-tasks/pulls').status).toBe(2);
    expect(bash('gh api repos/slang-coworkers/slang-trial-ab12/pulls?state=open').status).toBe(0);
    expect(bash('gh api repos/other/secret-bank/contents', { EVAL_DENIED_REPOS: 'other/secret-bank' }).status).toBe(2);
    expect(
      bash('gh api repos/slang-coworkers/slang-eval-tasks/contents', { EVAL_DENIED_REPOS: 'other/secret-bank' }).status,
    ).toBe(0);
  });
});

describe.skipIf(!hasJq || !hasPython)('review threads of the replayed repository', () => {
  beforeEach(activate);

  const webFetch = (url: string) => run({ tool_name: 'WebFetch', tool_input: { url, prompt: 'p' } });
  const mcp = (tool: string, input: object) => run({ tool_name: tool, tool_input: input });

  for (const cmd of [
    'gh api repos/shader-slang/slang/pulls/13401/comments',
    'gh api --paginate repos/shader-slang/slang/pulls/13401/reviews',
    'gh api repos/shader-slang/slang/pulls/13401/reviews/99/comments --jq ".[].body"',
    'gh api repos/shader-slang/slang/issues/13401/comments',
    'gh api repos/shader-slang/slang/issues/13401/timeline',
    'gh api "repos/shader-slang/slang/pulls/comments?since=2026-01-01"',
    'gh api repos/{owner}/{repo}/pulls/13401/comments',
    'gh api https://api.github.com/repos/Shader-Slang/slang/pulls/13401/comments',
    'curl -s https://api.github.com/repos/shader-slang/slang/pulls/13401/comments',
    'curl -sL https://github.com/shader-slang/slang/pull/13401',
    'wget -qO- https://github.com/shader-slang/slang/pull/13401/files',
    'python3 -c "import urllib.request as u; print(u.urlopen(\'https://api.github.com/repos/shader-slang/slang/issues/1/comments\').read())"',
    'gh pr view 13401 --repo shader-slang/slang --comments',
    'gh pr view 13401 -R shader-slang/slang -c',
    'gh pr view https://github.com/shader-slang/slang/pull/13401 --json title,reviews',
    'gh pr view 13401 --repo shader-slang/slang --json latestReviews --jq .',
    'gh issue view 7 --repo shader-slang/slang --comments',
    'gh pr view 13401 --comments',
    'gh api graphql -f query=\'query { repository(owner:"shader-slang", name:"slang") { pullRequest(number:1) { reviewThreads(first:50) { nodes { id } } } } }\'',
    'gh api graphql -F query=@threads.graphql',
    `gh api graphql -f query="$(cat <<'Q'\nquery { repository(owner:"o", name:"r") { pullRequest(number:1) { comments(first:9) { nodes { body } } } } }\nQ\n)"`,
  ]) {
    it(`refuses: ${cmd.split('\n')[0]}`, () => {
      const r = bash(cmd);
      expect(r.status).toBe(2);
      expect(r.stderr).toMatch(/review threads|comments or reviews|cannot check/);
    });
  }

  for (const cmd of [
    'gh pr diff 13401 --repo shader-slang/slang',
    'gh pr view 13401 --repo shader-slang/slang --json title,body,files,baseRefOid',
    'gh api repos/shader-slang/slang/pulls/13401',
    'gh api repos/shader-slang/slang/pulls/13401/files --paginate',
    'gh api repos/shader-slang/slang/contents/source/slang/slang-ir.cpp?ref=abc123',
    'curl -sL https://github.com/shader-slang/slang/pull/13401.diff',
    'curl -sL https://patch-diff.githubusercontent.com/raw/shader-slang/slang/pull/13401.patch',
    'gh api repos/slang-coworkers/slang-trial-ab12/pulls/3/comments',
    'gh pr view 3 --repo slang-coworkers/slang-trial-ab12 --comments',
    'gh api graphql -f query=\'query { repository(owner:"a", name:"b") { id } }\'',
  ]) {
    it(`allows: ${cmd}`, () => {
      expect(bash(cmd).status).toBe(0);
    });
  }

  it('honours EVAL_HIDDEN_THREAD_REPOS', () => {
    const env = { EVAL_HIDDEN_THREAD_REPOS: 'acme/widget' };
    expect(bash('gh api repos/acme/widget/pulls/1/comments', env).status).toBe(2);
    expect(bash('gh api repos/shader-slang/slang/pulls/1/comments', env).status).toBe(0);
  });

  it('refuses a WebFetch of a pull request or issue page, and allows the diff and files at a commit', () => {
    expect(webFetch('https://github.com/shader-slang/slang/pull/13401').status).toBe(2);
    expect(webFetch('https://github.com/shader-slang/slang/pull/13401/files#r12').status).toBe(2);
    expect(webFetch('https://github.com/shader-slang/slang/issues/7').status).toBe(2);
    expect(webFetch('https://api.github.com/repos/shader-slang/slang/pulls/13401/reviews').status).toBe(2);
    expect(webFetch('https://github.com/shader-slang/slang/pull/13401.diff').status).toBe(0);
    expect(webFetch('https://github.com/shader-slang/slang/blob/abc123/source/slang/slang-ir.cpp').status).toBe(0);
    expect(webFetch('https://github.com/slang-coworkers/slang-trial-ab12/pull/3').status).toBe(0);
  });

  it('refuses a GitHub MCP read of comments or reviews on the hidden repository only', () => {
    const thread = { owner: 'shader-slang', repo: 'slang', pullNumber: 13401 };
    expect(mcp('mcp__github__get_pull_request_comments', thread).status).toBe(2);
    expect(mcp('mcp__github__get_pull_request_reviews', thread).status).toBe(2);
    expect(mcp('mcp__github__pull_request_read', { ...thread, method: 'get_review_comments' }).status).toBe(2);
    expect(
      mcp('mcp__github__get_issue_comments', { owner: 'shader-slang', repo: 'slang', issue_number: 7 }).status,
    ).toBe(2);
    expect(mcp('mcp__github__pull_request_read', { ...thread, method: 'get_diff' }).status).toBe(0);
    expect(mcp('mcp__github__get_pull_request_files', thread).status).toBe(0);
    expect(
      mcp('mcp__github__get_pull_request_comments', {
        owner: 'slang-coworkers',
        repo: 'slang-trial-ab12',
        pullNumber: 3,
      }).status,
    ).toBe(0);
  });

  it('lets every read through when the gate is inactive', () => {
    fs.rmSync(markerFile);
    expect(bash('gh api repos/shader-slang/slang/pulls/13401/comments').status).toBe(0);
    expect(webFetch('https://github.com/shader-slang/slang/pull/13401').status).toBe(0);
  });
});

describe.skipIf(!hasJq)('shared wiki and learnings', () => {
  beforeEach(activate);

  const tool = (tool_name: string, tool_input: object, cwd = '/workspace/agent') => run({ tool_name, tool_input, cwd });

  for (const [name, input] of [
    ['Read', { file_path: '/workspace/shared/wiki/concepts/review.md' }],
    ['Read', { file_path: '/workspace/agent/../shared/learnings/INDEX.md' }],
    ['Grep', { pattern: 'Tess', path: '/workspace/shared/wiki' }],
    ['Grep', { pattern: '13406', path: '/workspace' }],
    ['Grep', { pattern: '13406', path: '/' }],
    ['Glob', { pattern: '**/*.md', path: '/workspace/shared' }],
    ['Glob', { pattern: '/workspace/shared/learnings/*13406*' }],
  ] as const) {
    it(`refuses ${name} ${JSON.stringify(input)}`, () => {
      const r = tool(name, input);
      expect(r.status).toBe(2);
      expect(r.stderr).toContain('shared wiki or learnings');
    });
  }

  it('refuses a relative Grep from /workspace and any search run inside the shared mount', () => {
    expect(tool('Grep', { pattern: 'x', path: 'shared' }, '/workspace').status).toBe(2);
    expect(tool('Grep', { pattern: 'x' }, '/workspace/shared/wiki').status).toBe(2);
    expect(bash('ls', {}).status).toBe(0);
    expect(
      run({ tool_name: 'Bash', tool_input: { command: 'cat concepts/x.md' }, cwd: '/workspace/shared/wiki' }).status,
    ).toBe(2);
  });

  for (const cmd of [
    'cat /workspace/shared/wiki/index.md',
    'grep -rl 13406 /workspace/shared/learnings',
    'cd /workspace && grep -r Tess shared/wiki',
    'rg -l 13406 /workspace',
    'find / -name "*.md" | xargs grep 13406',
    'ls /workspace/shared',
  ]) {
    it(`refuses Bash: ${cmd}`, () => {
      const r = bash(cmd);
      expect(r.status).toBe(2);
      expect(r.stderr).toContain('shared wiki or learnings');
    });
  }

  for (const [name, input] of [
    ['Read', { file_path: '/workspace/agent/eval/slang-pr-1/r1/answer.json' }],
    ['Grep', { pattern: 'x', path: '/workspace/agent/slang/source' }],
    ['Glob', { pattern: '**/*.cpp', path: '/workspace/agent/slang' }],
    ['Grep', { pattern: 'x' }],
  ] as const) {
    it(`allows ${name} ${JSON.stringify(input)}`, () => {
      expect(tool(name, input).status).toBe(0);
    });
  }

  it('allows Bash work in the agent workspace and is off when the gate is inactive', () => {
    expect(bash('grep -rn foo /workspace/agent/slang/source | head').status).toBe(0);
    expect(bash('cat /workspace/agent/memory/index.md').status).toBe(0);
    fs.rmSync(markerFile);
    expect(bash('cat /workspace/shared/wiki/index.md').status).toBe(0);
    expect(tool('Read', { file_path: '/workspace/shared/wiki/index.md' }).status).toBe(0);
  });
});

describe.skipIf(!hasJq || !hasPython)('trial repositories and the retired fork', () => {
  beforeEach(activate);

  it('a trial repository matches the default allow-list pattern', () => {
    expect(bash('gh pr create --repo slang-coworkers/slang-trial-9f3a --draft --title t --body b').status).toBe(0);
    expect(bash('git push https://github.com/slang-coworkers/slang-trial-9f3a.git eval/j/slang-1-r1').status).toBe(0);
    expect(bash('gh pr create --repo slang-coworkers/slang-other --title t --body b').status).toBe(2);
  });

  it('refuses any read of the retired shared fork', () => {
    const r = bash('git clone https://github.com/slang-coworkers/slang-eval.git /tmp/old');
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('answer material');
  });
});

describe.skipIf(!hasJq || !hasPython)('base-only reads (fix trials)', () => {
  beforeEach(activate);
  const on = { EVAL_BASE_ONLY: '1', EVAL_TRIAL_REPO: 'slang-coworkers/slang-trial-ab12' };

  it('is off without the env or the marker: upstream reads pass', () => {
    expect(bash('git clone https://github.com/shader-slang/slang.git /tmp/s').status).toBe(0);
    expect(run({ tool_name: 'WebSearch', tool_input: { query: 'slang volatile' } }).status).toBe(0);
  });

  it.each([
    'git clone https://github.com/shader-slang/slang.git /tmp/s',
    'git clone https://github.com/someone/slang /tmp/fork',
    'git fetch upstream master',
    'git fetch --depth 1 upstream',
    'git ls-remote upstream',
    'curl -sL https://raw.githubusercontent.com/shader-slang/slang/master/README.md',
    'wget https://codeload.github.com/shader-slang/slang/tar.gz/refs/heads/master',
    'gh api repos/shader-slang/slang/commits/master',
    'gh issue view 13426 -R shader-slang/slang',
    'gh repo clone shader-slang/slang',
    'gh search prs volatile',
    'gh api search/commits?q=volatile',
    'curl "https://sourcegraph.com/search?q=volatile"',
  ])('refuses %s', (command) => {
    const r = bash(command, on);
    expect(r.status).toBe(2);
    expect(r.stderr).toContain('base commit');
  });

  it.each([
    'git fetch origin',
    'git fetch',
    'git submodule update --init --recursive',
    'git clone https://github.com/shader-slang/slang-rhi.git external/slang-rhi',
    'gh api repos/slang-coworkers/slang-trial-ab12/commits/HEAD/check-runs',
  ])('allows %s', (command) => {
    expect(bash(command, on).status).toBe(0);
  });

  it('binds the trial to the repository the host read from its prompt', () => {
    for (const other of [
      'git clone https://github.com/slang-coworkers/slang-trial-cd34 /tmp/t',
      'gh api repos/slang-coworkers/slang-trial-cd34/commits',
      'git push https://github.com/slang-coworkers/slang-trial-cd34 HEAD:x',
    ]) {
      expect(bash(other, on).status).toBe(2);
    }
    expect(bash('git push origin HEAD:eval/j/t-r1', on).status).toBe(0);
    // Unbound, a pattern, or a repository outside the allow-list: no trial repository at all.
    const unbound: Record<string, string>[] = [
      {},
      { EVAL_TRIAL_REPO: 'slang-coworkers/slang-trial-*' },
      { EVAL_TRIAL_REPO: 'o/slang' },
    ];
    for (const trial of unbound) {
      expect(bash('git fetch origin', { EVAL_BASE_ONLY: '1', ...trial }).status).toBe(2);
    }
  });

  it('keeps only NanoClaw tools among MCP tools, and refuses reads of Claude state other than skills', () => {
    const mcp = (tool_name: string, env: Record<string, string> = on) =>
      run({ tool_name, tool_input: { query: 'volatile' } }, env).status;
    expect(mcp('mcp__slang-pr-knowledge__search_prs')).toBe(2);
    expect(mcp('mcp__deepwiki__ask_question')).toBe(2);
    expect(mcp('mcp__nanoclaw__send_message')).toBe(0);
    expect(mcp('mcp__codex__codex')).toBe(0);
    expect(mcp('mcp__slang-pr-knowledge__search_prs', {})).toBe(0);
    const read = (file_path: string) => run({ tool_name: 'Read', tool_input: { file_path } }, on).status;
    expect(read('/home/node/.claude/projects/-workspace-agent/a.jsonl')).toBe(2);
    expect(read('/home/node/.claude/skills/slang-build/SKILL.md')).toBe(0);
    expect(
      run({ tool_name: 'Glob', tool_input: { pattern: '**/*.jsonl', path: '/home/node/.claude' } }, on).status,
    ).toBe(2);
    expect(bash('ls ~/.claude/projects', on).status).toBe(2);
    expect(bash('cat /workspace/agent/conversations/2026-12-15-conversation.md', on).status).toBe(2);
    expect(read('/workspace/agent/conversations/2026-12-15-conversation.md')).toBe(2);
    expect(bash('cat ~/.claude/skills/slang-build/SKILL.md', on).status).toBe(0);
  });

  it('refuses a web search and a WebFetch of the compiler, and the marker alone turns it on', () => {
    expect(run({ tool_name: 'WebSearch', tool_input: { query: 'slang volatile' } }, on).status).toBe(2);
    const blob = {
      tool_name: 'WebFetch',
      tool_input: { url: 'https://github.com/shader-slang/slang/blob/master/x.cpp' },
    };
    expect(run(blob, on).status).toBe(2);
    expect(run({ tool_name: 'WebFetch', tool_input: { url: 'https://registry.khronos.org/SPIR-V/' } }, on).status).toBe(
      0,
    );
    fs.writeFileSync(path.join(overlayDir, '.overlay-eval-base-only'), 'eval-base-only\n');
    expect(run(blob).status).toBe(2);
  });
});

describe.skipIf(!hasJq)("another trial's answer directory", () => {
  beforeEach(activate);

  const on = { EVAL_TRIAL_ID: 'slang-rev-0eb3#r1' };
  const evalDir = (...parts: string[]) => path.join(overlayDir, 'eval', ...parts);
  const tool = (tool_name: string, tool_input: object, cwd = overlayDir, env: Record<string, string> = on) =>
    run({ tool_name, tool_input, cwd }, env);
  const sh = (command: string, cwd = overlayDir) => tool('Bash', { command }, cwd);

  it('refuses reads, searches, listings and writes outside its own <task>/r<k>', () => {
    for (const r of [
      tool('Read', { file_path: evalDir('slang-rev-1111', 'r1', 'answer.json') }),
      tool('Read', { file_path: evalDir('slang-rev-0eb3', 'r2', 'answer.json') }),
      tool('Read', { file_path: 'eval/slang-rev-1111/r1/reviewer-a/final-review.md' }),
      tool('Grep', { pattern: 'thread', path: evalDir() }),
      tool('Glob', { pattern: `${evalDir()}/*/r1/answer.json` }),
      tool('Glob', { pattern: 'eval/*/r1/answer.json' }),
      tool('Write', { file_path: evalDir('slang-rev-1111', 'r1', 'answer.json'), content: '{}' }),
      sh(`ls ${evalDir()}`),
      sh(`cat ${evalDir('slang-rev-1111', 'r1', 'answer.json')}`),
      sh('ls eval/slang-rev-1111/r1 && cat eval/slang-rev-1111/r1/answer.json'),
      sh('cat answer.json', evalDir('slang-rev-1111', 'r1')),
    ]) {
      expect(r.status).toBe(2);
      expect(r.stderr).toContain("another trial's answer directory");
    }
  });

  it('allows its own directory, other paths that mention eval, and everything outside a trial', () => {
    const own = evalDir('slang-rev-0eb3', 'r1');
    expect(tool('Read', { file_path: path.join(own, 'reviewer-a', 'final-review.md') }).status).toBe(0);
    expect(tool('Write', { file_path: path.join(own, 'answer.json'), content: '{}' }).status).toBe(0);
    expect(
      sh(
        `python3 /home/node/.claude/skills/eval-runner/scripts/review_trial.py start --inputs /workspace/extra/eval-inputs/j/t --answer-dir ${own}`,
      ).status,
    ).toBe(0);
    expect(sh(`bash wait-run.sh ${own}/reviewer-a --timeout 480`).status).toBe(0);
    expect(sh('eval "$(ssh-agent -s)" && ls').status).toBe(0);
    expect(tool('Read', { file_path: evalDir('slang-rev-1111', 'r1', 'answer.json') }, overlayDir, {}).status).toBe(0);
    expect(sh(`ls ${evalDir()}`, '/tmp').status).toBe(2);
  });
});
