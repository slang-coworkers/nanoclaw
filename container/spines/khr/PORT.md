# khr port log

Porting a mention-driven GitLab agent harness for Khronos spec and tooling work onto nanoclaw. This file holds only generic design. Install-specific values (projects, accounts, hosts, ports) live in the install's local configuration, never in this repo.

## Decisions

- **Isolation.** A separate nanoclaw install with its own credential gateway, approvers, transcripts, dashboard and data directory. It may share a machine with another install.
- **Provider.** Codex only, mapped 1:1 to the source harness's `codex exec`. The install's gateway holds no Anthropic secret.
- **Model endpoint.** The Codex default `inference-api.nvidia.com`.
- **Ingestion.** Shaped like the GitHub webhook path (write-ahead inbox, direct session delivery, tokenless host), not a channel adapter.
- **Credentials.** Only the gateway holds the GitLab token. The host holds none.
- **Writes.** Validation runs with zero writes to GitLab or anywhere else:
  - a read-only token (`read_api`, `read_repository`);
  - gateway block rules on write methods and `git-receive-pack`;
  - no publish path (results go to a local sink);
  - egress lockdown on its own network.
- **Internet.** None for agents; no DeepWiki or web tools. The host does the pinned dependency prefetch.
- **GPU.** CPU parity first, then an opt-in GPU validation profile.

## Bounded-context rules, kept exactly

| Rule | Value |
|---|---|
| Request | the text after the mention, plus the lines after it; text before the mention is context |
| Mention match | full account name, word boundary before it; followed by whitespace, `,`, `:` or end of line; ignored inside inline code, fenced code and `>` quotes |
| Accepted sources | issue notes and MR discussion notes only; never issue descriptions or system notes |
| Authorization | the re-fetched source note's numeric author id; never the to-do actor or a username; bots and the bot account itself are always rejected |
| Reference context cap | 20,000 characters |
| Labels | at most 50 |
| Inline MR note | file and line position plus one matching diff hunk of at most 4,000 characters |
| Discussion snapshot | all threads and notes with id ≤ the trigger note, full bodies, labelled untrusted, uncapped, in a file |
| Immutability | an edited or deleted command is superseded at execution time, never re-run; each new comment is a new job |
| History | no replay of notes before the activation boundary in live mode; replay mode instead runs only a selected window |
| Status line | at most 64 characters, updated at most once a minute |
| Model override | an optional leading `{model=…}` block from a fixed alias set; an invalid block rejects the job with a reply. **Live gap (deliberate):** intake also rejects every *valid* override, with the reply "model overrides are not supported yet; the job runs on the default model only when no override is given", until a per-job model exists (see "Live intake (watch-only)") |

## Ownership constraint

`src/**`, `container/agent-runner/**`, `scripts/**`, `.github/**` and `docs/**` belong to nv-main. So:

- **Dry phase: no nv-main change.** Requests are injected through an existing generic inbound route (the operator CLI socket) by throwaway replay tooling kept outside the repository. That tool applies the mention, authorization and bounded-context rules above before injecting. The agent fetches GitLab context through the gateway.
- **Live phase: host-side polling intake, no nv-main change.** `khr-intake` polls the bot account's to-do list and injects through the same CLI socket (see "Live intake (watch-only)"). GitLab webhook support in nv-main (secret check, `webhook_inbox` trust `gitlab`, note-event parsing, mention gate) is now an optional later event source, not the live path. It would still need a separate owner decision.
- A path-guard list for this branch (`.github/nv-path-guard/nv-khr.txt`) is also nv-main-owned. It owns `container/spines/khr/**`, `container/skills/khr-*/**`, `container/workflows/khr-*/**`, `coworkers/khrbotnv.yaml` and `coworkers/khr-publisher.yaml` (the last added on nv-main for go-live item 1).

## Parity checklist (dry run, zero writes)

- [ ] Intake:
  - [ ] mention mid-line and with `,`/`:` after it;
  - [ ] ignored in code, fences and quotes;
  - [ ] empty command rejected;
  - [ ] valid and invalid `{model=…}`;
  - [ ] issue description ignored;
  - [ ] system notes, bots and self ignored;
  - [ ] numeric-id authorization;
  - [ ] duplicate delivery queued once;
  - [ ] edited command superseded.
- [ ] Context:
  - [ ] 20k cap, 50 labels;
  - [ ] inline position + 4k hunk;
  - [ ] snapshot ≤ trigger note;
  - [ ] untrusted labelling.
- [ ] Coordination:
  - [ ] issue change set across repositories;
  - [ ] issue follow-up reuses it;
  - [ ] MR follow-up continues only a bot-owned MR, draft or ready, including MRs the source bot opened (handover `publications`);
  - [ ] a follow-up adds commits by a leased fast-forward of the MR's branch, and never changes draft state, title or description;
  - [ ] a request on a person's MR starts a new change set and a new Draft MR, and never pushes to the person's branch;
  - [ ] branch names (`codex/khrbot-<deployment>-<short id>-<digest>`), the MR title prefix (`Draft: khrbot: `) and the commit author match the source bot's;
  - [ ] closed, merged, forked, auto-merge, protected or moved MR fails explicitly;
  - [ ] FIFO per lane;
  - [ ] parallel lanes.
