---
name: khr-shadow
license: MIT
description: 'Host-side shadow comparison for the khr install: pair each request the source bot and our watch-only bot both handled, by (project, trigger note id), and compare the two results on substance, not wording: outcome, changed repositories and files, Vulkan identifiers and VUIDs touched, and test results. Clear cases are decided by a deterministic script; only undecided pairs go to a read-only Codex judgment. Writes a private local report; GitLab is read with GET only. An operator tool on the install host, never run by an agent.'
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
| `scripts/ourside.py` | Our side: the job directories (read with `O_NOFOLLOW`), our diff from the job's bundle, intake's own rejections |
| `scripts/diffnorm.py` | Diff parsing and the substance-only normalization |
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
  "thresholds": {"contentMatch": 0.9, "fileJaccardMismatchBelow": 0.5, "identifierJaccardMismatchBelow": 0.5},
  "judge": {"timeoutSeconds": 600, "maxAttempts": 2}
}
```

| Key | Meaning |
|---|---|
| `gitlabUrl`, `projects` | as for intake. Pairs outside `projects` are ignored |
| `sourceAccount` | the source bot's account. Only its notes count (by numeric id) |
| `sourceDeployment` | optional: only markers of this deployment id count |
| `jobsDir` | our agent group's jobs directory on the host (read only) |
| `repoCacheDir` | optional: the group's repository cache on the host (`/workspace/agent/khr-cache` in the container). Our diff needs it for the base commit. Without it, `result/<repo>.patch` is parsed instead |
| `intakeStateDir` | optional: intake's state directory. Its `rejected` and `superseded` requests become our side's outcome (read with `mode=ro`) |
| `stateDir` | this tool's state (mode 0700, files 0600) |
| `reportDir` | where `shadow-report.json` and `shadow-report.md` go (mode 0700, files 0600) |
| `discoverSince` | optional `YYYY-MM-DD`: also find threads from the source bot's own comment events (`/users/<id>/events`), so requests we never saw show up as `eric-only` |
| `maxRequests` | GitLab requests per run, default 300. The run stops collecting at the budget and goes on next time |
| `maxPagesPerList` | pages per list read, default 20 |
| `maxDiffBytes` | per side and repository, default 4 MiB; a larger diff is opaque |
| `proseExtensions` | files compared as words, default `[".adoc", ".txt", ".md"]` |
| `thresholds` | see "Match rules" |
| `judge` | `enabled` (default true), `command`, `timeoutSeconds` (600), `maxAttempts` (2), `maxPromptBytes` (200000) |

## Pairing

A pair is keyed by `(project_id, trigger note id)`.

- **Our side** is the job directory `p<project>-<i|m><iid>-n<note>` under `jobsDir`, whose `request.json` must name the same request. No `outcome.json` yet: pending. With `intakeStateDir`, a request intake rejected or superseded is final on our side without a job.
- **The source bot's side** is its notes on the thread (`…/notes`, GET) whose marker `<!-- khrbot:{kind}:{source_key} -->` ends in the note id. Both key forms count: `{dep}:p{pid}:issue-note:{note}` and `{dep}:p{pid}:merge-request-discussion-note:{mr_iid}:{discussion}:{note}`. Issue-description triggers are ignored, as intake ignores them. The latest `complete`, `failed` or `rejected` reply by note id wins; with only `ack` or `partial`, the side is pending.
- For a `complete` reply, its Draft MR links give the changed repositories. Their diffs are read only when our side changed files too. Each MR's change is read from its diff versions: up to the newest version at or before the reply; from that version's base for a `created` MR, or from the newest version before the trigger (the `ack`) for an `updated` one. So a later follow-up push is not counted. Without versions, the whole MR diff is used (`…/diffs`, or `…/changes` on an older GitLab).
- **Our diff** is `git diff <base> <head>` in a fresh temporary bare repository: the job's bundle (copied through an `O_NOFOLLOW` descriptor) is unbundled into it, with the repository cache as an object alternate. Nothing is fetched and the cache is not written. Diff runs with `--no-ext-diff --no-textconv --no-renames`, no attributes, no hooks.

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

A final pair is not read from GitLab again, and the judge is not asked again, while its inputs stay the same. Our side is re-read locally on every run; if it changes, the pair is compared again.

## Match rules

Substance, not wording. Each changed file is reduced to its **net change**:

- **Prose files** (`proseExtensions`): the removed and added lines are joined and split on whitespace. Words that only moved between lines cancel out, so whitespace and re-wrapping of asciidoc prose are ignored.
- **Other files**: lines with all whitespace removed. A whitespace-only change cancels out.
- The net change is `added − removed` and `removed − added` as multisets. A file whose net change is empty does not count as changed. Commit messages are never compared.
- **Identifiers** are read from the net change: `vk…`, `Vk…`, `VK_…`, `PFN_vk…` and `VUID-…`.

Then, in order:

1. **Outcome** (`changed`, `no-change`, `failed`, `rejected`, `superseded`). Equal and not `changed`: `match`. `changed` against anything else, or `rejected`/`superseded` against anything else: `mismatch`. `no-change` against `failed`: undecided.
2. **Repos**: the changed projects (by project path) must be equal, else `mismatch`.
3. **Files**: Jaccard overlap below `fileJaccardMismatchBelow` (0.5): `mismatch`.
4. **Identifiers**: Jaccard overlap below `identifierJaccardMismatchBelow` (0.5): `mismatch`. Neither side touching one counts as equal.
5. **Tests**, by category (`fail` if any failed, else `pass` if any passed, else `infra`, else `none`): `pass` against `fail` is a `mismatch`. Other differences are reported only.
6. **Match** needs equal files, equal identifiers, no binary or too-large file, both diffs available, and content similarity at least `contentMatch` (0.9). Similarity is the multiset overlap of the net changes, sum(min) / sum(max).
7. Anything else is undecided. When a diff is unavailable on either side, no mismatch is decided on files, identifiers or content.

Word order inside a file is not compared; the similarity threshold and the judge cover that.

## The judge

Only undecided pairs go to the judge. It is a subprocess; the default command is

```
codex exec -s read-only --skip-git-repo-check --output-schema {schema} -o {out} -
```

`{schema}`, `{out}` and `{prompt}` are files in a fresh private temporary directory, which is also the working directory. The prompt (both normalized diffs, both outcomes and test categories, both replies, marked as untrusted data) is fed on **stdin from a file**, so stdin is never left open: a bare `codex exec` hangs on "Reading additional input from stdin". stdout and stderr are discarded. It runs with the install's codex and nothing more: a read-only sandbox, no write access, its own process group, killed at `timeoutSeconds`.

The answer must be strict JSON: exactly `verdict` (`same`, `different` or `unsure`) and `reasons` (1 to 10 strings). A non-zero exit, a timeout, no output, invalid JSON or extra keys is a judge failure, and the pair stays `undecided`. The judge never guesses for us.

## State and the report

State is `<stateDir>/shadow.sqlite3`, through the standard library, with `journal_mode=DELETE` and `synchronous=FULL`. `collect`, `compare` and `run` take an exclusive `flock` on `<stateDir>/shadow.lock`; `report` and `status` read with `mode=ro`. The process runs with umask 077.

The report is `shadow-report.json` (schema `khr-shadow-report/1`) and `shadow-report.md`, written atomically with mode 0600. It holds no timestamps, so the same state gives the same bytes. Per pair it has the status, who decided it, the reasons, every dimension, and a per-file `+added −removed` summary of each side. It does not copy note bodies. State and report hold confidential content: keep both outside the checkout.

## Tests

```bash
cd container/skills/khr-shadow && python3 -m unittest discover -s tests -p 'test_*.py'
```

They build invented repositories with local git, use an invented fake GitLab and a fake judge (`tests/fixtures/fake_judge.py`), and never call a model or the network.
