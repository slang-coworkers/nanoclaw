---
type: chain
title: "#14889 integer determinant silently narrows through float on HLSL — recovered active chain"
description: Bot-filed follow-up of the #14887 defect class. RECOVERED 12-08 after jkwak-work directed changing existing draft PR #14888 to use default/manual expansion for HLSL integer matrices; approach A handed to fixer (remove only integer HLSL arm, preserve double fix, cover both issues). PR @ 4ed34cdb. 05:39Z INFRA-BLOCKED after three consecutive generic fixer failures (04:18/05:21/05:38); no diff/tests, no more retries. Operator recovery escalated (msg 95473); one-shot i14889-fixer-recovery-cc9f at 06:30Z. Supplemental -O0/mangled-FileCheck trap delivered (msg 95007).
---

# #14889 — integer determinant on HLSL (filed-only)

**Filed:** 2026-12-06 17:33Z by nv-slang-bot (our chain — emerged from PR #14888 peer review, adjudicated out of scope, pre-existing on master `dd5ca459a`).
**Issue:** https://github.com/shader-slang/slang/issues/14889

**Root cause:** integer overload of `determinant(matrix<T,N,N>)` (hlsl.meta.slang:10740-10782) has a `case hlsl:` arm mapping to the native intrinsic, but DXC's `determinant` overloads are float-only — int matrices round-trip through float (exact only to 2^24) while CUDA/CPU use the exact manual expansion. Verified at compile level on master (emitted `determinant(m_0)` on an `int4x4`).

**Disposition (decided 12-06 17:35Z by the #14887 sibling Main session, seq 65):** filed-only — held until **PR #14888 merges** (a second bot PR on the same determinant region would collide with #14888's maintainer review). Follow-up pre-authorized: the **same fixer session** (owner of #14888, sess-1796560980209-u5mypx) widens the shared `__determinantExpansion` to the integer overload (`Fixes #14889`) after merge. Contingency: if #14888 is redirected (diagnostic/docs-only), re-decide. No triage/fixer chain on its `issue_opened` (own Terminal filing per filing policy); operator already reported (sibling seq 67, 17:35Z). Resolutions named by the filer: drop the `case hlsl:` arm → manual expansion, or route through the shared `__determinantExpansion` helper.

Parent record: [14887-determinant-double-hlsl.md](14887-determinant-double-hlsl.md) (PR #14888, Terminal, maintainer decision point reserved).

**2026-12-08 01:41–02:38Z — RECOVERED ACTIVE; maintainer direction supersedes the park (triager [Triage]/[Report]; Main-verified live).**
jkwak-work's [direction](https://github.com/shader-slang/slang/issues/14889#issuecomment-7490926721):
**change existing draft PR #14888** so HLSL integer matrices use the default/manual implementation.
This supersedes the 12-06 "wait until #14888 merges, then widen the shared helper" plan — no
standalone PR. Triager acknowledged on the issue
([7503628947](https://github.com/shader-slang/slang/issues/14889#issuecomment-7503628947),
nv-slang-bot 02:34:41Z, verified) and handed the fixer a source-grounded memo on canonical thread
`gh-issue-shader-slang/slang-14889` (fixer `sess-1796696635986-or9bso`, handoff seq 4 at 02:24Z).

- **Existing artifact (Main-verified):** PR **#14888** @ **`4ed34cdb0`**, open draft,
  mergeable_state `behind` (four commits behind at recovery), no review findings or competing PR.
  Its double-precision changes are to be preserved.
- **Approach A (maintainer-directed):** delete only the integer overload's
  `case hlsl: __intrinsic_asm "determinant";` (master hlsl.meta.slang:10747), so HLSL reaches the
  existing `default:` N=1..4 manual expansion. Do not change the separate floating-point overload
  or autodiff. Approach B (widen the shared floating helper to arithmetic types) is optional
  consolidation, larger blast radius; C (standalone PR) rejected.
- **Coverage:** new `tests/hlsl-intrinsic/determinant-integer.slang`; HLSL emission arithmetic
  anchors + native-absence check, downstream DXC where available, CPU exact oracle
  `int4x4 diag(33554433,1,1,1)` → **33554433** (=2^25+1, no int32-overflow confound); retain
  `determinant-double.slang` native float control; existing integer-matrix/autodiff suites.
- **PR metadata:** update title/body for both #14887 and #14889, add `Fixes #14889` without
  dropping `Fixes #14887`; refresh explanation comment after push. Branch update onto current
  master is routine; implementation + focused tests are pending, ETA triager ~30–60 min plus CI.
- **Supplemental test trap relayed by Main (msg 95007, delivered fixer seq 8):** from PR #14888's
  own review — slang-test inserts implicit `-O0`, and generic `CHECK-NOT: determinant(` does not
  reject out-of-line mangled `determinant_0(`. Do not use that pattern or assumed inline body as
  proof; inspect the actual emitted spelling, and rely on expanded-arithmetic anchors + the exact
  CPU oracle. Shared recall also notes GLSL-source `determinant(dmat)` is double-capable whereas
  HLSL/DXC and SPIR-V `Determinant` are float-only — audit target arms independently.
- **State: fixer implementing on the existing branch; triager pending to forward
  [Triage Resolution] after [Fix Report].** A separate 02:44Z critique-gate notification to the
  fixer reports critic 429s (missing PLAN/CODE/OUTPUT stages); no fixer escalation report yet —
  handle on its outcome, no duplicate alert from Main now.

**04:27Z — attempt-1 runtime failure; one recovery resume in flight (triager [Report], Main-verified).**
Fixer turn ended with the generic NanoClaw failure at 04:18Z; PR #14888 remains `4ed34cdb0` with no
visible integer diff/test report. Triager sent a same-thread recovery resume at 04:24Z (fixer seq 10)
and refreshed the issue status comment 7503628947 at 04:25:46Z. Scope/approach A unchanged; preserve
local work and the existing PR. Next required artifact is [Fix Report] or a concrete blocker with
worktree/log details; a second runtime failure will be escalated as blocked rather than silently
retried. No additional Main nudge — the owner already resumed it.

**05:39Z — INFRA-BLOCKED after three consecutive fixer failures; operator recovery escalated.**
Fixer returned the generic NanoClaw error at 04:18, 05:21 and 05:38Z (messages 6/12/18; latest seq 15
verified). No integer diff/test report; PR #14888 still `4ed34cdb0`. Triager sent no further retry,
refreshed issue comment 7503628947 at 05:39:13Z to blocked-on-automation-infrastructure, and armed
one-shot recovery re-check **`i14889-fixer-recovery-cc9f` for 06:30Z** (task session
`sess-1796707859189-x83dda` verified). Parent also emitted a generic failure at 04:50Z. Main sent the
operator-dashboard recovery ask (**msg 95473**, dedupe-checked): inspect runtime logs and restore the
worker; no replacement chain, preserve PR/local work, no maintainer decision needed. Chain is parked
on operator infrastructure recovery plus the one-shot re-check.