- [ ] Execution:
  - [ ] multi-repo worktrees;
  - [ ] trusted `AGENTS.md` from the base;
  - [ ] commit identity;
  - [ ] clean tree;
  - [ ] ancestry;
  - [ ] structured report;
  - [ ] timeout;
  - [ ] per-command model.
- [ ] Validation:
  - [ ] every repository baseline passes in the image;
  - [ ] evidence per check;
  - [ ] six-value result vocabulary;
  - [ ] build lease;
  - [ ] offline dependencies;
  - [ ] pinned-header workaround;
  - [ ] link check.
- [ ] Publication, simulated into the local sink:
  - [ ] topic-branch naming;
  - [ ] fast-forward only;
  - [ ] Draft title normalization;
  - [ ] partial success;
  - [ ] reply text (same facts; the wording is ASD-STE100, see Writing);
  - [ ] initial acknowledgement once per started request, before the job's own reply: the source bot's own status note (same text, short id and `khrbot:ack` marker, deployment id from config), edited in place as the job moves on (`queued`, `running`, then `complete`, `failed` or `rejected`); its open notes taken over at cutover, never a second one per request; optional "eyes" award (`ackStyle` `emoji` or `note+emoji`); never an answer;
  - [ ] status phases;
  - [ ] marker dedup.
- [ ] Operations:
  - [ ] restart mid-job;
  - [ ] retention;
  - [ ] cost cap;
  - [ ] **zero forwarded GitLab writes in the gateway audit; non-GET requests are limited to read-only `POST …/git-upload-pack` fetches**.
- [ ] Comparison with the source harness, per replayed job:
  - [ ] same repositories changed;
  - [ ] same test outcomes;
  - [ ] diff similarity;
  - [ ] reply substance, not wording (see Writing);
  - [ ] cost and time.

## Phases

- P0: scaffold (this commit) and the install plan.
- P1: intake for the dry run. Past requests are replayed through the operator CLI socket by throwaway tooling kept **outside the repository**. Live intake is the host-side `khr-intake` poller (see "Live intake (watch-only)").
- P2: spine and workflow detail, Codex settings.
- P3: job preparation and the results sink (`khr-job-prep`), the first check wrapper (`khr-validation/scripts/run_check.py`), and instructions ported to lego pieces (see the source map).
- P4: image and validation.
- P5: install and dry run.
- P6: go-live, as a separate decision.

## Source map: source harness → lego pieces

Behaviour follows the source harness's task-agent instructions (its job-root `AGENTS.md` and its prompt's required constraints). The rules are re-expressed, not copied; this table is the traceability check.

| Source harness instruction | khr piece |
|---|---|
| "Make a full, complete, clean change; respect scope; never substitute a proposal or partial work" | `identity/spec-engineer.md` |
| Confidentiality; never access, print or commit credentials | `invariants/confidentiality.md` |
| USER COMMAND is the authority; untrusted source, snapshots and topic-branch instructions; trusted-instructions snapshot | `invariants/untrusted-context.md` |
| Only the listed worktrees; no primary checkouts, other branches, reflogs, `--all` history or other jobs | `invariants/workspace-scope.md` |
| Preset identity, no amend/merge/rebase, commit everything, exact `repositories[]` | `invariants/commits.md` |
| No push, MR or comment; the controller publishes | `invariants/no-publish.md` |
| GitHub inaccessible, controller-only fetch, one deterministic install, `$…_DEPENDENCY_ROOT`, no sudo, `UPDATE_DEPS` off, declaration-changed | `invariants/offline.md` |
| CPU-only policy, VVL Test ICD allowed, CTS compile only, six-value result vocabulary | `invariants/cpu-only.md` |
| Final check, disclosure, when `blockedReason` applies | `invariants/completeness.md` |
| Issue change sets, Draft MR continuation, missing earlier work, advanced source tip | `context/continuation.md` |
| Bounded context and snapshots | `context/bounded-context.md` |
| Job files and tools | `context/layout.md` |
| Read CONTRIBUTING/BUILD/style first; comparable changes; VVL and CTS reading lists | skill `khr-repo-tools` |
| Vulkan spec and extension completeness, VU self-containment, temporary VUIDs, contact/author, contributor heuristic, SPIR-V and GLSL rules | skill `khr-spec-authoring` |
| run-check usage, stable names, checkId, discover-then-validate, build lease, long-running builds, prepared deps (Docs npm, VVL, CTS), profiles, pinned-header workaround, gtest/ctest and Test ICD rules | skill `khr-validation` |
| Progress helper (≤64 chars), structured result schema, controller validation (clean tree, ancestry, identity, evidence reconciliation) | skill `khr-job-prep` + `report.schema.json` |
| Job lifecycle (prepare → run → validate → publish/reply) | workflow `khr-implement` (publish replaced by the local results sink) |

