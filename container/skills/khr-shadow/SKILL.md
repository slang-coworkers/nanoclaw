---
name: khr-shadow
license: MIT
description: 'Host-side shadow comparison for the khr install: pair each request the source bot and our watch-only bot both handled, by (project, trigger note id), and compare the two results on substance, not wording: outcome, changed repositories and files, the ordered located edits, Vulkan identifiers and VUIDs touched, and test results. The deterministic script matches only proven-equivalent changes and decides clear mismatches; every other pair goes to a hardened, ephemeral, read-only Codex judgment. Writes a private local report; GitLab is read with GET only. An operator tool on the install host, never run by an agent.'
provides: []
---

# khr shadow comparison

**This is a host-side operator tool.** It runs on the install host, next to khr intake. It does not run inside an agent container, and no coworker type lists it.

During the shadow stage the source bot and our bot both handle the same GitLab requests. The source bot publishes; ours posts nothing, and its result is a local job directory (`outcome.json`, `result/<repo>.bundle`, `result/note.md`). This tool compares the two results per request and writes a report.

It writes nothing to GitLab or anywhere external. GitLab is read through khr-intake's `ReadOnlyGitLab` (`scripts/gitlab_read.py`, loaded by file path): GET to `/api/v4` on the one configured host, no redirects, no credential, a request budget. The tool holds no token: set `HTTPS_PROXY` and `SSL_CERT_FILE` to the install's credential gateway, as for intake.

| Script | Role |
|---|---|
| `scripts/shadow.py` | Config, the commands, collect, compare, report |
| `scripts/markers.py` | The source bot's reply markers, Draft MR links and `Tests:` lines |
| `scripts/ericside.py` | The source bot's side: its notes on a thread, its MRs' diffs (GET only) |
| `scripts/ourside.py` | Our side: the job directories (directory-descriptor traversal, no symlinks), our diff from the job's bundle, intake's own rejections |
| `scripts/diffnorm.py` | Diff parsing, file operations and modes, the located edits |
| `scripts/compare.py` | The deterministic rules |
| `scripts/judge.py` | The read-only Codex judgment for undecided pairs |
| `scripts/shadow_state.py` | SQLite state and the lock |
| `scripts/khrread.py` | Loads khr-intake's read-only client |

## Commands

```bash
S=container/skills/khr-shadow/scripts/shadow.py
python3 -I $S --config <config> collect [--refresh]   # read both sides
python3 -I $S --config <config> compare [--no-judge]  # rules, then the judge for undecided pairs
python3 -I $S --config <config> report                # write the report files
python3 -I $S --config <config> run [--refresh] [--no-judge]   # all three
python3 -I $S --config <config> status                # counts per status (JSON, read-only)
```

- `--refresh` re-reads pairs that are already final.
- `--no-judge` leaves undecided pairs open for a later run.
- Every event is one JSON line on stderr: ids, statuses, counts and reasons, never a note body, a diff or a token.
- Exit codes: 0 success; 1 a GitLab failure (the run still compares and reports what it has); 2 a refusal (config, state, lock).

## Config

One JSON file, install-local, **outside the repository checkout**. `stateDir` and `reportDir` must be outside it too. Unknown keys are refused. All values are examples.

```json
{
  "gitlabUrl": "https://gitlab.example.org",
  "projects": [101, 102],
  "sourceAccount": {"username": "source-bot", "userId": 900},
  "sourceDeployment": "dep1",
  "jobsDir": "/home/op/khr-install/groups/khrbotnv/jobs",
  "repoCacheDir": "/home/op/khr-install/groups/khrbotnv/khr-cache",
  "intakeStateDir": "/home/op/.local/state/khr-intake",
  "stateDir": "/home/op/.local/state/khr-shadow",
  "reportDir": "/home/op/khr-shadow-reports",
  "discoverSince": "2026-12-01",
  "thresholds": {"fileJaccardMismatchBelow": 0.5, "identifierJaccardMismatchBelow": 0.5},
  "judge": {"timeoutSeconds": 600, "maxAttempts": 2, "configOverrides": [], "envPassthrough": []}
}
```

