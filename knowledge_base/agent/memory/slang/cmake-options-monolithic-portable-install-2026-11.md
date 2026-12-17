---
type: chain
description: Weekly CMake Options on master red since 11-04 — portable raytracing module installs loose .slang-module under SLANG_BUILD_MONOLITHIC_STANDARD_MODULE_LIBRARY=ON
---

# CMake Options red: monolithic std-module lib + portable raytracing install (11-07)

**Found** by slang-discord-support (msg 511784). Scheduled `CMake Options` run 42353637429 on master
`ae4e57957a` finished `failure` at 12:53Z. 13 of 491 jobs failed: every `SLANG_BUILD_MONOLITHIC_STANDARD_MODULE_LIBRARY=ON`
entry, plus `check-cmake`. The install check reports a loose `slang/raytracing/portable.slang-module`.

**Verified by me (source at HEAD):**
- `source/standard-modules/raytracing/portable/CMakeLists.txt:87-90` `install()`s unconditionally.
- `numerics/CMakeLists.txt` registers its outputs in `SLANG_STANDARD_MODULE_FILES` and guards its install on `NOT …MONOLITHIC…`.

Likely cause: #14051 (kaizhangNV, merged 11-04) landed after #14001 (lujinwangnv, merged 11-03). Both authors are human,
not our bot. I didn't confirm the log line myself: `--log-failed` returned nothing to grep.

**Dispatched** 11-07 ~13:05Z to slang-triager on thread `ci-cmake-options-monolithic-portable-install-20261107` (511785).
It confirms the error, dedupes, and files ONE issue: no @-mentions, "Related: #14051, #14001", no fixer chain. Once it
files, record the issue number here and in index.md. Its issue_opened webhook needs NO dispatch.

**11-07 13:12Z: filed as #14400** (I checked it on GitHub: OPEN, bot-authored, `reproduced`, no assignee, no @-mentions, no "Fixes").
The triager confirmed the log line and reproduced it locally on `ae4e57957a` in about 3 min. The portable module is
also missing from `SLANG_STANDARD_MODULE_FILES`/`_TARGETS`. No duplicate; #13997 is the feature request. It is
not labelled `regression`, because the monolithic matrix entry is new since 11-03. **FILED-ONLY, no fixer chain.** A fix
needs a manual CMake Options `workflow_dispatch` to verify. ⚠️ That run is 490 jobs and fills the hosted cap, so dispatch
it only with `max-parallel` or at a quiet time.

**11-16: #13997 CLOSED by its author lujinwangnv on 11-13** ("closed as completed", after fix PR #14001 merged 11-03).
Verified via public page (API was 401 — auth outage). The pr_mention webhook asking to close arrived 11-16 with outage lag;
no action, no bot post (human-owned). The #14400 regression chain above is unaffected by #13997's closure.

**11-09: fix PR #14417 by jkwak-work** (maintainer, self-assigned on #14400; no closing keyword). CMake-only, guards the
portable install on `NOT …MONOLITHIC…` and adds the module to the shared manifest. Head `5c152066` at its first
ready_for_review event, CI 53 pass / 0 fail. Not forwarded: slang-pr-approver is paused; queued in
`data/archive/approver-pause-queue.md`. Maintainer-owned, so the bot posts nothing on #14400 or #14417.
**12-16 01:0xZ: verification dispatch blocked by a NEW packaging bug.** Triager dispatched CMake Options run 49664118298
(workflow_dispatch, master `9be4078b`, 12-15 22:32Z) to verify #14400 post-fix. It can't answer: every completed failure
across the 490-job matrix dies at the "Package Slang with CPack" step — `file INSTALL cannot find
build/generators/<Config>/bin/slang-core-module-cache` at `build/tools/cmake_install.cmake:317`, component `generators`. **Not a #14400 signal** (its steps were skipped downstream). This is the FIRST run of
`weekly-cmake-options.yml` with the CPack step, added hours earlier by #15212 (9878bdd7d0, 12-15 18:10) — a latent
install-rule bug exposed, NOT a regression. Same family as #15161 (gfx.slang/slang.slang; fixed by #15206) but a distinct
artifact — deduped clean by me. I authorized the triager to FILE it (no regression framing; anchors: jobs 152970518405,
152970491423; `generator(slang-core-module-cache)` at tools/CMakeLists.txt:119, install machinery in cmake/SlangTarget.cmake;
filed-only, no fixer). **FILED 2026-12-16 01:10Z as #15225** (live-verified: open, bot-authored, no
labels/comments, no @-mentions; `advisory:filed-only` journaled into supervisor-state.json at 01:15Z —
done by Main on the self-echo webhook; no triage dispatch). Triager's
recheck #2 (i14400-recheck-2-565a) fired 12-16 and posted the #14400 follow-up. **Triage dossier preserved** at
[triage-memos/triage-15225.md](triage-memos/triage-15225.md) (mechanism, file:line, job anchors, failed-jobs sweep,
local repro) — the starting point if a maintainer later asks for a fix.

**12-16 ~02:40Z: recheck #2 DONE (triager report, run 49664118298).** Run finished `cancelled` (491 jobs: 384 failure /
57 trivial success — configure/build/CPack skipped / 50 cancelled). All 12 MONOLITHIC=ON jobs: 11 failed at
"Package Slang with CPack" (`file INSTALL cannot find …/Release/bin/slang-core-module-cache.exe`, job 152970491423 —
the #15225 packaging bug), 1 cancelled. The monolithic install-verification steps never ran anywhere — **CI gives no
evidence on #14400 either way; local repro at master 86a4505bd still PASSes and remains the operative evidence that
#14417 fixed this.** Follow-up posted on the issue ([comment 7752299780](https://github.com/shader-slang/slang/issues/14400#issuecomment-7752299780),
PATCHed in place over the bot's own last comment), @-reminding jkwak-work to close. **Chain is Terminal-pending-close:
no further rechecks; next actor is the maintainer (close) — and separately #15225 blocks all CMake-Options install
verification on master until fixed.** supervisor-state disposition re-stamped
`advisory:maintainer-driving` at 02:45Z.

**11-09 21:53Z (sibling session):** jkwak-work opened **#14417**, "Skip loose portable ray-tracing module install in monolithic builds", which fixes #14400. It changes CMake only (+25/−4), head `5c152066`, CI 53 pass. It is queued in the approver-pause queue. A human owns the fix, so no bot fixer chain will start on it. The chain closes when #14417 merges.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