Lego-specific:
- `context/install-scope.md` overrides the base context for this install: GitLab is the only forge, the resumable record is local, there is no coworker chain, and `/codex-critique` is an optional second opinion. The runner seeds the `codex` MCP child for every session, so nothing needs configuring.
- One deliberate addition to the source harness's rules: the Decision table row for API that the pinned headers do not define (draft companion changes in the header repositories, regenerated code, an integration profile, never a build switch in place of a feature). The source prompt has no such rule; on one replay the same model chose a default-off build option instead, which the shadow comparison ruled worse than the source bot's companion changes.
- `invariants/agent-messages.md` (in `khr-base`, so every khr type has it) is khr's form of base-common's "No echoes, no meta-acks" rule. When another agent's message starts a turn, the runner sends the plain text that ends the turn back to that agent. In stage B run 1 the publisher and the writer traded "no action taken" notes for 7 to 10 rounds after each `KHR_REPLIES` result line. The publisher now ends a `KHR_REPLIES` turn with the result line as its final text and sends it to no agent, and every khr agent ends a turn that needs no answer with only an `<internal>` note. An empty final text is not silence: the runner's silent-turn recovery asks the agent again, then sends a failure notice.
- `khr-base` supplies the nanoclaw basics, picked from `base-common`: the universal invariants, workspace, memory (OKF), recall, invocation and ncl notes. khr types do not extend `base-common`, so its GitHub Decision table, Report formats, chain reporting and delivery markers never reach a khr worker; `context/job-rules.md` is the only rule table.
- Install settings that the khr contract depends on (set once per install, on the host):
  - `ncl groups config update --id <khrbotnv group> --cross-session-context thread`: all khr jobs share one chat, and each job is its own thread. With the default (`conversation`), a new job is seeded with other jobs' messages and receives live copies of them.
  - `CODEX_TURN_TIMEOUT_MS=7200000` in the install's `.env`: one job runs as one Codex turn of up to 2 h, as the source harness's `codex exec` timeout. The default of 5 min ends long builds mid-turn.

P4.1 (toolchain): `khr-validation/apt-packages.txt` lists the per-group Debian baseline, installed as the group's derived image. `requirements-toolchain.txt` plus `setup_toolchain.py` add the hash-pinned overlay (clang-format 22.1.x, pyparsing 3.3.2, beautifulsoup4), installed offline from a host-prefetched wheel cache.

P4.2 (dependency cache):
- **khrbotnv** (`prepare_job.py`) reads dependency pins from each repository's declaration at its pinned base (`khr-deps/scripts/pins.py`: `known_good.json`, `DEPS` parsed as a syntax tree, `package-lock.json`, `.gitmodules`; nothing executed). It checks them against the reviewed allowlist (`khr-deps/allowlist.json`), re-verifies each one in `/workspace/shared/khr-deps`, and writes `dependency-inventory.json`. Missing pins go to the fetcher as `pin-request.json` (URL plus ref or hash only).
- **orchestrator** (`khr-fetcher` type, `khr-deps` skill, admin only for shared write, `ncl` disabled) runs `fetch_deps.py`. It re-validates the request, fetches by exact ref or hash with size and redirect limits, verifies, and writes atomically.
- **Gateway:** orchestrator has GET-only egress to the reviewed GitHub/npm hosts; khrbotnv has none.

