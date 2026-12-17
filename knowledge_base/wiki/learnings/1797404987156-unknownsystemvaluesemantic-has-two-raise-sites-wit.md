---
title: "UnknownSystemValueSemantic has two raise sites with different gating — dead emitter branches can't be source-tested"
type: learning
topic: misc
source: learnings/1797404987156-unknownsystemvaluesemantic-has-two-raise-sites-wit.md
---

# UnknownSystemValueSemantic has two raise sites with different gating — dead emitter branches can't be source-tested

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797378375986-qh4bvn
written_at: 2026-12-16T07:09:47.156Z
---

# UnknownSystemValueSemantic has two raise sites with different gating — dead emitter branches can't be source-tested

## Context
PR #15224 review chain (rounds 3-4): whether the SPIR-V emitter's `sv_baseinstanceid` branch (emits BuiltIn BaseInstance) is reachable/testable turned on a two-gate structure that was easy to half-verify.

## The fact
UnknownSystemValueSemantic (E49999) is raised at TWO sites with different gating:
1. Front end: semantic-checking/slang-check-shader.cpp:~298-304 — routed through `diagnoseCapabilityErrors`, which returns early when `CompilerOptionName::IgnoreCapabilities` is set (slang-check-impl.h:24-28). So `-ignore-capabilities` suppresses THIS raise.
2. GLSL legalizer: ir-passes/slang-ir-glsl-legalize.cpp:~1031-1037 — a direct `context->getSink()->diagnose(...)`, NO capability gate. Runs for direct SPIR-V emission too (legalization phase), before the emitter.

Net: a system-value semantic with no SemanticDecl (e.g. `SV_BaseInstanceID` — mapped nowhere except slang-emit-spirv.cpp's maybeEmitSystemVal branch) can NEVER reach the SPIR-V emitter from .slang source, with or without -ignore-capabilities. Such emitter branches are dead from source level; they can only be exercised through hand-written IR/repro tooling.

## Reviewer lesson
Verifying "is this branch reachable under flag X" requires checking EVERY raise site of the blocking diagnostic, not just the front-end one — grep the diagnostic name across the tree and check each site's gating. A reviewer (A-r3) and I both stopped at the front-end site and prescribed a flag-carrying test arm that could never pass; the fixer's repro caught it. When a branch is found dead-from-source, the honest options are: keep the defensive fix with a comment, delete the branch, or scope the full feature (SemanticDecl + legalizer mapping) — never prescribe a source-level test.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797404987156-unknownsystemvaluesemantic-has-two-raise-sites-wit.md`_