| Key | Meaning |
|---|---|
| `gitlabUrl`, `projects` | as for intake. Pairs outside `projects` are ignored |
| `sourceAccount` | the source bot's account. Only its notes count (by numeric id) |
| `sourceDeployment` | optional: only markers of this deployment id count |
| `jobsDir` | our agent group's jobs directory on the host (read only). Its parent is the trusted anchor; `jobsDir` itself and everything under it are opened through directory descriptors with `O_NOFOLLOW`, so a symlink anywhere in a job is refused |
| `repoCacheDir` | optional: the group's repository cache on the host (`/workspace/agent/khr-cache` in the container). Our diff needs it for the base commit. Without it, `result/<repo>.patch` is parsed instead |
| `intakeStateDir` | optional: intake's state directory. Its `rejected` and `superseded` requests become our side's outcome (read with `mode=ro`) |
| `stateDir` | this tool's state (mode 0700, files 0600) |
| `reportDir` | where `shadow-report.json` and `shadow-report.md` go (mode 0700, files 0600) |
| `discoverSince` | optional `YYYY-MM-DD`: also find threads from the source bot's own comment events (`/users/<id>/events`), so requests we never saw show up as `eric-only` |
| `maxRequests` | GitLab requests per run, default 300. The run stops collecting at the budget and goes on next time |
| `maxPagesPerList` | pages per list read, default 20 |
| `maxDiffBytes` | per side and repository, default 4 MiB; a larger diff (git output or GitLab entries) makes the repository incomplete |
| `maxBundleBytes` | the largest job bundle copied, default 1 GiB |
| `maxObjectBytes` | the largest object snapshot copied from the repository cache for one diff, default 4 GiB |
| `proseExtensions` | files compared as words, default `[".adoc", ".txt", ".md"]` |
| `thresholds` | see "Match rules" |
| `judge` | `enabled` (default true), `command`, `timeoutSeconds` (600), `maxAttempts` (2), `maxPromptBytes` (200000), `configOverrides` (extra `key=value` passed as `-c`, e.g. the model), `envPassthrough` (extra environment variable names passed to the judge) |

## Pairing

A pair is keyed by `(project_id, trigger note id)`.

- **Our side** is the job directory `p<project>-<i|m><iid>-n<note>` under `jobsDir`, whose `request.json` must name the same request. No `outcome.json` yet: pending. With `intakeStateDir`, a request intake rejected or superseded is final on our side without a job.
- **The source bot's side** is its notes on the thread (`…/notes`, GET). A note counts only by the marker the daemon appends at its very end, `<!-- khrbot:{kind}:{source_key} -->`. Marker-like text earlier in a note (a model-written summary quoting another request's marker) is ignored and counted in the log. Both key forms count: `{dep}:p{pid}:issue-note:{note}` on an issue thread, and `{dep}:p{pid}:merge-request-discussion-note:{mr_iid}:{discussion}:{note}` on the MR thread with that iid. A marker whose trigger type or MR iid does not fit the thread is ignored. Issue-description triggers are ignored, as intake ignores them. The latest `complete`, `failed` or `rejected` reply wins; with only `ack` or `partial`, the side is pending.
- **Its artifacts.** The Draft MR links in the reply's last `Draft merge requests:` section are read for `complete` *and* `failed` replies: the daemon can publish one MR and then fail. Any link other than `unchanged` makes the outcome `changed`. The MR must be authored by the source account; a `created` MR's branch must be this request's topic branch (`codex/khrbot-…-<sha256(source_key)[:12]>`).
- **Its diff** is read only when our side changed files too, between verified historical endpoints from the MR's diff versions. The end is the newest version at or before the reply. The start is that version's base for a `created` MR, or the newest version before the trigger (the `ack`) for an `updated` one. The change is then read with `…/repository/compare`. No qualifying version, a `compare_timeout`, an unreadable or repeated entry, or more than `maxDiffBytes` leaves the repository **incomplete**. The current or cumulative MR diff is never used as a substitute.
- **Our diff** is `git diff <base> <head>` in a fresh temporary bare repository. Into it go a bounded snapshot of the cache's object files (packs and loose objects only, no config, hooks or alternates) and the job's bundle (copied through a descriptor, at most `maxBundleBytes`). Nothing is fetched and the cache is not written. Git runs with a minimal environment, no system or global config, no attributes, no hooks, `--no-ext-diff --no-textconv --no-renames`, a timeout and a file-size limit on its output (`maxDiffBytes`). Without a usable bundle, a single-commit `result/<repo>.patch` is parsed instead; otherwise the repository is incomplete.
- Files are opened non-blocking and type-checked with `fstat` before any read, so a FIFO or device is refused without blocking.

## Statuses

| Status | Meaning | Final |
|---|---|---|
| `match` | the script is sure both results are the same in substance | yes |
| `mismatch` | the script is sure they differ; `decidedBy` names the first differing dimension | yes |
| `codex-judged-same` / `codex-judged-different` | the judge decided an undecided pair; the report says "codex-judged" and gives its reasons, plus the script's reasons | yes |
| `undecided` | the script could not decide and the judge said `unsure`, failed, or was not run | after `unsure`, or `maxAttempts` failures |
| `eric-pending` / `ours-pending` | one side has not finished (ours is checked first) | no |
| `eric-only` / `ours-only` | only one side has the request, and it finished | no |
| `uncompared` | collected but not compared yet | no |

A final verdict holds while both sides and the **comparison policy** stay the same. The policy digest covers the GitLab host, the source account and deployment, the thresholds, `proseExtensions`, the judge command, overrides, attempts and prompt cap, and the code of the comparison scripts. Any change re-compares every pair, and re-asks the judge where needed. Our side is re-read locally on every run.

## Match rules

A false match is the worst outcome, so the script matches only what it can prove equivalent. Each file is kept as its operation (`added`, `deleted`, `modified`), its hunks, and, when it cannot be compared as text, an **opaque** reason: binary, a mode change, a rename, an empty-file operation, too large, or unparsed. Each hunk becomes an ordered list of **located edits**. Its old image (context and removed lines) and new image (context and added lines) are aligned, and every difference is an edit `(old line, index, removed tokens, added tokens)`:

- **Prose files** (`proseExtensions`) are compared as words. Re-wrapping and whitespace change no words, so they produce no edit.
- **Other files** are compared as lines with all whitespace removed.
- Word order and location are kept: the same substitution in two different sentences, or reversed operands, are different edits. Commit messages are never compared.
- **Identifiers** (`vk…`, `Vk…`, `VK_…`, `PFN_vk…`, `VUID-…`) are read from the edited tokens.

Then, in order:

1. **Outcome** (`changed`, `no-change`, `failed`, `rejected`, `superseded`). Different outcomes are a `mismatch`, except `no-change` against `failed`, which is undecided. Equal outcomes without a change are a `match` unless the tests contradict (`pass` against `fail`: `mismatch`).
2. **Repos**: the changed projects must be equal, else `mismatch`.
3. **Files**: Jaccard overlap below `fileJaccardMismatchBelow` (0.5) is a `mismatch`. **Identifiers**: overlap below `identifierJaccardMismatchBelow` (0.5) is a `mismatch`. These two run only when no repository is incomplete; identifiers also need no opaque file.
4. **Tests**: `pass` against `fail` is a `mismatch`.
5. **Match** needs every repository complete, no opaque file, equal and known base commits, the same set of changed files, and per file the same operation and exactly the same located edits.
6. Anything else is **undecided** and goes to the judge. The similarity in the report (overlap of the edited tokens) is a hint for the reader and the judge, never a reason to match.

## The judge

Only undecided pairs go to the judge. It is a subprocess with no capabilities beyond answering. The default command is

```
codex exec --ephemeral --ignore-user-config --ignore-rules --skip-git-repo-check -s read-only
  -c approval_policy="never" -c mcp_servers={} -c project_doc_max_bytes=0
  -c history.persistence="none" -c shell_environment_policy.inherit="none" -c web_search="disabled"
  -c log_dir="{logdir}" -c sqlite_home="{sqlitedir}"
  --disable apps --disable plugins --disable hooks --disable shell_tool --disable unified_exec
  --disable image_generation --disable memories --disable multi_agent --disable skill_search
  --disable tool_suggest
  --output-schema {schema} -o {out} [-c <configOverrides>…] -
```

- **Nothing persists.** `{schema}`, `{out}`, `{logdir}` and `{sqlitedir}` are in a fresh private temporary directory. That directory is also the working directory, `TMPDIR` and `CODEX_SQLITE_HOME`, and it is deleted afterwards. With `--ephemeral`, no session rollout is written.
- **Scrubbed environment.** Only `PATH`, `HOME`, `CODEX_HOME`, the proxy and CA variables, `LANG`/`LC_ALL` and `judge.envPassthrough` are passed.
- **Input as data.** The prompt comes on **stdin from a file**, so stdin is never left open; a bare `codex exec` hangs on "Reading additional input from stdin". The instructions come first and say that what follows is data. The untrusted material (both outcomes, test categories, rendered diffs and replies, and the incomplete evidence) is one JSON document between `BEGIN-DATA-<nonce>` and `END-DATA-<nonce>`, with a random nonce per run.
- stdout and stderr are discarded. The judge gets its own process group and is killed at `timeoutSeconds`.

The answer must be strict JSON: exactly `verdict` (`same`, `different` or `unsure`) and `reasons` (1 to 10 strings). A non-zero exit, a timeout, no output, invalid JSON or extra keys is a judge failure, and the pair stays `undecided`. A `same` is **refused** (the pair stays `undecided`, final, with the reason) when the judge's input was incomplete: a repository incomplete, an opaque file, or a diff or reply cut at `maxPromptBytes`. The judge never guesses for us.

## State and the report

State is `<stateDir>/shadow.sqlite3`, through the standard library, with `journal_mode=DELETE` and `synchronous=FULL`. Each known thread has a note cursor (the newest note id read). A thread whose pairs are all final costs one newest-first probe per run, and is read again when a newer note appears, so a new request on a settled thread still shows up as `eric-only`. Collection runs under the `maxRequests` budget. Page progress is committed after each page, and the next run resumes after the last thread served, so no thread starves. `collect`, `compare` and `run` take an exclusive `flock` on `<stateDir>/shadow.lock`; `report` and `status` read with `mode=ro`. The process runs with umask 077.

The report is `shadow-report.json` (schema `khr-shadow-report/1`) and `shadow-report.md`, written atomically with mode 0600. It holds no timestamps, so the same state gives the same bytes. Per pair it has the status, who decided it, the reasons, every dimension, and a per-file `+added −removed` summary of each side. It does not copy note bodies. State and report hold confidential content: keep both outside the checkout.

## Tests

```bash
cd container/skills/khr-shadow && python3 -m unittest discover -s tests -p 'test_*.py'
```

They build invented repositories with local git, use an invented fake GitLab and a fake judge (`tests/fixtures/fake_judge.py`), and never call a model or the network.