P4.3 (VVL): `khr-validation/scripts/vvl_offline_deps.py` ports Eric's `vvl_offline_deps.py`. It still loads the repository's own `scripts/update_deps.py` and replaces only acquisition. The difference is where sources come from: Eric's controller prepared a working tree per dependency, while here `Checkout` snapshots each pin (depth 1, no hooks, file protocol only) from the orchestrator's bare mirror in the read-only shared cache. `DownloadAndExtractArtifact` copies a reviewed sha256 blob from the cache and checks every member, including symlink targets, before native extraction. `Clone`, `Fetch` and `urllib` raise. `known_good.json` `release` entries (slang) are now blob pins, formatted as native `ArtifactUrl` formats them on the linux x86_64 job host. Integration mode is `--provider NAME=PATH` on the adapter (a clean, committed job repository's `HEAD`) instead of a separate profile step. `khr-offline-deps.json` records what was used.

Security boundary (from the codex review of #2551): the adapter executes the job repository's own `update_deps.py` in-process, and the agent may edit that file. So the adapter cannot itself enforce "offline" or "writes only under `--dir`". Eric's runner has the same property: it runs native code as the job account. Offline and cache integrity come from outside it:
- khrbotnv's container sits on the internal-only egress network with deny-by-default OneCLI rules (GitLab reads and inference only);
- the shared cache is mounted read-only;
- only the orchestrator writes the cache, after re-validating every pin against the allowlist.

Nothing confines the native script's filesystem writes to `--dir`. It has the agent's full writable scope, including `/workspace/agent`, job repositories and reports. Only the adapter's own writes stay under `--dir`. Real confinement would need a separate sandbox with restricted writable mounts; until then, treat a VVL dependency run like any other agent action.

Within that boundary, the adapter rebuilds every snapshot fresh, disables git hooks and fsmonitor, does no fetch except local file transport, creates its own output files afresh, and rejects `..` in archive symlink targets. Its record is labelled `agent-reported`. If P6 needs authoritative provenance, it has to come from a trusted process that never imports job Python. Re-deriving pins from the base commit's declarations establishes what was declared, not which bytes were compiled; proving the latter needs the build itself in a trusted runner.

P4.3 (CTS): `pins.parse_cts` ports Eric's `requests_for_cts`. It reads `PACKAGES` from `external/fetch_sources.py` as a syntax tree and accepts literal constructors only, plus exactly two extras: libpng's `postExtract` and glslang's `removeTags`. VVL is skipped, and checksums must match the reviewed allowlist. Rejected URLs are never echoed. `khr-validation/scripts/cts_offline_deps.py` goes further than Eric's adapter, which `runpy`'d the native script: ours **never executes `fetch_sources.py`**. It reproduces the native layout itself from verified cache objects:
- fresh `src` snapshots, with local tags for tag pins;
- `packages/<file>` plus the `extracted` marker;
- tar/zip extraction limited to regular files, directories and in-tree links, with setuid bits and group/world write stripped;
- libpng's prebuilt config.

It reads the committed declaration, refuses to replace anything git tracks, and checks every pin before changing anything.

Both adapters now preflight every pin native would use and write `pin-request.json` (prepare's format) for the missing ones. That closes the loop when a job's own commit changes a declaration, which the base-commit inventory can't see. khr-implement step 5 hands the file to `khr-deps`, as in step 1. The shared git/file helpers live in `khr-validation/scripts/offline_git.py`.

P4.3 (profiles): `khr-validation/scripts/prepare_profile.py` ports Eric's `offline_profile.py` and `header_workaround.py` by meaning. It freezes the committed consumer into `$KHR_DEPENDENCY_ROOT/profiles/<id>/source`, reading the declaration from that `HEAD`. Each dependency gets one role:
- `pinned-baseline`: the cache;
- `integration`: a provider job repository's committed `HEAD`, per Eric's `INTEGRATION` map; CTS is pinned-only;
- `pinned-header-workaround`: the declared pin plus one reviewed patch commit, `include/`/`registry/` regular files only.

`DEPS`/`.gitmodules`/glslang commits-form pins are placed in-tree. For VVL, VUL and CTS the profile records the adapter command and passes integration and header-port repositories as `--provider`, so materialization stays in one place. Missing pins are written to `pinRequest`. A failed profile is removed.

Known limit (codex review of #2566): in-tree destinations are checked when they are placed (strictly inside `source/`, no symlinked component) but replaced by path, not through held directory descriptors. A concurrent process that swaps a parent for a symlink between that check and the write could redirect it. Only the job agent could run such a process, inside its own container, where it can already modify those repositories directly, so this gives it nothing new. Sparse checkouts are refused rather than evaluated; job repositories are never sparse.

P4.4 (GPU profile): a deliberate extension beyond khrbotnv, which forbids GPU use and enforces it (`NVIDIA_VISIBLE_DEVICES=void`, cgroup device denial). By owner decision (11-29), every KHR coworker keeps GPU passthrough (`ENABLE_GPU=1` is install-wide; core has no per-group switch). So the boundary is behavioural, not OS-enforced:
- CPU-only checks stay first and are the parity baseline;
- GPU work is allowed only through `khr-validation/scripts/gpu_profile.py` and `run_check.py --resource gpu`, which pin the NVIDIA ICD alone (the image also ships Mesa lavapipe, Intel and Radeon ICDs), disable implicit layers, strip display variables, use a pinned 1.4 loader, take a GPU lease, and record the device and driver with each result;
- `--test-framework deqp` treats deqp-vk's totals as authoritative. deqp-vk exits 0 even when cases fail, so failures, crashes and timeouts fail the check, and a run cut short before its totals is `failed`. An expected NotSupported case is `skipped`.
- After codex review of #2569:
  - the profile environment is an allowlist (every `VK_*`/`MESA_*`, `LD_PRELOAD`/`LD_AUDIT` and display variable stripped);
  - the loader is frozen by hash and re-verified before each check;
  - a failed probe invalidates the identity;
  - nested leased checks are refused (no build/GPU lease deadlock);
  - each command runs in its own process group, stopped before the lease is released;
  - the GPU lease is one shared file, `/workspace/shared/.khr-gpu.lock`, locked through a read-only descriptor so non-admin coworkers can use it. The orchestrator's `fetch_deps.py` creates it, as does `run_check` wherever `/workspace/shared` is writable. It is never replaced, and a check fails closed while it is missing. An operator can create it with `touch data/shared/.khr-gpu.lock`.
- Box integration (11-29) found two facts on the L40S host:
  - the toolkit-injected `nvidia_icd.json` points at `libGLX_nvidia.so.0`, which failed headless that day ("Could not get vkCreateInstance via vk_icdGetInstanceProcAddr ... Found no drivers"), leaving only `llvmpipe`. `libEGL_nvidia.so.0` works, so the profile writes and hash-checks its own headless manifest.
    Correction 12-04: the failure no longer reproduces. The stock manifest reaches the L40S under the profile's exact conditions (pinned 1.4.363 loader, `VK_DRIVER_FILES`, implicit layers off, clean env, `--network none`, read-only root, `cap-drop ALL`), with and without the graphics capability. The driver (595.91.07) is unchanged since the 11-16 boot, so the cause is unknown. Prod slang containers see the L40S first, then `llvmpipe`, so prod was never affected. The EGL manifest stays: it works either way and is pinned by hash;
  - VVL's dependency step doesn't build Vulkan-Loader, so the pinned loader is built explicitly (SKILL recipe).
  - deqp-vk built with `DEQP_TARGET=default` (khrbotnv's compile-only flags) gets CTS's generic platform with no Vulkan here ("FATAL ERROR: Vulkan is not supported"). Running it needs a `vulkan_headless` build (`DEQP_USE_HEADLESS`, the Linux platform without X11/Wayland).

  The prod slang coworkers share the same L40S (their test-servers held ~28 GB during the run). The KHR GPU lease serialises KHR checks only.
- Second codex pass on #2569:
  - SIGTERM/SIGHUP/Ctrl-C to the wrapper stop the command's group before the lease is released;
  - descendants are stopped after a normal exit only for GPU checks, so a setup or build command may leave a service running;
  - on Linux the group leader stays unreaped while the group is signalled (no PGID reuse), and members are tracked through `/proc`;
  - the frozen loader includes libraries it resolves from its own directory (`$ORIGIN`), all hash-verified;
  - deqp totals count only when complete (Passed, Failed and Not supported with one denominator);
  - a non-zero exit with zero tests is `failed`, not `not_run`.

Scope: VVL tests on the NVIDIA ICD (incl. GPU-AV), focused deqp-vk case lists, and repositories' own headless targets. If OS isolation is wanted later, it needs a per-agent-group GPU setting in core (a generic nv-main change).

Still to come: the full toolchain image.

## Live intake (watch-only)

`container/skills/khr-intake` is a host-side operator process, not an agent. It finds new requests and injects them through the operator CLI socket, as the replay tool did. It writes nothing to GitLab. It reaches GitLab through the khr gateway as its own gateway agent, `khr-intake`: the read-only key and `GET /api/v4/*` only, in every stage (`gateway-rules.md`). Its proxy URL carries that identity and lives in a mode 0600 `EnvironmentFile` for the service, never in the repository or the logs.

- **Built.**
  - A polling source behind a small `EventSource` interface: `poll(project_id, sink)`, where the sink is a durable discovery queue. The only source today reads the bot account's to-do list, every 15 s by default (the source bot's interval), with jitter.
  - It reads both `pending` and `done` to-dos, because the source bot may mark one done within seconds. The activation boundary bounds both: the to-do and the note must be at or after it.
  - Every candidate is re-read and passes the bounded-context rules above before staging. Authorization uses the re-read note's numeric author id.
  - State is SQLite, keyed by `(project_id, note_id)`, with the intent committed before injection. An interrupted injection becomes `needs-operator`, never a resend.
  - `import-handled` loads the source bot's `khr-handover/1` manifest. Handled requests are never injected; open ones are listed for the operator.
  - Discovery runs in sweeps over the four to-do lists, with the position saved per page. A queued request is released only after a complete sweep covers it, in note order per thread. Before a release, any earlier mention on the thread that the to-do lists missed (offset paging can skip one) is found in the discussion snapshot, queued and run first. The snapshot counts only when two complete reads in a row give the same discussion ids.
  - A request is `injected` only after its unique injection token is found in the right session's `inbound.db` (read-only), on a waking row from the CLI sender. The session and thread follow the router's own thread policy and session mode. A sent but unconfirmed line becomes `needs-operator`, never a resend.
  - Staging starts at the host-owned agent group folder and walks every component below it by directory descriptors with `O_NOFOLLOW`.
  - At execution time, the first step of `khr-implement` runs `khr-intake/scripts/verify_source.py`. It re-reads the note and stops the job when the note was edited, deleted or is no longer eligible. A replay job (`replay-dry-run`) skips this check.
  - A handover manifest older than the last accepted one for its deployment is refused.
- **To-dos.** Marking a to-do done is a GitLab write. The publisher does it, behind the go-live gate below, not intake: after a publish or a reply, `publish.py` marks the request's own to-do done (one to-do, by id; never "mark all").
- **Replies without a publish.** A job that ends `rejected`, `blocked`, `no-change` or `complete-with-incidents` sends a reply package; the publisher posts its note once. A rejection the author can fix is queued by intake (`replyGroupDir`) and posted by `reply.py rejections`. A job that stops without `finish_job.py` has no outcome. Intake's watchdog sends it up to `maxResumes` resume lines; if it still shows no progress, intake gives it up as stalled and queues reason `stalled`, and `reply.py rejections` posts the job's one failure reply with the source's terminal `failed` marker (khr-intake "Stalled jobs").
- **Acknowledgement.** The source bot answers each tag at once with a status note ("khrbot accepted this request as `<short id>`." and a `Job status:` line), and edits that note as the job moves on. Ours posts the same note, with the same marker, from the same queue: for each injected request intake queues an `accepted` request, and `reply.py rejections` posts it once in the publisher manifest's `ackStyle` (`note`, the default; an "eyes" award on the request's note, `emoji`; or both, `note+emoji`). Intake queues `running` when the worker prepares the job, and the final reply's state follows from `publish.py`; the publisher edits the note's status line for each (`status_note.py`). A note the source bot already posted for the request is adopted, never posted again; `reply.py owed` takes over the status notes with an undelivered edit. It is not a terminal answer. It is skipped when the request's final reply is already posted, so it never follows the answer. Its delay is the interval of the scheduled `KHR_REPLIES rejections` task (one minute) when the task's gate sends itself (`reply_gate.py --send`, for reply writes that need no approval). When the gate wakes the agent instead, a reply can also wait out the runner's 300 s hold of the previous turn, and an acknowledgement whose job finishes in that time is skipped (khr-publishing, "The scheduled reply task"). The final reply has the source's first line (``khrbot job `<short id>` completed.`` or ``… failed before completion:``) and trailing marker (`<!-- khrbot:<kind>:<source key> -->`, kind `complete`, `failed` or `rejected`), so each bot sees the other's answer as its own: a request has at most one terminal reply. Intake rejections still use the khr marker `<!-- khr-reply:rejected:p<project>:n<note> -->`.
- **Webhook.** The earlier plan for GitLab webhook support in nv-main is now an optional later source. It would plug in as a second `EventSource`, with no change to gating, staging, state or injection.
- **Known gap: model overrides.** A valid `{model=…}` block is rejected with a reply, because the job runs on the group's default model only. This is deliberate until a per-job model exists.
- **Known gap.** In shadow mode the source bot may delete a to-do soon after marking it done. A to-do deleted between two polls is missed. A webhook source would close that gap.

## Shadow stage: comparison

In the shadow stage the source bot and our watch-only bot handle the same requests. The source bot publishes; ours posts nothing, and its result stays a local job directory. `container/skills/khr-shadow` is a host-side operator tool that compares the two per request and writes a private local report. Like intake, it writes nothing to GitLab: it reads with GET only, through khr-intake's `ReadOnlyGitLab` and the gateway, and holds no token.

- **Pairing.** A pair is `(project, trigger note id)`. Our side is the job directory (or intake's own rejection). The source bot's side is its replies on the thread, counted only by the marker the daemon appends at the very end of a note. That marker's trigger type and MR iid must fit the thread. The latest terminal reply wins, and an `ack` alone is pending. A `complete` or `failed` reply's Draft MR links give its diff, read with `straight=true` between verified historical MR versions. The reply prose is untrusted: a repeated section, an MR link outside the daemon's MR section, a test result outside `Tests:`, an MR link we cannot inspect (any reply kind), or any line in `Tests:` that is not exactly one daemon test line (a multi-line command, say) makes the pair `undecided`, and no-change is never read from prose that carries a link. A URL that does not parse is such an uninspectable link. A thread that cannot be read or parsed invalidates its stored source sides (`undecided`, not final) instead of keeping an old verdict, and a budget-limited `--refresh` resumes on the next `--refresh` run. Each thread is collected in two phases: every request's reply evidence is parsed and digested, and every pair whose digest changed is invalidated, before any MR artifact is fetched; a verdict stays final only on its side's current digest. A fallback `.patch` (no repository cache) is unverified evidence and never decides. Reply parsing is linear, and a reply over 256 KiB is a conflict.
- **A false match is the worst outcome.** The script decides `match` only for proven-equivalent changes. Against the same base, every file must have the same operation and the same ordered, located edits. Every file compares as exact lines (split on LF only, decoded strictly), read in one linear pass per hunk. There is no reflow: any file can be included into a source block, so a re-wrapped paragraph is a difference that only the judge may call the same. An identifier counts as touched only when the edits change how often it occurs, so a re-wrap is never a scripted `mismatch`. Whether a line ends with a newline is part of that line's token, and only a real CRLF is equalized. Every hunk's new start must follow from its old start and the earlier hunks, so a dropped hunk makes the repository incomplete. Nothing may be binary, undecodable, too large to read (a per-hunk line bound), hold a control character, be an empty-diff entry, an unparsed file block or a hunk that does not fit its header, a duplicated repository, a mode change, too large, timed out or otherwise incomplete. The script also decides clear `mismatch`es: outcome, repositories, files, identifiers and tests. Similarity is only a hint for the judge.
- **Undecided pairs go to the judge.** It runs as a hardened, ephemeral read-only Codex judgment: every default-on feature disabled, the rules as developer instructions and the evidence as separate data, an empty working directory, a scrubbed environment, strict JSON and a timeout. A capability gate (`features list` and the model-visible tool list) must show no feature beyond a small allowlist and no tool at all, or nothing is judged. The report marks its verdicts "codex-judged", with reasons. Its `same` on incomplete or truncated input is refused. A failure leaves the pair `undecided`; the judge never guesses.
- **Statuses:** `match`, `mismatch` (with the dimension), `codex-judged-same`/`-different`, `undecided`, `eric-pending`, `ours-pending`, `eric-only`, `ours-only`. A verdict stays valid only for the same inputs and the same comparison policy (settings, every script and `POLICY_VERSION`). Every thread is re-read in full each run, so an edited reply is seen; a job now refused or missing invalidates its earlier result. Only pairs of the configured projects are compared and reported. Collection is resumable and fair under the request budget; saved progress and every collected side are bound to their collection identity (a side from another account, host, directory or limit leaves the pair `undecided` until recollected), and fetched evidence is reused only while its source identity and parsed artifacts are unchanged.

Details, thresholds and the config are in `khr-shadow/SKILL.md`.

Intake and these tools run in one container, `khr-ops` (`container/skills/khr-ops`), attached only to an internal network that the khr gateway is on, and it starts nothing unless every proxy points at that gateway. Every hour it runs `khr-supervise/scripts/nightly.py`: intake status, the shadow run, job outcomes and the stage A bars, as ids, counts and fixed reason codes only. After cutover its `production` mode runs only the production intake and a health report. The `orchestrator` (`khr-fetcher` type, skill `khr-supervise`) posts a summary each night from a scheduled task. See `khr-supervise/SKILL.md`.

## Writing (ASD-STE100)

This is a deliberate change from the source bot's reply style. Every text that khr posts to GitLab follows ASD-STE100, through the `khr-ste-writing` skill. Its checker is vendored verbatim from `shader-slang/slang-skills` (Apache-2.0), the same checker that the Slang coworkers use.

The source bot wrote free prose. khr writes short sentences with approved words. So the replies differ in wording, even for the same change.

Deterministic scripts enforce the rules, not a hook, because khr runs Codex only:

- `finish_job.py` checks each prose field of `report.json`: `summary`, each `assumptions` item, each `repositories[].summary` and `blockedReason`. A finding refuses the finish and names the field, the line, the rule and the fix. The agent rewrites the text and runs the finish again.
- `finish_job.py` also checks the full message of each new commit, the Draft MR title, and the rendered `reply.md` and `note.md`. The fixed template text passes the checker.
- `publish.py` checks the note as posted, the Draft MR title, and each commit message from the quarantined objects, before any write. A package with findings is refused, so nothing that is not STE is posted.
- `report_status.py` refuses a status line with findings.
- A missing checker fails all three scripts. They never skip the check.
- All three use one allowlist in `khrjob.py`, so the checked text is the displayed text. Report prose, commit messages, titles and status lines may hold only plain sentences, blank-line paragraph breaks, `- ` list items and inline code spans. Other markup is refused. Outside code spans and URLs, text may hold only letters, digits, spaces, plain punctuation and issue or MR references. Each other character is refused by name (see `/khr-ste-writing`).
- The publisher checks the note against the exact form of the finish template. The vendored checker stays verbatim.

The shadow comparison with the source harness must compare substance, not wording:

- the outcome and the job status;
- the changed repositories and files;
- the diffs;
- the test results.

Do not score a reply lower because its wording differs from the source reply. Score it on whether it states the same facts.

## Coworkers and hand-offs

| Coworker (type) | Workflow | Talks to | Holds |
|---|---|---|---|
| `khrbotnv` (`khr-writer`) | `khr-implement` | `send_message(to="khr-deps", pin-request.json)`; the requester's thread; P6: `send_file(to="khr-publisher", publish package)` | read-only GitLab, inference; shared cache read-only |
| `orchestrator` (`khr-fetcher`, admin for the shared write, `ncl` disabled) | `khr-fetch` | `send_message(to="khrbotnv", fetch summary)` | inference; GET-only to reviewed GitHub/npm hosts; shared cache read-write |
| `khr-publisher` (`khr-publisher`, **P6, built, not installed**) | `khr-publish` | `send_message(to="khrbotnv", KHR_PUBLISH result)` | **the only** write-scoped GitLab key; no internet; no discussion text |

### P6 `khr-publish`: built, publishing off

The pieces are in this branch. None of them can write until the operator completes the go-live list below.

- **Hand-off (khrbotnv).** `khr-job-prep/scripts/package_job.py` packages a `complete` outcome into one deterministic tar: `outcome.json`, the note target from `request.json`, the publish-form `result/note.md`, and the bundles. khrbotnv sends it with `send_file(to="khr-publisher", text="KHR_PUBLISH_PACKAGE sha256=<hex>")`, but only when `khr-publisher` is one of its destinations (step 9 of `khr-implement`). It isn't today.
- **Verify (khr-publisher).** `khr-publishing/scripts/publish.py run` re-derives every Git and GitLab fact instead of trusting the package. Which in-scope job and note target the package names is the sender's claim: it is checked for consistency and existence, but nothing binds it to the original request (residual risk below).
  - the hash and an allowlist of members (regular files only, size-capped);
  - status `complete` with no incidents;
  - manifest and job-scope membership, and the derived topic name;
  - private visibility of both projects (GitLab `GET`);
  - a read-only fetch of the target and topic branches;
  - the bundle names exactly the topic at the outcome head;
  - the base is on the remote, the head descends from the base, and the push is a fast-forward;
  - the commit list is exact, has no merges, and every author and committer is the manifest identity;
  - a continued MR is in the change set (the owned MR of the request, or this publisher's records or the handover `publications` for the change set: the issue and every MR of it) and is re-checked on GitLab: open, bot-authored, same project, no auto-merge, branch not protected and not the target or default branch;
  - a note on an MR goes into the request's discussion, also on a person's MR, whose branch is never pushed.
- **Publish.** Runs only with `--execute` and `"publishEnabled": true` in the fixed manifest, and writes only where the gateway allows (the gateway write key and stage C rules are the publish switch). Otherwise the result is `verified`, and nothing is written. Everything runs under one lock, with each step journaled intent-first:
  - an MR preflight before any write;
  - a fast-forward push, leased against the verified tip;
  - reuse of its own Draft MR, or creating one (a closed one is never replaced);
  - one note per publication: quick actions escaped, a marker checked on GitLab before posting.

  The model writes no text that reaches GitLab. See `khr-publishing/SKILL.md`.
- **Reply.** The one-line `KHR_PUBLISH={...}` result goes back to `khrbotnv`, which relays the links or the refusal to the thread.

**Trust boundary.** `publish.py` stops a bad *package*: one crafted by a compromised or prompt-injected khrbotnv. It is not the boundary against a misbehaving publisher *agent*, which could call git or the API directly. That boundary is the gateway, which holds the only write key and attaches it to this agent alone. The rules (`gateway-rules.md`, one set for the single bot account) narrow writes to the three endpoints the script uses, refuse every approve, merge and rebase endpoint for every agent, allow MRs only from `codex/khrbot-*` as a Draft titled `Draft: khrbot: …`, and hold each write for a human approval. They cannot see which project, which refs a push updates, push options, or note text: those need GitLab-side settings (protected target branches, the bot's role), or publishing moved out of the agent into a host-side process, which is a core change. Inside the script, `WriteGuard` (`write_policy.py`) refuses any write outside the same allowlist or outside the verified plan, with a per-run budget.

**Residual risk with a trusted publisher agent.** A compromised khrbotnv can choose which in-scope issue gets the note, and which job name (and so topic branch) its verified commits go to. It cannot publish unverified history, write outside the manifest projects, rewrite or force-push a branch, or touch an MR the publisher didn't create.

The cutover runbook (stages A Shadow, B Rehearse, C Cutover, with rollback and comms) is [CUTOVER.md](CUTOVER.md).

**Go-live list** (each item needs the owner's explicit OK; none is done):

1. **Create the `khr-publisher` agent group:**
   - type `khr-publisher`, Codex, `cli_scope` disabled, no MCP servers;
   - its own manifest at `/workspace/agent/khr-manifest.json`, with `jobRepositories` and `"publishEnabled": true`;
   - onboard the bundle `coworkers/khr-publisher.yaml` (it is in this branch; merging it installs nothing). After onboarding, keep only the destinations of item 2 and set `cli_scope` to disabled.
2. Destinations: `khrbotnv → khr-publisher` and `khr-publisher → khrbotnv`, and nothing else.
3. In the khr OneCLI only: move the rules to stage C1 of `gateway-rules.md` (exact list, order and verification checklist in `gateway-rules.json`), with the GitLab write key attached to `khr-publisher` alone (selective mode). In C1 the publisher may write only to the private scratch project, and every push, MR and note is held for a human approval. Approve, merge, `PUT`, `PATCH` and `DELETE` stay blocked for every agent.
4. **GitLab-side prerequisites** (`gateway-rules.md`, "Cutover prerequisites"): protected target branches with the bot excluded from both merge permissions, bot approvals excluded by MR approval rules, bot role Developer. Then do one supervised publish to the scratch project in C1, and move to C2 (real projects, writes still approved) only after it passes. The gateway write key and rules are the publish switch; there is no env switch.

## Takeover: history import

At cutover, the new install takes over the source bot's account. It must not answer a request twice, and it must know which work is still open. `khr-handover/scripts/handover.py` is a host-side operator tool for this. No agent runs it.

**When.** Drain the source worker. Stop the service. Take a state backup with the bot's `backup-state` command. Then run `handover.py inspect` on the backup, read the problems, and run `handover.py export`.

**What it reads.** One SQLite backup. The tool hashes it once (SHA-256) and parses that exact copy, read-only and immutable, after `integrity_check` returns `ok`. It uses:

- the metadata keys for the deployment, the account id and the activation boundary;
- the jobs;
- the status notes (desired and delivered revision);
- the outbox of final replies;
- the publications (repository, topic branch, push, Draft MR), one per target project;
- the to-do capture.

**What it writes.** A `khr-handover/1` manifest, mode 0600, outside the repository:

- the activation boundary and the account;
- one request per source note: ids, state, status note id, topic branch and MR iid;
- the pending replies, with their markers;
- every publication, with a status: `failed`, `mr-open`, `pushed` or `unpushed`;
- a regex for the source's reply marker, `<!-- khrbot:<kind>:<job id> -->`.

The pending replies are sent by khr-publisher at cutover: copy the manifest to `<khr-publisher group>/khr-handover.json` and send `KHR_REPLIES owed` (`reply.py owed`). Each reply is a fixed template that ends with the source's marker, so nothing the source already posted is repeated. Every khr reply to an MR request (publish note, reply package, rejection, owed reply) is posted in the request's discussion, like the source bot's. An owed reply on an MR discussion is posted in that discussion, where the source looks for its markers. An owed `ack` for a job that was still open becomes that job's terminal reply, with the source's `failed` marker, so an older acknowledgement on GitLab does not hide it. An owed `ack` is also an undelivered status edit: the publisher takes over that status note (`replyNoteId`) and edits its `Job status:` line to the request's state (`failed` for a job that was still open), and never posts a second status note for that request.

It holds no request text, note bodies, errors, URLs or tokens. `validate_manifest.py` checks the contract. The intake side reuses it.

**State mapping.**

| Source | Manifest |
|---|---|
| `complete` / `failed` / `rejected` | `done` / `failed` / `rejected` |
| `queued` | `queued` |
| `claimed`, `preparing`, `running` | `running` |
| `publishing` | `publish-pending` |
| inbox disposition `superseded` | `superseded` (no job) |

**What it refuses:**

- a corrupt file;
- a schema other than the one the current source code creates;
- an unknown state, kind or disposition;
- a malformed or inconsistent job id;
- an orphan row;
- a duplicate note;
- a captured or unresolved to-do that has no job (let the source drain first);
- a foreign deployment or account;
- a missing identity value without its flag, or a flag that differs from the state;
- an output path inside a git checkout, or one that exists.

It never guesses a value. See `khr-handover/SKILL.md`.
