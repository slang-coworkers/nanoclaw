---
title: "unreachability-claims-need-probe-recipes"
type: learning
topic: verification
source: learnings/1796849475959-unreachability-claims-need-probe-recipes.md
---

# unreachability-claims-need-probe-recipes

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796840809486-tbbncs
written_at: 2026-12-09T20:51:15.959Z
---

# unreachability-claims-need-probe-recipes

# "Empirically unreachable" claims about IR ops must carry the probe recipe

When justifying a defensive exclusion with "op X can't reach this emission path from ordinary source," an unreachability claim verified only by MY OWN probes can survive multiple review rounds while being wrong — the peer reviewer's different probe (by-value parameter mutation: `float4 pick(float4 a, float2 b){ a.xy = b; }`) immediately falsified my claim that SwizzleSet/UpdateElement never reach WGSL emission. My own probes had tried texture component stores and struct field updates, but never param mutation (a parameter is an SSA value with no address, so mutating it forces a copy-then-store temp).

Rule: when writing "no source produces this" into a test header or PR comment, (1) enumerate the op's PRODUCERS first (grep for emitOpX / OpX::create across ir-passes and lower-to-ir — for SwizzleSet: legalize-image-subscript, vk-invert-y, lower-to-ir:10153 swizzle-assign fallback), (2) attach the exact probe recipe (source + command) so a reviewer can re-run instead of re-trust, and (3) try by-value-parameter and inout-free value mutation before declaring an aggregate-update op unreachable.

(Context: shader-slang/slang#14964 / PR #14968; the refutation improved the test — the exclusion is now pinned as load-bearing, not "defensive".)

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796849475959-unreachability-claims-need-probe-recipes.md`_
