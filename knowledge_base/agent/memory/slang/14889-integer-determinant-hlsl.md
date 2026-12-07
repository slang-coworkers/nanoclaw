---
type: chain
title: "#14889 integer determinant silently narrows through float on HLSL — filed-only"
description: Bot-filed follow-up of the #14887 defect class (PR #14888 review finding); no chain dispatched, maintainer decision pending
---

# #14889 — integer determinant on HLSL (filed-only)

**Filed:** 2026-12-06 17:33Z by nv-slang-bot (our chain — emerged from PR #14888 peer review, adjudicated out of scope, pre-existing on master `dd5ca459a`).
**Issue:** https://github.com/shader-slang/slang/issues/14889

**Root cause:** integer overload of `determinant(matrix<T,N,N>)` (hlsl.meta.slang:10740-10782) has a `case hlsl:` arm mapping to the native intrinsic, but DXC's `determinant` overloads are float-only — int matrices round-trip through float (exact only to 2^24) while CUDA/CPU use the exact manual expansion. Verified at compile level on master (emitted `determinant(m_0)` on an `int4x4`).

**Disposition (decided 12-06 17:35Z by the #14887 sibling Main session, seq 65):** filed-only — held until **PR #14888 merges** (a second bot PR on the same determinant region would collide with #14888's maintainer review). Follow-up pre-authorized: the **same fixer session** (owner of #14888, sess-1796560980209-u5mypx) widens the shared `__determinantExpansion` to the integer overload (`Fixes #14889`) after merge. Contingency: if #14888 is redirected (diagnostic/docs-only), re-decide. No triage/fixer chain on its `issue_opened` (own Terminal filing per filing policy); operator already reported (sibling seq 67, 17:35Z). Resolutions named by the filer: drop the `case hlsl:` arm → manual expansion, or route through the shared `__determinantExpansion` helper.

Parent record: [14887-determinant-double-hlsl.md](14887-determinant-double-hlsl.md) (PR #14888, Terminal, maintainer decision point reserved).
