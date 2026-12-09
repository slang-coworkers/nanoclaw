---
name: khr-shadow
license: MIT
description: 'Host-side shadow comparison for the khr install: pair each request the source bot and our watch-only bot both handled, by (project, trigger note id), and compare the two results on substance, not wording: outcome, changed repositories and files, the ordered located edits, Vulkan identifiers and VUIDs touched, and test results. The deterministic script matches only proven-equivalent changes and decides clear mismatches; every other pair goes to a hardened, ephemeral, read-only Codex judgment. Writes a private local report; GitLab is read with GET only. An operator tool on the install host, never run by an agent.'
provides: []
---

# khr shadow comparison

**This is a host-side operator tool.** It runs on the install host, next to khr intake. It does not run inside an agent container, and no coworker type lists it.

During the shadow stage the source bot and our bot both handle the same GitLab requests. The source bot publishes; ours posts nothing, and its result is a local job directory (`outcome.json`, `result/<repo>.bundle`, `result/note.md`). This tool compares the two results per request and writes a report.

It writes nothing to GitLab or anywhere external. GitLab is read through khr-intake's `ReadOnlyGitLab` (`scripts/gitlab_read.py`, loaded by file path): GET to `/api/v4` on the one configured host, no redirects, no credential, a request budget. The tool holds no token: set `HTTPS_PROXY` and `SSL_CERT_FILE` to the install's credential gateway, as for intake. It uses the **`khr-intake` gateway identity**, with the same mode 0600 `EnvironmentFile` (proxy URL) as the intake service; that URL is never committed or logged. Every GitLab read it makes is a `GET` under `/api/v4` (notes, MRs, MR versions, `repository/compare`, the source account's events), which is all that identity allows (`khr-intake-allow` in `container/spines/khr/gateway-rules.md`). Our side is read from local repositories; git fetches nothing.

The tool uses **two gateway identities**, each with its own mode 0600 `EnvironmentFile` for the service:

| Identity | Variable | Reaches |
|---|---|---|
| `khr-intake` | `HTTPS_PROXY` (intake's proxy URL, the same file as the intake service) | GitLab, `GET /api/v4/*` only |
| `khr-shadow-judge` | `KHR_SHADOW_JUDGE_PROXY` (host mode), or the variable `judge.container.proxyEnv` names (container mode) | the inference host only (`khr-shadow-judge-inference`) |

**Two contexts, two ports.** A proxy URL is only right for the place it is used from:

- **From the host** (`HTTPS_PROXY` for intake and this tool, `KHR_SHADOW_JUDGE_PROXY` for a host-binary judge): the khr gateway's **host** port mapping, `127.0.0.1:<host port>`, where `<host port>` is what `docker port <khr gateway container> <proxy port>/tcp` prints. Never the in-container proxy port that the gateway's container config gives: another OneCLI gateway on the same host can own that port on the host, and a URL with it reaches the wrong gateway, which refuses the request (see khr-intake's SKILL.md).
- **From a container on the gateway's network** (the judge in container mode, `judge.container`): the gateway container's **in-network** address and its **container** proxy port, `<gateway container name or IP>:<proxy port>`. The host port is wrong here: `127.0.0.1` inside the judge container is the judge itself. Find the network and address with `docker inspect <khr gateway container>` (under `NetworkSettings.Networks`: the network name, the container's `IPAddress` and `Aliases`) or `docker network inspect <network>` (the `Containers` list), and the proxy port as the left-hand side of `docker port <khr gateway container>` (`<proxy port>/tcp -> 127.0.0.1:<host port>`). The name resolves only on a user-defined network, not on the default `bridge`.

Both forms carry the same identity's credential part of the URL; only the address and port differ. Check before you write any env file.

The judge's child gets its judge proxy URL (`KHR_SHADOW_JUDGE_PROXY`, or in container mode the `proxyEnv` variable) as its only proxy (`HTTPS_PROXY`, `HTTP_PROXY` and their lower-case forms), plus the CA variables. The inherited intake proxy, `ALL_PROXY` and `NO_PROXY` never reach it, and `judge.envPassthrough` cannot bring them back. Without it the judge does not run: undecided pairs stay `undecided`, not final, with the reason `judge-capabilities: KHR_SHADOW_JUDGE_PROXY is not set` (or `<proxyEnv> is not set`), and no attempt is spent. Both URLs are credentials: they are never committed, written into the config, or logged; the tool never prints either.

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

- `--refresh` discards cached reads and starts every thread and the discovery pass over. A refresh that runs out of `maxRequests` is remembered and resumes on the next `--refresh` run; a new refresh starts from page 1 only after the previous one completed.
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
  "judge": {"codex": "codex", "timeoutSeconds": 600, "maxAttempts": 2, "configOverrides": [], "envPassthrough": []}
}
```

| Key | Meaning |
|---|---|
| `gitlabUrl`, `projects` | as for intake. Pairs outside `projects` are ignored |
| `sourceAccount` | the source bot's account. Only its notes count (by numeric id) |
| `sourceDeployment` | optional: only markers of this deployment id count |
| `jobsDir` | our agent group's jobs directory on the host (read only). Its parent is the trusted anchor; `jobsDir` itself and everything under it are opened through directory descriptors with `O_NOFOLLOW`, so a symlink anywhere in a job is refused |
| `repoCacheDir` | optional: the group's repository cache on the host (`/workspace/agent/khr-cache` in the container). Our diff needs it for the base commit. Without it, `result/<repo>.patch` is parsed instead, as unverified evidence that never decides |
| `intakeStateDir` | optional: intake's state directory. Its `rejected` and `superseded` requests become our side's outcome (read with `mode=ro`) |
| `stateDir` | this tool's state (mode 0700, files 0600) |
| `reportDir` | where `shadow-report.json` and `shadow-report.md` go (mode 0700, files 0600) |
| `discoverSince` | optional `YYYY-MM-DD`: also find threads from the source bot's own comment events (`/users/<id>/events`), so requests we never saw show up as `eric-only` |
| `maxRequests` | GitLab requests per run, default 300. The run stops collecting at the budget and goes on next time |
| `maxPagesPerList` | pages per list read, default 20 |
| `maxDiffBytes` | per side and repository, default 4 MiB; a larger diff (git output or GitLab entries) makes the repository incomplete |
| `maxAlignTokens` | the most lines one hunk may have, default 5000; a larger hunk makes its file opaque (`too-large-to-align`). Reading a hunk is one linear pass, so this bounds memory and CPU per comparison |
| `maxBundleBytes` | the largest job bundle copied, default 1 GiB |
| `maxObjectBytes` | the largest object snapshot copied from the repository cache for one diff, default 4 GiB |
| `thresholds` | see "Match rules" |
| `judge` | `enabled` (default true); **exactly one of** `codex` (host mode: the codex binary, a name or a path; the command around it is fixed) and `container` (container mode, see "The judge"), else the judge does not run (`judge-capabilities: … set exactly one`, not final, no attempt spent); `timeoutSeconds` (600), `maxAttempts` (2), `maxPromptBytes` (200000), `configOverrides` (extra `key=value` passed as `-c`, e.g. the model), `envPassthrough` (extra environment variable names passed to the judge; never a proxy variable, and in container mode never one the container's environment fixes) |

## Pairing

A pair is keyed by `(project_id, trigger note id)`.

- **Our side** is the job directory `p<project>-<i|m><iid>-n<note>` under `jobsDir`, whose `request.json` must name the same request. No `outcome.json` yet: pending. With `intakeStateDir`, a request intake rejected or superseded is final on our side without a job.
- **The source bot's side** is its notes on the thread (`…/notes`, GET). A note counts only by the marker the daemon appends at its very end, `<!-- khrbot:{kind}:{source_key} -->`. Marker-like text earlier in a note (a model-written summary quoting another request's marker) is ignored and counted in the log. Both key forms count: `{dep}:p{pid}:issue-note:{note}` on an issue thread, and `{dep}:p{pid}:merge-request-discussion-note:{mr_iid}:{discussion}:{note}` on the MR thread with that iid. A marker whose trigger type or MR iid does not fit the thread is ignored. Issue-description triggers are ignored, as intake ignores them. The latest `complete`, `failed` or `rejected` reply wins; with only `ack` or `partial`, the side is pending.
- **Its artifacts.** The reply prose is untrusted: the daemon places model-written text (summary, assumptions, `Reported limitation:`, incidents, test details) around its own `Draft merge requests:` section. What is relied on: the trailing marker, the daemon's MR section, and then the MR itself from GitLab (author, topic branch, versions). The reply is read for `complete` *and* `failed` replies: the daemon can publish one MR and then fail. Any MR link other than `unchanged` makes the outcome `changed`. `no-change` needs the MR section exactly once, holding exactly the daemon's line `- None; Codex produced no committed repository changes.`, and no URL anywhere in the reply; an MR thread whose own MR is listed `unchanged` also counts. **Conflicting evidence makes the pair `undecided`** (reason "source reply is ambiguous"): a section header (`Draft merge requests:`, `Tests:`, `Publication failures:`) more than once, an unrecognized line in the MR section, MRs listed together with "None", an MR link on the instance outside the MR section, any MR link we cannot inspect (another host or scheme, a query, a malformed path, a URL that does not parse at all; the authority is compared in lower case without the default port, so `gitlabUrl` may carry `:443`), whatever the reply's kind (a failed reply included), a reply longer than 256 KiB (not parsed at all), a test result line outside the `Tests:` section, any line in the `Tests:` section (the reply's last, up to the trailing marker) that is not exactly one daemon test line ``- `command`: result[ — details]`` with a known result and a single reading (every "`: " that could end the command is tried, in one pass that stops at a second reading; every known result read counts) (a multi-line command or detail, which the daemon does not escape, is such a line), or a reply that claims no change without proving it. Every test result line anywhere in the reply counts, so a later section cannot turn a failure into a pass. The MR must be authored by the source account; a `created` MR's branch must be this request's topic branch (`codex/khrbot-…-<sha256(source_key)[:12]>`).
- **Its diff** is read only when our side changed files too, between verified historical endpoints from the MR's diff versions. The end is the newest version at or before the reply. The start is that version's base for a `created` MR, or the newest version before the trigger (the `ack`) for an `updated` one. The change is then read with `…/repository/compare?straight=true`, the diff between exactly those two commits (not from their merge base). No qualifying version, a `compare_timeout`, an unreadable or repeated entry, or more than `maxDiffBytes` leaves the repository **incomplete**. The current or cumulative MR diff is never used as a substitute.
- **Our diff** is `git diff <base> <head>` in a fresh temporary bare repository. Into it go a bounded snapshot of the cache's object files (packs and loose objects only, no config, hooks or alternates) and the job's bundle (copied through a descriptor, at most `maxBundleBytes`). Nothing is fetched and the cache is not written. Git runs with a minimal environment, no system or global config, no attributes, no hooks, `--no-ext-diff --no-textconv --no-renames`, a timeout and a file-size limit on its output (`maxDiffBytes`). Without a usable bundle, a single-commit `result/<repo>.patch` is parsed instead (as bytes, decoded strictly per file), but only as **unverified** evidence: nothing proves the patch holds every hunk of `base..head` (a cut between whole hunks leaves a well-formed, shorter diff), so the repository is incomplete (`unverified: fallback patch …`). Its files still go to the report and the judge, whose `same` on it is refused. Otherwise the repository is incomplete. A job read before that is now refused (unsafe file, over a limit), missing, or behind an unreadable `jobsDir` turns its stored side `invalid`: the pair is `undecided` (`our-side-invalid`, not final) until the job reads again. Two `outcome.json` entries for the same canonical project path, or the same local name, leave that repository incomplete, as two MRs for one repository do on the source bot's side.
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

A final verdict holds while both sides and the **comparison policy** stay the same. The policy digest covers the GitLab host, the source account and deployment, the thresholds, the judge's codex, overrides, attempts and prompt cap, the hash of **every** file in `scripts/` (the coordinator `shadow.py` included) and an explicit `POLICY_VERSION`. Any change re-compares every pair, and re-asks the judge where needed. Our side is re-read locally on every run.

## Match rules

A false match is the worst outcome, so the script matches only what it can prove equivalent. Each file is kept as its operation (`added`, `deleted`, `modified`), its hunks, and, when it cannot be compared as text, an **opaque** reason: binary, a mode change, a rename, an empty-file operation, a changed entry with an empty GitLab diff (`empty-diff`), undecodable bytes, a control character, too large, or unparsed. Opacity is never dropped. Diff text is split on LF only and decoded as strict UTF-8; a file with undecodable bytes, a control character other than tab (CR only as a CRLF line end), a C1 control, U+2028/2029, a BOM or U+FFFD is opaque. Every hunk must fit its header (exact old and new line counts, in order, no overlap, nothing trailing, and each new start equal to its old start plus the line-count change of every earlier hunk, so a dropped or shifted hunk is caught), else the repository is incomplete (ours) or the file opaque (`unparsed`, GitLab). Git's C-quoted paths (`"a/x\ty"`, octal escapes) are decoded in `diff --git`, `---` and `+++`; any file block that is not fully understood (unknown header line, unparsable path or hunk, a repeated path, text before the first block) makes the repository **incomplete**, never skipped. Each hunk becomes an ordered list of **located edits** in one linear pass: every run of removed and added lines between context lines is one edit `(old line, index, removed lines, added lines)`, with the lines common to both ends of the run trimmed off. There is no alignment search; two diffs that place the same change differently differ, and go to the judge.

- **Every file** (code, XML, AsciiDoc, Markdown, text) is compared as **exact lines**. Only a CR that is part of a real CRLF ending is equalized; whether a line ends with a newline is part of that line's token (`("L", text, terminated)`), never a token of its own that trimming could move, so adding or dropping the final newline is an edit, `a`+`b` and `b`+`a` after an unterminated last line differ, and a lone CR on a last line without newline is a real byte. Any other whitespace change is an edit.
- **Re-wrapped text is a difference.** Any file can be included into a source block (`include::` inside `[source]`), so re-wrapping can never be proven harmless from the file alone. A re-wrapped paragraph leaves the pair `undecided`, and the Codex judge decides whether it says the same.
- Order and location are kept: the same substitution in two different sentences, or reversed operands, are different edits. Commit messages are never compared.
- **Identifiers** (`vk…`, `Vk…`, `VK_…`, `PFN_vk…`, `VUID-…`) are read from the edited lines. One is *touched* when the file's edits change how often it occurs, so moving or re-wrapping text that names it touches nothing (and cannot make a re-wrap a `mismatch`).

Then, in order:

1. **Outcome** (`changed`, `no-change`, `failed`, `rejected`, `superseded`). Different outcomes are a `mismatch`, except `no-change` against `failed`, which is undecided. Equal outcomes without a change are a `match` unless the tests contradict (`pass` against `fail`: `mismatch`).
2. **Repos**: the changed projects must be equal, else `mismatch`.
3. **Files**: Jaccard overlap below `fileJaccardMismatchBelow` (0.5) is a `mismatch`. **Identifiers**: overlap below `identifierJaccardMismatchBelow` (0.5) is a `mismatch`. These two run only when no repository is incomplete; identifiers also need no opaque file.
4. **Tests**: `pass` against `fail` is a `mismatch`.
5. **Match** needs every repository complete, no opaque file, equal and known base commits, the same set of changed files, and per file the same operation and exactly the same located edits.
6. Anything else is **undecided** and goes to the judge. The similarity in the report (overlap of the edited tokens) is a hint for the reader and the judge, never a reason to match.

## The judge

Only undecided pairs go to the judge. It is a subprocess with no capabilities beyond answering. The command is fixed (`scripts/judge.py`, `codex_command`); only the binary is configured:

```
<codex> exec --ephemeral --ignore-user-config --ignore-rules --skip-git-repo-check -s read-only
  -c approval_policy="never" -c sandbox_mode="read-only" -c mcp_servers={} -c project_doc_max_bytes=0
  -c history.persistence="none" -c shell_environment_policy.inherit="none" -c web_search="disabled"
  -c log_dir="{logdir}" -c sqlite_home="{sqlitedir}" -c developer_instructions=<the judging rules>
  --disable <each of DISABLED_FEATURES>
  --output-schema {schema} -o {out} [-c <configOverrides>…] -
```

- **Capability gate, fail closed.** Before the first judgment of a run, the same codex with the same flags and an empty `CODEX_HOME` runs `features list` and `debug prompt-input` (stdin `/dev/null`, a timeout). Every feature must be off except the small `ALLOWED_ON` list (protocol and safety flags, stage-`removed` flags, and `unified_exec`, which codex-cli 0.170.0 keeps reporting on although disabled); the model-visible input must offer **no tool at all**; and it must carry the judging rules as a developer message. Otherwise no pair is judged: each stays `undecided` with the reason `judge-capabilities: …` (logged as `judge-gate`), no attempt is spent, and the next run checks again. `DISABLED_FEATURES` is every feature 0.170.0 turns on by default: shell, unified exec, `view_image`, `goals`, `sleep_tool`, apps, plugins, hooks, browser and computer use, multi-agent, and the rest. A codex upgrade that adds a feature or tool is refused until the list is updated.
- **Rules apart from data.** The judging rules are `developer_instructions` (a developer message). The evidence is the user message on stdin.
- **Nothing persists.** `{schema}`, `{out}`, `{logdir}` and `{sqlitedir}` are in a fresh private temporary directory. That directory is also `TMPDIR` and `CODEX_SQLITE_HOME`, and it is deleted afterwards. The working directory is an **empty** directory inside it. With `--ephemeral`, no session rollout is written.
- **Scrubbed environment.** Only `PATH`, `HOME`, `CODEX_HOME`, the CA variables, `LANG`/`LC_ALL` and `judge.envPassthrough` are passed, plus the judge's own proxy (`KHR_SHADOW_JUDGE_PROXY`, as `HTTPS_PROXY`/`HTTP_PROXY`). No inherited proxy variable is passed, and no proxy bypass.
- **Input as data.** The evidence comes on **stdin from a file**, so stdin is never left open; a bare `codex exec` hangs on "Reading additional input from stdin". The untrusted material (both outcomes, test categories, rendered diffs and replies, and the incomplete evidence) is one JSON document between `BEGIN-DATA-<nonce>` and `END-DATA-<nonce>`, with a random nonce per run.
- stdout and stderr are discarded. The judge gets its own process group and is killed at `timeoutSeconds`.

### Container mode

`judge.container` runs the same command and the same capability gate with the codex **inside the install's agent image** (it pins `@openai/codex` in `container/cli-tools.json`), so the host needs no `codex` binary:

```json
"judge": {"container": {"image": "<the install's agent image tag>", "network": "<the khr gateway's docker network>", "proxyEnv": "KHR_SHADOW_JUDGE_CONTAINER_PROXY", "caFile": "<host path of the khr gateway CA>"}, "configOverrides": ["model=\"<model>\""]}
```

All four keys are required. `network` is a docker network name (not `host` or `none`); `proxyEnv` is the **name** of the service variable holding the judge's in-network proxy URL (see "Two contexts, two ports"; not `HTTPS_PROXY` or another proxy variable, not `KHR_SHADOW_JUDGE_PROXY`); `caFile` is an absolute host path. Every gate probe and every judgment is one `docker run`:

```
docker run --rm [-i] --pull never --name khr-shadow-judge-<random> --read-only
  --tmpfs /judge:rw,nosuid,nodev,noexec,size=256m,mode=1777
  --mount type=bind,source=<caFile>,target=/etc/khr-shadow-judge/ca.pem,readonly
  --network <network> --cap-drop ALL --security-opt no-new-privileges
  --pids-limit 256 --memory 2g --memory-swap 2g
  --env-file <private file> --workdir / --entrypoint /bin/sh
  <image> -c <fixed wrapper> khr-shadow-judge codex exec … (the command above)
```

- **No other mount.** The CA file is the only host path in the container, read-only. Everything codex writes (`{schema}`, `{out}`, `{logdir}`, `{sqlitedir}`, `HOME`, `CODEX_HOME`, `TMPDIR`) is on the `/judge` tmpfs, gone with the container. The image is never pulled.
- **One network.** Only `<network>`, where the khr gateway is reachable.
- **Environment from a file, not argv.** The container's whole environment is a mode 0600 `--env-file` in the private temporary directory, deleted afterwards: the in-network proxy URL as `HTTPS_PROXY`/`HTTP_PROXY` and lower case, `SSL_CERT_FILE` and `CODEX_CA_CERTIFICATE` (the mounted CA), the tmpfs paths, and `judge.envPassthrough`. A value with a line break is refused. The docker CLI itself runs with only `PATH`, `HOME` and the `DOCKER_*` and `XDG_RUNTIME_DIR` variables: no proxy, no credential.
- **The wrapper** (`RUN_SCRIPT`) makes the tmpfs directories, writes the schema, runs codex with its stdout and stderr discarded, and prints the verdict file (at most 64 KiB + 1); the gate's wrapper (`PROBE_SCRIPT`) passes the probe's stdout. The evidence is the container's stdin (`-i`, from the data file); the probes get none.
- **Timeout.** At `timeoutSeconds` the container is killed by name (`docker kill`) and the CLI with it. Inside, a fixed first wrapper (`DEADLINE_SCRIPT`) holds an absolute deadline of start + `timeoutSeconds` and runs everything under `timeout -s KILL`, so a failed `docker kill` or a slow start cannot leave a judgment running past it.
- **Docker client config.** The CLI gets a private `DOCKER_CONFIG` holding only the operator's `currentContext` (and a link to its `contexts`; `DOCKER_CERT_PATH` defaults to the original directory, for TLS daemons), so `proxies` and registry credentials in `~/.docker/config.json` never reach the container or the run.
- The configured image **reference** is in the policy digest: changing it re-judges; rebuilding or retagging the same reference does not. Give each image version a distinct reference (an `@sha256:` digest or a unique tag).
- Missing `caFile` or an unset `proxyEnv` variable: no container starts, the pairs stay open (`judge-capabilities: …`).

The answer must be strict JSON: exactly `verdict` (`same`, `different` or `unsure`) and `reasons` (1 to 10 strings). A non-zero exit, a timeout, no output, invalid JSON or extra keys is a judge failure, and the pair stays `undecided`. A `same` is **refused** (the pair stays `undecided`, final, with the reason) when the judge's input was incomplete: a repository incomplete, an opaque file, or a diff or reply cut at `maxPromptBytes`. The judge never guesses for us.

## State and the report

State is `<stateDir>/shadow.sqlite3`, through the standard library, with `journal_mode=DELETE` and `synchronous=FULL`. **Every known thread is read in full on its turn** (bounded by `maxPagesPerList`), settled or not: a newest-id probe cannot see an edited or deleted reply, so an edited reply, or a new request on a settled thread, is always seen. A thread read in progress (the notes read with their author ids, every cached GET answer) is bound to a **collection identity**: the GitLab host, project, thread, source account, deployment, fetch limits and `POLICY_VERSION`. A different identity discards it, `--refresh` starts every thread over, and resumed notes are re-filtered by author. Every collected side also carries its identity (ours: `jobsDir`, `repoCacheDir`, `intakeStateDir`, our limits, `POLICY_VERSION`). Both identities, the sorted `projects` list and `maxAlignTokens` are in the policy digest; pairs outside `projects` are neither compared nor reported. The discovery cursor is bound to the source identity and the sorted project set, and restarts from page 1 when either changes. `--refresh` starts a refresh traversal from page 1 and marks it in the cursor; a budget-limited refresh resumes there on the next `--refresh` run, and only a completed one lets a new refresh restart. Both identities are in the policy digest, and `compare` refuses a pair with a side collected under another identity: it stays `undecided` (`identity-changed`, not final) until that side is collected again, even when recollection fails or only `compare` is run. A thread that cannot be read or parsed (a GitLab error, a reply that does not parse) **invalidates** every stored source side of that thread: its pairs become `undecided` (`source-side-invalid`, not final) until the thread is read again. A URL that does not even parse (`https://[broken/merge_requests/7`) is an MR link we cannot inspect, a conflict, never a thread error. A thread is collected in two phases. Phase A, once its notes are read: every request's replies are parsed and digested (kind, outcome, tests, conflicts, MR links and actions, reply ids and times, source key, a hash of the reply text), and every stored source side whose digest differs is marked `invalid` and saved, for all pairs of the thread, **before** any artifact is read. Phase B then fetches MR artifacts. A side carries its phase-A digest, so a verdict stays final only on current reply evidence, and a budget stop in phase B cannot leave a superseded or edited result standing. Fetched artifacts are kept aside under their evidence key, so an unchanged MR is not read again. Reply parsing is one linear pass over the reply, URL scanning included (each `://` is found directly, the scheme read back over at most 32 characters). Collection runs under the `maxRequests` budget, round robin over discovery and every known thread. Every GET answer of a thread read (notes pages, MR, versions, compare) is persisted in the thread's progress as it arrives, and discovery persists its next events page, so a run stopped at the budget resumes the interrupted item where it stopped, the next run starts with it, and the rotation then moves on: no item starves another. Fetched MR evidence is reused only under an **evidence key** covering the source instance (host, project, source account, deployment), the reply's source key, note ids and times, every parsed MR link with its action, the trigger and reply bounds, and the fetch limits; any change (an edited note linking another MR, say) refetches. `collect`, `compare` and `run` take an exclusive `flock` on `<stateDir>/shadow.lock`; `report` and `status` read with `mode=ro`. The process runs with umask 077.

The report is `shadow-report.json` (schema `khr-shadow-report/1`) and `shadow-report.md`, written atomically with mode 0600. It holds no timestamps, so the same state gives the same bytes. Per pair it has the status, who decided it, the reasons, every dimension, and a per-file `+added −removed` summary of each side. It does not copy note bodies. State and report hold confidential content: keep both outside the checkout.

## Known limitations

The safe default holds throughout: anything the script cannot prove equivalent is `undecided` and goes to the judge, never `match`. Residual contrived cases are accepted rather than hardened further:

- **Budget-timing races.** A reply edited or posted while a budget-limited run is mid-collection is seen on the next run. Until then the pair may show its previous verdict.
- **Hostile or huge inputs.** Replies, diffs and hunks are capped (256 KiB per reply, `maxDiffBytes`, `maxAlignTokens`, `maxPagesPerList`). Beyond a cap the evidence is a conflict, opaque or incomplete, so the pair is undecided. Pathological inputs below the caps may still be slow, but parsing is linear.
- **Odd diff shapes.** Two diffs of the same change that place hunks or change runs differently (other diff algorithms or context sizes, a fallback `.patch`) do not match automatically; the judge decides.
- **Queued MR follow-ups.** When an `updated` MR gets more than one push between a request's trigger and its reply (a follow-up acknowledged while an earlier job still ran), the request's own starting head is unknown: that repository is incomplete (`multiple-versions-during-request`) and the pair is undecided.
- **Judge.** Its verdict is a model judgment. A `same` on incomplete, truncated or unverified evidence is refused, but `different` and `unsure` stand as given.

## Tests

```bash
cd container/skills/khr-shadow && python3 -m unittest discover -s tests -p 'test_*.py'
```

They build invented repositories with local git, use an invented fake GitLab and a fake judge (`tests/fixtures/fake_judge.py`), and never call a model or the network.
