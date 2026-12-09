---
type: chain
title: slang#14882 — invalid OpFunctionCall with Function/Private derived pointer under VariablePointers
description: Human bug (ippqw5) 12-05; #14904 verified/merged. Maintainer jkwak-work asked 12-08 for a test-only PR carrying the issue repro; slang-fixer dispatched.
tags: [spirv, variable-pointers, legalization, noinline, inout, autodiff, resolved-elsewhere]
---

# slang#14882 — SPIR-V OpFunctionCall derived-pointer invalid under spvVariablePointersKHR

**12-05, `issue_opened`.** Author **ippqw5** (external), 0 labels.

**Bug.** With `SPV_KHR_variable_pointers` enabled, passing a derived pointer
(`OpAccessChain` into `Function`/`Private` storage — local struct field, local array
element, `static` struct field) to a `[noinline]` function's `inout` parameter emits
invalid SPIR-V: `OpFunctionCall` args must be memory object declarations; the
VariablePointers capability only lifts that for `StorageBuffer`/`Workgroup`, not
`Function`/`Private`. `spirv-val` rejects; root cause named by the reporter: the
`m_needVariablePointer` fast path in `legalizeCall`
(`source/slang/ir-passes/slang-ir-spirv-legalize.cpp`) skips temp-variable legalization
for all address spaces instead of restricting to `AddressSpace::StorageBuffer` +
`AddressSpace::GroupShared`. Found via `bwd_diff` on a native CoopVec backend (#8692,
Draft PR #14879).

**Fix in flight.** PR **#14878** "Fix SPIR-V call-argument legalization for local
pointers under VariablePointers" (ippqw5, non-draft, head `fix/spirv-variable-pointers-call-arg`):
restricts the fast path to StorageBuffer/GroupShared. Same-author, opened before the
issue; the issue body itself points at it.

**Disposition (Orchestrator 12-05).** **No dispatch** — an open human PR already fixes
it. A triager would only restate the issue body (which already carries repro, root
cause, and expected behavior), and a fixer would duplicate #14878. Same pattern as
[#14286](14286-metal-compiler-windows-path.md). No bot comment or 👀 posted. Re-open
routing only if a human asks the bot on #14882/#14878, or #14878 closes unmerged.

**12-07/12-08 maintainer-requested verification.** jkwak-work asked the bot to check whether
PR **#14904** (csyonghe, non-draft, `spirv-varptr-call-arg`) resolves this issue. PR #14904
addresses the same `processCall` variable-pointer legalization path using a root-address
storage check. The first routing turn posted 👀 and TODO comment 7497446978 but stopped before
dispatch; after jkwak-work's 12-08 status ping, live TODO comment **7510963547** was posted and
`slang-triager` was dispatched on `gh-issue-shader-slang/slang-14882`. Verification-only task:
compare the diff, build PR #14904, run the exact #14882 repro with `spvVariablePointersKHR` and
SPIR-V validation, cover Function + Private storage, and edit comment 7510963547 with evidence.
No competing fix or PR modification authorized.

**12-08 17:25Z — verification complete.** `slang-triager` patched live TODO comment
**7510963547** in place. PR #14904 was already merged at 12-08 00:12Z (head `fd0ae5b8`,
merge commit `ee255bbf1`); the triager reports building the tree-identical merge commit and
running the exact #14882 command with `SLANG_RUN_SPIRV_VALIDATION=1`: exit 0, empty
diagnostics, fresh 1240-byte SPIR-V. It reports all three `increment` calls now use Function
`OpVariable` temporaries (zero direct `OpAccessChain` call operands), with `-O0` showing
Function `localPair`/`localArr` and Private `gPair` copied through Function temporaries and
written back; PR regression + groupshared tests passed 10/10 including Vulkan. Remaining gaps
posted publicly: compile + Slang-internal validation only, no runtime output-buffer check, no
full slang-test suite. Issue remains open for maintainer closure; #14878 looks superseded by
merged #14904.

**12-08 18:07Z — maintainer follow-up.** jkwak-work closed #14878 in favor of merged #14904
and asked the bot to make a new PR with the issue's repro shader as a test case. Posted live
TODO comment **7526345293** and dispatched `slang-fixer` on `gh-issue-shader-slang/slang-14882`
(MODE=fix-issue, `<github-post-authorized />`). Scope: test-only PR under `tests/`; inspect
#14904 coverage, run SPIR-V validation, and revert-drill or otherwise prove the test fails
without #14904. No production-code change authorized. Fixer progress 18:12Z: worktree `wt-slang-14882` at
origin/master `4ea55a9fe8` (contains #14904); planned test
`tests/spirv/variable-pointers-function-private-storage-call-arg.slang` with SPIR-V checks,
Vulkan runtime check 15/37/59, revert-drill, then draft PR. Live TODO 7526345293 patched with
that plan.

**12-08 18:39Z — test-only draft PR open.** `slang-fixer` opened draft PR **#14931**
(`fix/issue-14882`, head `14a8a33441d7`, authored by bot) adding
`tests/spirv/variable-pointers-function-private-storage-call-arg.slang`. The PR body and live
TODO comment 7526345293 report: two SIMPLE spirv-asm legs (`-O0`, ±`SPV_KHR_variable_pointers`)
assert Function `OpVariable` call operands; a Vulkan `COMPARE_COMPUTE` leg checks 15/37/59;
revert drill fails without #14904 with the issue's exact validation error; current-master run
is 3/3 plus `tests/spirv/` 1254/1254 under `SLANG_RUN_SPIRV_VALIDATION=1`. Explanation comment
7527063063 is on #14931. Fixer interim report 18:42Z: codex PLAN/CODE/OUTPUT critiques approved
(CODE_REVIEW independently re-ran the test, 3/3), `slang-reviewer` is dispatched, CI run
48131739466 is `waiting`.

**12-08 19:17Z — review converged, final head.** Peer review returned APPROVE_WITH_NITS
(0 bugs, 3 clarity gaps); fixer applied all applicable nits in `b74ccf1ed8` and declined only
an issue-URL comment suggestion per the no-links-in-code-comments rule. Final head
`b74ccf1ed8555b9639c106ab8a3666365aa4a2c5`, 2 commits / 1 test file (+63/−1). Repro 3/3 at
master including Vulkan on L40S under `SLANG_RUN_SPIRV_VALIDATION=1`; revert drill fails
without #14904 with the exact memory-object-declaration validation error; `tests/spirv/`
1254/1254. Explanation comment refreshed; issue TODO 7526345293 PATCHed. CI run 48138771714 is
dispatched at the final head but was still `waiting` when Main live-checked it. Chain is
review-complete bot-side, resting on CI/human review; ready-flip pending weekly list.

**12-08 18:50Z — quoted-mention no-op.** ippqw5 replied "ok" under a blockquote containing the
prior `@nv-slang-bot` ask (comment 7527515817). Verified live body; this is not a new bot
request. No GitHub reaction/comment, no coworker dispatch, no chain-state change.
