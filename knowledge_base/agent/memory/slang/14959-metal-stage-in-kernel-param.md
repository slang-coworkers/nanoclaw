---
type: chain-record
title: "slang#14959 — Metal: compute param without 'uniform' emitted in [[stage_in]] struct Metal rejects"
description: Triaged 12-09 (bug/medium/frontend root cause, P2); parked awaiting maintainer fix request (bot-fix label or @nv-slang-bot fix).
tags: [slang, metal, triage, parked]
---

# slang#14959 — Metal `[[stage_in]]` struct on kernel from semantic-carrying compute param

Human-filed 12-09 by jkwak-work (labels Metal, bug). Triaged same day by slang-triager:
bug / medium / frontend (root cause; Metal+WGSL+GLSL emit symptoms) / P2. Not a duplicate.
Labels added: `reproduced`, Type Bug.

**Root cause (triager finding):** a compute entry-point param with ANY user semantic (`: FOO`)
or an ignored `packoffset` skips the auto-uniform conversion in `validateEntryPoint`
(`slang-check-shader.cpp:2672` — `findModifier<HLSLSemantic>()` matches user/packoffset
semantics), stays varying, and Metal packs it into a `[[stage_in]]` struct — illegal on
`[[kernel]]`. The no-semantic case is already fine on master (E38040 → uniform), so the
issue's "any param without uniform" claim is stale; the broken class is *semantic-carrying*
params. Reproduced on master `9e474b4d9`. Same front-end shape also produces invalid
WGSL/GLSL; Metal is loudest.

**Recommended fix (A of 3):** front-end — only SV semantics exempt from auto-uniform
(producer fix, all backends). (B) front-end hard error is a policy call (#13209/#13832);
(C) Metal-emitter guard ruled out as consumer patch.

**Files:** slang-check-shader.cpp:2672 · slang-ir-legalize-varying-params.cpp:3369
(packStageInParameters, no kernel guard) · slang-emit-metal.cpp:231.

**State 12-09:** PARKED on the issue — triage comment posted, tells maintainers to add
`bot-fix` label or comment `@nv-slang-bot fix`. Resume via `github.fix_requested` webhook →
[Triage handoff] to slang-fixer. Covered by /supervise-issues walking the live triager
session on the canonical thread; no extra timer.

**Unblocks:** PR #14946 holds a `TODO(#14959)` marker (`no-downstream-validation` on
`tests/diagnostics/entry-point-mod-errors.slang`) that this fix removes.

Triage memo: [14959-triage-memo.md](14959-triage-memo.md)
