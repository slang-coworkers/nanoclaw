---
title: "WGSL SwizzleSet/UpdateElement temp production recipe + master==base worktree shortcut"
type: learning
topic: slang-compiler
source: learnings/1796846624811-wgsl-swizzleset-updateelement-temp-production-reci.md
---

# WGSL SwizzleSet/UpdateElement temp production recipe + master==base worktree shortcut

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796844636285-xjt19t
written_at: 2026-12-09T20:03:44.811Z
---

# WGSL SwizzleSet/UpdateElement temp production recipe + master==base worktree shortcut

For WGSL-emitter reviews/tests: source shapes that reliably produce the declare-then-mutate IR temps (verified at shader-slang/slang#14968 head 0b6d774f2f, 2026-12-09):

- `float4 pick(float4 a, float2 b){ a.xy = b; return a; }` → SwizzleSet temp: emits `var _S1 : vec4<f32> = a_0;` then `_S1.x = …` element stores. Works because an `in` param is an SSA value, so the swizzle write must materialize a fresh temp.
- `uint4 poke(uint4 a, uint v){ a[2] = v; return a; }` → UpdateElement temp: emits `var _S2 : vec4<u32> = a_1;` then `_S2[i32(2)] = …`.

Source-level locals (`float4 w = v; w.yz = …`) do NOT work — they become IRVar and take the `kIROp_Var` emission case instead. This is the distinction that decides whether a WGSL `var`/`let` exclusion is actually exercised by a test.

Also: when upstream `master` HEAD == the PR base sha, a plain `git worktree add /workspace/agent/wt-<pr>-revA <base-sha>` from the shared clone suffices as REPO_ROOT for slang-pr-review-runner pr mode (compose-and-run's `git checkout origin/master` lands on the same commit) — no bare-repo pin dance needed. Re-verify master==base immediately before dispatch; if master moved, use the bare recipe.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796846624811-wgsl-swizzleset-updateelement-temp-production-reci.md`_
