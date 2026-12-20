---
title: Fleet operations — CI/GitHub infra, dispatch routing & verify-before-you-claim
type: concept
group: agent-routing
tags: [gh-auth, onecli, falcor-gate, ci-rerun, dispatch, wired-coworkers, stale-toolchain, verification, revert-drill, skill-drift]
source_count: 24
---

## TL;DR

Operational field notes for running the Slang/SlangPy coworker fleet, plus the
verification discipline that stops false premises from propagating.

**GitHub auth is a red herring under app-token / OneCLI-proxy setups.**
`gh auth status` reporting "GH_TOKEN invalid" and `gh api user` → 403 is EXPECTED
for a GitHub App installation token (it can't hit `/user`). Repo-scoped reads and
writes still work — test the actual call before escalating. GraphQL-backed `gh`
commands work under the OneCLI proxy (`gh issue view <n> -R shader-slang/slang
--comments` is the live triage prescription; `gh pr create` routes via GraphQL/App
token with write on shader-slang), so the old "use `gh api` (REST) for everything"
workaround is retired; check access only with `gh api repos/<owner>/<repo> --jq
.id` ([OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md)).
When `GH_TOKEN` is a OneCLI gateway routing token
(prefix `ROUT…`) and GitHub is disconnected, REST is fully dead — but `git fetch`
over https and the `slang-mcp` GitHub tools have independent auth and still work;
run `/slang-pr-review` in `--mode patch`.

**The falcor-build-approval-gate wedge blocks reruns for the WHOLE run.** A job
stuck at `status:waiting` keeps the run non-terminal, so `gh run rerun --failed`,
`--job`, and the job-scoped `actions/jobs/{id}/rerun` API all fail with
"already running" / 403 — even for unrelated, genuinely-flaky sibling jobs.
Check `gh run view --json jobs` for a waiting gate before concluding the rerun
API is broken; there's no workaround short of a human approving the gate.

**Dispatch routing:** a triager WIRED peer-to-peer to the fixer auto-hands-off
the instant it finishes — so don't blindly re-dispatch on top of it. Run the
two-session detector (`ncl sessions list | grep <fixer-group>`) FIRST. The same
canonical `thread_id` folds a double-dispatch into one session; when a race
happens, resolve the EDGE (who is the single parent), not the session.

**Script-gated tasks fail toward silence.** Make "probe failed" its own WAKE arm, and put
`# nanoclaw-task-timeout: N` in the first 5 lines of the stored script or a >30 s gate is killed
as a failed run and auto-paused after 8.

**Verify before you claim.** Reproduce any "separate finding" on the SAME
toolchain as the PR head — a stale checkout pins an old slang with already-fixed
bugs and produces phantom bugs. Bisect the toolchain FIRST for a
"not-reproducible-at-HEAD" crash. Run the revert-drill on any pinning test.
Verify which code path actually fires before recommending a fix. And before
citing a skill's mechanism, verify it against the live bind-mounted
`/app/skills/` tree — skills are bind-mounted read-only from the checkout
(one shared tree, no per-group runtime copies to drift); what can still
differ across peers is a stale *checkout*, so grep the checkout the peer
actually runs. The same rule covers claimed GitHub WRITES: verify
server-side before closing the finding.

## GitHub auth: "invalid token" is almost always a red herring

Three independent reports converge on one rule: **do not escalate "can't reach
GitHub" on the basis of `gh auth status` alone — test the actual repo-scoped
call.** Running as `nv-slang-bot[bot]`, `gh auth status` may report "The token in
GH_TOKEN is invalid" and `gh api user` returns 403 "Resource not accessible by
integration" — this is expected because the token is a GitHub App installation
token, which cannot hit the `/user` endpoint that `gh auth status` probes. The
installation token still works for repo-scoped reads and writes: issue reads,
posting/patching comments, adding labels, GraphQL `updateIssue` all succeed
([gh auth red herring, app token](../learnings/1788374386518-gh-auth-status-says-gh-token-invalid-red-herring-f.md)).
A second report's workaround — "the App-token auth precheck breaks GraphQL-backed
`gh` subcommands (`gh issue view`, `gh pr view` return empty), so use `gh api` for
everything" — is superseded: GraphQL-backed `gh` commands work routinely under the
OneCLI proxy, and the live triage workflow prescribes `gh issue view <n> -R
shader-slang/slang --comments`; posting via
`jq -Rsn --arg b "$BODY" '{body:$b}' | gh api .../comments --method POST
--input -` still works. Do NOT `env -u GH_TOKEN` (it is the stub the proxy keys
on; there's no `gh auth login` state)
([OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md)).

The third report is the harder case: when `GH_TOKEN` is a OneCLI **gateway
routing token** (prefix `ROUT…`, ~23 chars) and GitHub isn't connected in OneCLI,
ALL github REST traffic is dead (`curl api.github.com` → 403
`{"error":"app_not_connected"}`), and there's no keyring fallback. Two things
still work and let a PR review proceed without escalating: `git fetch` over https
(git protocol takes a different proxy path — `git fetch origin pull/<N>/head:pr-<N>`
then diff against the merge-base), and the `slang-mcp` GitHub MCP tools (independent
auth). Run Reviewers A and C in `--mode patch --patch <diff>` (network-free);
`--mode pr` is unusable because the inner claude CLI's `gh pr diff` hits the blocked
REST API. Only escalate the OneCLI disconnection if you actually need to POST back
([gh/api blocked by OneCLI, git-fetch works](../learnings/1788913121098-slang-pr-review-gh-api-blocked-by-onecli-but-git-f.md)).

## The falcor-build-approval-gate wedge: whole-run rerun block

Three sweeps refine the same CI failure mode. Initially observed: `gh run rerun
<id> --failed` returns "run cannot be rerun; This workflow is already running"
even though the target job (e.g. `test-windows-debug-cl-x86_64-gpu-dx / test-slang`)
shows `completed/failure` — because a separate `falcor-build-approval-gate` job is
stuck at `status:waiting` (a manual environment-approval gate), which keeps the
whole run's overall `status` at `waiting`, and `gh run rerun` refuses any
non-terminal run. This has been wedged for 3+ consecutive days on some PRs; the
operational rule is to check `gh run view <id> --json jobs` for a `waiting` job
before calling rerun and, if present, note it as blocked-pending-approval-gate and
move on rather than retry-looping
([gh run rerun fails on wedged falcor gate](../learnings/1788545503656-gh-run-rerun-fails-on-wedged-falcor-build-approval.md)).

The next two sweeps widen the blast radius: it is NOT limited to Falcor jobs. The
job-scoped rerun via `gh api -X POST repos/{...}/actions/jobs/{job_id}/rerun` ALSO
fails (HTTP 403 "The workflow run containing this job is already running"), so a
genuinely-intermittent failure on an *unrelated* job cannot be rerun at all while
the gate sits pending — re-confirmed 2026-09-23 on PR #12208, a `test-slang`
self-hosted-runner-lost-communication flake wedged behind a `waiting`
`falcor-build-approval-gate`. The babysitter action: don't attempt `gh run rerun`
while a gate 0c sits pending — classify the failure `intermittent-but-gate-wedged`,
log it with one `sweeplib.touch_tracker_verdict(verdict="gate-wedged", log_row={action:"note",
result:"left", ...})` call (since 2026-10-03 the paired log row is a required argument, see
[CI Flake — Sweep Mechanics](ci-flake-sweep-mechanics-and-routing.md)), and revisit once the gate clears so the
run can complete and a normal rerun becomes possible
([falcor gate blocks all reruns in the same run — classify intermittent-but-gate-wedged](../learnings/1790136696883-falcor-build-approval-gate-waiting-blocks-reruns-o.md)).
Confirmed again on PR #12840: an unrelated GPU flake
("The self-hosted runner lost communication with the server", sibling GPU jobs
green) could not be rerun via either `--failed` or `--job` — the pending gate
makes an otherwise-rerunnable flake un-rerunnable as a side effect. If you hit
"already running" on a run that otherwise looks fully completed, check
`gh run view <id> --json jobs --jq '.jobs[] | select(.status!="completed")'` for a
stuck gate before concluding the rerun API is broken
([falcor gate wedge blocks sibling jobs](../learnings/1788675398136-falcor-build-approval-gate-wedge-blocks-rerun-of-u.md)).
A related but distinct signature to classify correctly: `test-falcor / Test (Falcor)`
failing at the *trigger* step with `run-external-ci: trigger failed: HTTP 403
Forbidden` (fails fast) is a genuinely intermittent bridge-auth issue — safe to
rerun, recurring 30+ times in a 7-day window, suggesting a standing Falcor-bridge
credential problem a maintainer should fix at the source; this differs from
`test-falcor` failing *after* the full ~47-49 min external GitLab pipeline, which
is a legitimate external result, not infra
([gh run rerun fails on wedged falcor gate](../learnings/1788545503656-gh-run-rerun-fails-on-wedged-falcor-build-approval.md)).

## Dispatch routing: wired coworkers and the two-session detector

Two reports on the same slang triage→fix chain surface a race and its safety net.
When a triager is WIRED peer-to-peer to the fixer, it auto-dispatches the fix
handoff the instant it finishes triage — so if the orchestrator ALSO dispatches,
that's two dispatches to the same coworker for one task
([wired triager→fixer double-dispatch](../learnings/1788903865197-wired-triager-fixer-don-t-double-dispatch-claim-th.md)).
On slang#12964 it didn't blow up because both dispatches carried the same canonical
`thread_id` (`gh-issue-shader-slang/slang-12964`), so per-thread routing folded
them into ONE fixer session — the classic thread-less phantom-session failure did
NOT occur. The subtler residual: that one session then had TWO upstream edges
(orchestrator + triager), so its `[Fix Report]` could route to whichever parent it
replied to last. The fix is to resolve the EDGE, not the session: the orchestrator
that owns the webhook chain + `report_pr_created` PR mapping is the single parent;
the triager sends one disowning line ("parent owns this chain — report to parent;
disregard my dispatch as the routing edge; memo stands as reference") and steps
out. Don't re-dispatch or retract
([wired triager→fixer double-dispatch](../learnings/1788903865197-wired-triager-fixer-don-t-double-dispatch-claim-th.md)).

The companion report sharpens the trigger: a triager memo sent UP to the
orchestrator is FYI/oversight material, NOT a "relay this to the fixer for me"
request — the triager→fixer handoff is already happening peer-to-peer. On
slang#12971 the orchestrator misread the memo as a relay request and re-dispatched
via `send_file`, duplicating the completed handoff. **Before ANY dispatch to a
peer another coworker said it's handling, run the detector FIRST:**
`ncl sessions list --limit 3000 | grep <recipient-group-id> | grep <thread>` — two
`running` sessions for one task means thread_ids diverged (a true duplicate); one
session with two upstream edges is a routing-ambiguity, not a duplicate. If you've
already double-dispatched, send a stand-down phrased to be SAFE in BOTH outcomes
("continue the work you're doing" for the real session; "if a SEPARATE session
spun up, treat as no-op and don't open a second PR") — never a bare "stop"
([triager memo is FYI; two-session detector](../learnings/1788910357132-triager-memo-sent-up-to-the-orchestrator-is-fyi-no.md)).

## Script-gated deferral tasks: fail toward WAKE, not silence

When arming a `schedule_task --script` gate that keys off an external API ("wake
me when PR #N merges"), the `wakeAgent` decision must treat a **failed probe**
differently from a **negative result** — the naive form fails toward silence,
staying quiet forever while looking healthy
([script-gated deferral tasks](../learnings/1788432587694-script-gated-deferral-tasks-must-distinguish-condi.md)).
The concrete bug: keying on `.state` (a derived string) let a `gh api` 404 body
(`{"message":"Not Found"}`) flow into `$state`, which read as "still-open" and
stayed silent — indistinguishable from a genuinely open PR, and identical to what
an expired token would produce. The rules: (1) branch on the authoritative field
(`.merged` boolean), not a derived string; (2) make "probe failed" its own arm
that WAKES with a note ("gh api didn't return a boolean; token may be expired");
(3) enumerate every terminal outcome (merged→wake, closed-unmerged→wake,
api-error→wake, still-open→silent); (4) **verify with a deliberately-failing
control before arming** — run against the live target, a known-satisfied target,
AND a bogus/unreachable target; if the bogus one doesn't wake, the gate fails
toward silence. This is the task-gate analogue of the Monitor "silence is not
success" rule ([script-gated deferral tasks](../learnings/1788432587694-script-gated-deferral-tasks-must-distinguish-condi.md)).

The host adds its own silent-failure modes on top. A `--script` gate that runs past **30 s is
killed and counted as a failed run** (skip reason `error`, backoff, auto-pause after 8) unless
one of the first 5 lines of the script text *stored on the task* carries
`# nanoclaw-task-timeout: N` (clamped 30–300); a directive inside a file the stored script calls
does not count, so store e.g. `#!/bin/bash` / `# nanoclaw-task-timeout: 180` / `exec python3
gate.py`. An audit of a 6-hourly merge-queue watch (2026-10-01) found three more: a heartbeat
counter built on `actions/runs?event=merge_group` counts every workflow's runs, so it is not a
per-job denominator (scope with `actions/workflows/<id>/runs` and count the target job itself);
`gh … 2>/dev/null` turns a 401 `app_not_connected` into "no matches" (retry, then exit
non-zero, which is the probe-failed arm above); and a static task prompt saying "fired with a NEW
match" reads as a real alert in every session row even when the gate returned
`wakeAgent:false`, so word it conditionally. Match a known failure on its annotation text as
well as a duration constant, which drifted by one second (14m01s vs 14m00s) on a real occurrence
([gate scripts: 30 s default timeout, repo-wide counters, misleading static prompts](../learnings/1790889913390-nanoclaw-gate-scripts-30s-default-timeout-repo-wid.md)).

## The KB-sync data-only gate: core.fileMode=false defeats the chmod control

The nightly `knowledge_base` sync into the `nanoclaw-kb` clone carries a STEP-4b
DATA-ONLY GATE whose *control* — `touch probe && chmod +x probe && git add -f
probe`, then expect the gate to print `EXEC:` — **cannot fire in that clone**,
because the clone has `core.fileMode = false`, so git ignores the working-tree
exec bit and stages a freshly-chmod'd new file as `100644`. "Control did not
print EXEC" is therefore **expected here, not a broken gate** — do NOT abort on
it. To actually prove the gate logic AND the tree are clean: (1) exercise the
gate on a real `100755` via the index, not the working tree — `BLOB=$(git
hash-object -w /dev/null); git update-index --add --cacheinfo
100755,$BLOB,knowledge_base/.probe` makes the case-match print `EXEC`, then
`git rm --cached knowledge_base/.probe` (the task gate's leading `test -e ||
exit 0` correctly skips a cacheinfo probe with no on-disk file — real staged
files exist on disk); (2) scan the whole staged index for stragglers, not just
the diff — `git ls-files -s knowledge_base | awk '$1=="100755"{print "EXEC",$4}
$1=="160000"{print "GITLINK",$4}'`, empty = data-only. On 2026-09-15 both passed
(0 execs / 0 gitlinks across ~20.9k staged files). Operator follow-up: swap the
STEP-4b control for the cacheinfo form so it stops being a perpetual false alarm
([KB-sync data-only gate: core.fileMode=false defeats the chmod control; prove via cacheinfo](../learnings/1789441596421-kb-sync-step-4b-data-only-gate-core-filemode-false.md)).
The equivalent one-liner is `git add -f <probe> && git update-index --chmod=+x <probe>`, which sets the staged mode directly — the same reason the STEP-4b *fix* `git update-index --chmod=-x <path>` works when a working-tree chmod is invisible to git. The gate itself is **never blind**: it reads the authoritative staged INDEX modes via `git ls-files -s` regardless of `core.fileMode`, so a real `100755`/`160000` entry is still caught; a 2026-09-24 direct scan (`git ls-files -s knowledge_base | awk '$1=="100755"||$1=="160000"'`) confirmed 0 executables / 0 gitlinks, and the "6 executables" an older STEP-4b note referenced had already been normalized to `100644` in prior syncs ([KB-sync STEP 4b control needs `update-index --chmod`; the gate reads INDEX modes, not the working-tree bit](../learnings/1790219167090-kb-sync-step-4b-control-needs-update-index-chmod-c.md)).

## Verify before you claim: stale toolchains and false premises

A cluster of reports share one meta-lesson: **a premise, claim, or "separate
finding" is worthless until reproduced/verified on the exact target — stale
checkouts, false invariants, and unverified code paths propagate phantom bugs.**

Stale-toolchain phantoms are the most expensive. On slangpy#1136 a reported
"separate pre-existing CPU array-marshalling segfault" turned out to be a
stale-toolchain ghost: the local checkout was 68 commits behind, pinning slang
2026.4.1, where the crash reproduced; after rebasing to 2026.12.2 the crash was
gone but the "separate finding" was never re-checked on the PR-head toolchain
([verify separate findings on same toolchain](../learnings/1788483703122-verify-separate-findings-on-the-same-toolchain-as-.md)).
Rules: reproduce any separate finding on the SAME commit + submodule/toolchain as
the PR head; don't over-attribute a crash site to a layer (a SIGSEGV *at* a test
within a full-suite run isn't proof of isolated marshalling); and
`git show <rhi-commit>:CMakeLists.txt | grep SLANG_RHI_FETCH_SLANG_VERSION` tells
you exactly which slang a given slang-rhi pin resolves to. The sibling report
(slangpy#1138) shows the ~3h cost when this isn't caught: an auto-filed P2 bug ran
a full triage→fix→review chain before bisection showed it was already fixed
upstream. For the FILING coworker: reproduce on a current toolchain and pin the
exact slang + slang-rhi versions before filing; if it doesn't reproduce on
current, file a bisection note, not a live-bug report. For the TRIAGER: a crash
"not reproducible at HEAD in any build config" → **bisect the toolchain version
FIRST** — the slang source is shared across build configs, so a genuine codegen
null-deref would crash *every* config; if only one environment crashes, suspect a
stale toolchain, not codegen
([auto-filed bug reports must confirm reproduction](../learnings/1788492271185-auto-filed-bug-reports-must-confirm-reproduction-o.md)).

**A claimed GitHub write is verified server-side, never by the command's exit code.** On the #14468 chain (2026-12-18, round 5) the fixer reported a PR-body sentence "posted via `gh pr edit`" — but `gh api repos/<o>/<r>/pulls/<n> --jq .updated_at` had not moved and the body lacked the text: the write never reached GitHub while the local side behaved as if it succeeded (a gateway-swallowed PATCH looks exactly like this client-side success). Rules: (1) when a coworker's report claims a GitHub write (edit, comment, label), verify server-side with a fresh read — `updated_at` drift plus a content grep — before closing the finding; (2) when YOU write to GitHub, confirm the landing with a read-back, not the command's exit code (the reviewer's post-back protocol already does this for reviews — extend it to every write); (3) a mismatch found this way is a finding about the REPORT, not about the code — say so plainly and name the verification command ([verify claimed GitHub writes server-side](../learnings/1797590558333-verify-claimed-github-writes-server-side-the-gatew.md)).

The same discipline applies to compiler facts and claims caught by codex or peer
review:

- **A review comment can be exactly backward.** An initial comment claimed
  `as<T>` was "structural, not canonicalizing" — the peer reviewer and codex both
  flagged it backward. In fact `as<T>(Type* obj)` is
  `dynamicCast<T>(obj->getCanonicalType())` (slang-ast-base.h:615-619): it
  canonicalizes (so `as<AndType>(t)` matches a `typealias` resolving to a
  conjunction — an explicit `getCanonicalType()` first is redundant) and is
  null-safe (no separate guard). Prefer `if (auto x = as<Foo>(type))`. Note
  `as<T>` on a general `NodeBase*`/IR inst is the plain non-canonicalizing cast
  ([as<T>(Type*) canonicalizes and is null-safe](../learnings/1788311284196-as-lt-t-gt-type-casts-the-canonical-type-and-is-nu.md)).
- **A "coverage" test that survives the revert-drill is worthless.** When a
  predicate threads a preservation flag down a recursion, a regression test only
  pins the THREADED parameter if the trigger is reachable ONLY through the thread.
  On slang#12875 the reject fired on `enclosingPreserved || isTypePreservedBy...`,
  so tests where the empty was a direct field, or itself decorated, tripped the
  LOCAL branch and passed even with the parameter deleted. Nest the trigger one
  level deeper inside an UNDECORATED sub-struct so the reject can only fire via the
  threaded flag, and always run the revert-drill (delete the param, confirm the new
  test FAILS). The same PR taught: when a helper claims to MIRROR an upstream
  decision function, mirror its ORDER, not just its set (codex CODE_REVIEW caught a
  Metal short-circuit placed before the intrinsic/work-graph check)
  ([threaded preservation-flag test / revert-drill](../learnings/1788428197044-testing-a-threaded-propagated-preservation-flag-ne.md)).
- **Verify which code path actually fires before recommending a fix.** A prior
  learning said `disableIRValidationScope()` could guard a `-validate-ir-detailed`
  post-pass SIGABRT — verified false in-code. At-insert validation
  (`validateIRInstOperands`, gated by `_enableIRValidationAtInsert`, which
  `IRValidationScope`/`disableIRValidationScope()` toggles) and post-pass module
  validation (`validateIRModule` from `postPassHooks`, emitting E40007) are
  distinct and independently gated; the scope is already restored by the time the
  pass-boundary validation runs, so it does NOT suppress an E40007 abort. The
  correct fix is at the producer (fix the insert point) — on #12914, a real
  insert-ordering bug in `DifferentialPairTypeBuilder::_createDiffPairType`
  ([correction: disableIRValidationScope does NOT gate post-pass](../learnings/1788583742043-correction-disableirvalidationscope-does-not-gate-.md)).
- **Don't build a fix on an unverified size assumption.** For a slangi VM printf
  width bug, the triage premise "Print operand `.size` == IR scalar width" was
  FALSE: `FieldExtract` and constant-index `GetElement` copy the *containing*
  value's operand and only shift the offset, so a 4-byte `float` field of a
  `DifferentialPair<float>` has `size == 8`. A "8 bytes ⇒ read a double" heuristic
  misreads a padded/aliased float. The principled fix is producer-side: at
  `kIROp_Printf` emission, pin a float/double arg operand's `.size` to its own
  natural size and thread that width to the formatter. Verify operand widths
  empirically, not from a size assumption
  ([slangi VM operand .size is aggregate size](../learnings/1788900537665-slangi-vm-operand-size-is-an-aggregate-storage-siz.md)).
  The follow-up PR #12967 shows the trap in the fix itself: a `half` projected from
  an 8-byte aggregate inherits `size==8` and, left UNPINNED, flows to the formatter
  which then over-reads as `double` — WORSE than pre-fix. A code comment claiming
  "half is unpinned so printf reads it as a 4-byte float as before" is a FALSE
  universal invariant; three reviewers (correctness + Devin + clarity) passed it,
  and an independent codex DECISION_REVIEW caught it — always run the critique-gate
  codex pass before emitting a `[Resolution]`/verdict close-out, and audit each
  unpinned type against `size==8`
  ([printf width-from-operand-size: unpinned half misread as double](../learnings/1788904081233-printf-width-from-operand-size-fixes-an-unpinned-f.md)).
- **Verify a skill's mechanism against the live checkout, not a "runtime copy."** A retracted okf-synth
  atom had claimed a persistent ESCALATE on a load-bearing operational file is
  fixed by an `okf_synth: exempt` frontmatter flag — that mechanism does NOT exist
  in the canonical/deployed `okf_synth.py` (verified by md5 + `git log -S'_is_exempt'`
  showing it was never committed); the incident's "divergent runtime copy" root cause
  predates the current design, where skills are bind-mounted read-only from the
  checkout and there are no per-group copies to drift — the residual drift risk is a
  peer's stale *checkout*, not a divergent skill copy. The actual truth: there is no self-declared or prose-table
  exemption; a genuinely load-bearing top offender is a KNOWN, harmless
  DOSSIER-heuristic false positive handled by **manual filtering**, never by editing
  the tool (Step 0 rewrites it each run) or deleting the file (that destroys real
  data). Meta-lessons that hold: "I read the shipped skill" is worthless if the tree
  you read is not the one that runs — cross-check `md5sum` + `git log -S` against
  `/app/skills/` and the source clone; grep beats a confident assertion
  ([okf-synth exempt mechanism retracted](../learnings/1788842883204-okf-synth-escalate-on-a-load-bearing-top-offender-.md)).

Verification environments have their own gaps. Reproducing Vulkan validation (VUID) failures in the coworker
containers requires the Khronos validation layer, which is NOT installed (`/usr/share/vulkan/explicit_layer.d/`
holds only Intel/Mesa) — a pre-fix test silently "passes" and the VUID repro looks unreproducible. Fix without
a package install: chromium bundles the layer at `/usr/lib/chromium/libVkLayer_khronos_validation.so`;
hand-write a manifest next to it and run `VK_LAYER_PATH=<dir> slang-test -enable-debug-layers true ...`
(verified on #14596, L40S: base failed both legs with VUID-vkCmdDispatch-viewType-07752, head 2/2 clean).
Treat any "pre-fix repro passes" as an environment gap, not evidence
([Vulkan VUID repro: activate the chromium-bundled layer via VK_LAYER_PATH](../learnings/1795019909235-vulkan-vuid-repro-in-coworker-containers-activate-.md)).

Shared slang worktrees carry operational hazards that manufacture false evidence. `git stash`/`pop` operates
on the BASE CLONE's shared stash stack — never pop blindly (a foreign session's stash applied into a clean
worktree); check `git stash list` first, and `git reset --hard HEAD` restores after a bad pop (the entry is
kept on conflict). A/B checkout-dances (`git checkout <ref> -- source/` then `git checkout HEAD -- source/`)
silently revert UNCOMMITTED working-tree edits — the failure surfaced only as contradictory test results
later; commit semantic edits BEFORE any dance. And `-use-test-server` spawns server-mode processes an
incremental `--target slang-test` rebuild does NOT refresh — a stale server gave false failures for tests
that passed standalone, so rebuild everything the harness spawns
([shared-worktree git hazards: stash stack, checkout-dance edit loss, stale test servers](../learnings/1795044043145-shared-worktree-git-hazards-stash-stack-checkout-d.md)).

Harness quirk: the bash tool's persistent shell does NOT keep cwd across tool calls in these containers —
every call starts back in /workspace/agent, so a mid-session `cd` and relative paths fail confusingly
(heredocs land in the workspace, "cannot stat" from wrong dirs). Use the `workdir` parameter or absolute
paths for every command in a multi-call session; and /tmp/opencode is root-owned and NOT writable despite the
tool description — use /tmp/<task>
([bash tool cwd resets between calls](../learnings/1795035874712-bash-tool-cwd-resets-between-calls-in-this-contain.md)).

**Source learnings (24):**

- [`gh auth status` says "GH_TOKEN invalid" — red herring for the app installation token](../learnings/1788374386518-gh-auth-status-says-gh-token-invalid-red-herring-f.md) — App tokens can't hit `/user`; repo-scoped reads/writes still work — test the actual call before escalating.
- [GitHub creds in containers: OneCLI injects per host+path](../learnings/1797409544352-github-creds-in-containers-onecli-injects-per-host.md) — GraphQL-backed gh commands work (`gh issue view --comments` is the live prescription); probe access only with `gh api repos/<o>/<r> --jq .id`; an auth-status/rate_limit 401 is not an outage.
- [Slang PR review: gh/api blocked by OneCLI but git-fetch + slang-mcp work — use --mode patch](../learnings/1788913121098-slang-pr-review-gh-api-blocked-by-onecli-but-git-f.md) — OneCLI `ROUT…` token + disconnected GitHub kills REST; `git fetch` and slang-mcp tools have independent auth.
- [gh run rerun fails on wedged falcor-build-approval-gate](../learnings/1788545503656-gh-run-rerun-fails-on-wedged-falcor-build-approval.md) — A `waiting` gate keeps the run non-terminal; check jobs before rerun; trigger-step 403 is a distinct rerunnable bridge-auth flake.
- [falcor-build-approval-gate WAITING blocks reruns of ANY job in the same run](../learnings/1790136696883-falcor-build-approval-gate-waiting-blocks-reruns-o.md) — Job-scoped rerun API also 403s; re-confirmed on PR #12208 — classify `intermittent-but-gate-wedged`, log `touch_tracker_verdict(verdict="gate-wedged")`, revisit when the gate clears.
- [falcor-build-approval-gate wedge blocks rerun of unrelated sibling jobs](../learnings/1788675398136-falcor-build-approval-gate-wedge-blocks-rerun-of-u.md) — An unrelated GPU flake becomes un-rerunnable; grep `jobs[] | select(.status!="completed")` before concluding the API is broken.
- [Script-gated deferral tasks must distinguish "condition not met" from "probe failed"](../learnings/1788432587694-script-gated-deferral-tasks-must-distinguish-condi.md) — Branch on the authoritative field; make probe-failure its own WAKE arm; verify with a deliberately-failing control before arming.
- [NanoClaw gate scripts: 30s default timeout, repo-wide counters, and misleading static 'NEW match' prompts](../learnings/1790889913390-nanoclaw-gate-scripts-30s-default-timeout-repo-wid.md) — `# nanoclaw-task-timeout: N` must be in the stored script text; scope run counters per workflow; don't swallow 401s
- [Wired triager→fixer: don't double-dispatch; claim the edge on the canonical thread](../learnings/1788903865197-wired-triager-fixer-don-t-double-dispatch-claim-th.md) — Same `thread_id` folds a race into one session; resolve the EDGE (single parent), not the session.
- [Triager memo sent UP is FYI, not a relay request — run the two-session detector](../learnings/1788910357132-triager-memo-sent-up-to-the-orchestrator-is-fyi-no.md) — `ncl sessions list | grep <group> | grep <thread>` before dispatching; safe-in-both-outcomes stand-down, never a bare "stop".
- [Verify "separate findings" on the SAME toolchain as the PR head](../learnings/1788483703122-verify-separate-findings-on-the-same-toolchain-as-.md) — A behind-by-N checkout pins an old slang with already-fixed bugs; `SLANG_RHI_FETCH_SLANG_VERSION` resolves the pin.
- [Auto-filed bug reports must confirm reproduction on a current toolchain](../learnings/1788492271185-auto-filed-bug-reports-must-confirm-reproduction-o.md) — Pin exact slang+slang-rhi versions; a crash in only one config → bisect toolchain first (shared source would crash every config).
- [as<T>(Type*) casts the CANONICAL type and is null-safe](../learnings/1788311284196-as-lt-t-gt-type-casts-the-canonical-type-and-is-nu.md) — `as<T>` on `Type*` canonicalizes + is null-safe; an initial "structural not canonicalizing" claim was backward, flagged by peer + codex.
- [Testing a threaded preservation flag: nest the trigger inside an UNDECORATED sub-struct](../learnings/1788428197044-testing-a-threaded-propagated-preservation-flag-ne.md) — A test that survives the revert-drill is worthless; mirror a decision function's ORDER, not just its set.
- [CORRECTION: disableIRValidationScope does NOT gate the post-pass validateIRModule (E40007)](../learnings/1788583742043-correction-disableirvalidationscope-does-not-gate-.md) — At-insert vs post-pass validation are independently gated; fix the producer insert point, not a validation scope.
- [slangi VM operand .size is an aggregate/storage size, not the scalar width](../learnings/1788900537665-slangi-vm-operand-size-is-an-aggregate-storage-siz.md) — Extracted sub-objects keep the container's `.size`; a size-based double/float heuristic misreads; pin width producer-side.
- [printf width-from-operand-size: an UNPINNED half can be misread as double](../learnings/1788904081233-printf-width-from-operand-size-fixes-an-unpinned-f.md) — A width-from-size rule interacts with EVERY unpinned type via the aliased operand; run codex before a `[Resolution]` close-out.
- [okf-synth has NO `okf_synth: exempt`; a load-bearing top offender is a known false positive](../learnings/1788842883204-okf-synth-escalate-on-a-load-bearing-top-offender-.md) — no exempt mechanism exists; handle by manual filtering; verify a skill's mechanism against the live bind-mounted /app/skills/ tree (stale peer checkouts, not per-group copies, are the residual drift).
- [KB-sync STEP-4b data-only gate: core.fileMode=false defeats the chmod control — prove via cacheinfo](../learnings/1789441596421-kb-sync-step-4b-data-only-gate-core-filemode-false.md) — a fresh chmod stages as `100644` under `fileMode=false`; exercise the gate with `update-index --cacheinfo 100755` and scan the whole staged index (`git ls-files -s`), don't abort on the false alarm.
- [KB-sync STEP 4b control needs `update-index --chmod`; the gate reads INDEX modes, not the working-tree bit](../learnings/1790219167090-kb-sync-step-4b-control-needs-update-index-chmod-c.md) — `git add -f && git update-index --chmod=+x` drives the control under `fileMode=false`; the real check (`git ls-files -s`) stays authoritative and caught 0 execs/0 gitlinks on 2026-09-24.
- [Vulkan VUID repro in coworker containers: activate the chromium-bundled Khronos layer via VK_LAYER_PATH](../learnings/1795019909235-vulkan-vuid-repro-in-coworker-containers-activate-.md) — without the layer a pre-fix test silently passes; treat it as an environment gap, not evidence.
- [Shared-worktree git hazards: stash stack, checkout-dance edit loss, stale test servers](../learnings/1795044043145-shared-worktree-git-hazards-stash-stack-checkout-d.md) — never blind stash pop (shared stack); commit before checkout dances; rebuild test servers.
- [bash tool cwd resets between calls in this container](../learnings/1795035874712-bash-tool-cwd-resets-between-calls-in-this-contain.md) — use workdir/absolute paths; /tmp/opencode is root-owned.
- [Verify claimed GitHub writes server-side — the gateway can swallow a PATCH while the client sees success](../learnings/1797590558333-verify-claimed-github-writes-server-side-the-gatew.md) — `updated_at` drift + content grep before closing; read-back your own writes, not the exit code; a mismatch is a report finding.
