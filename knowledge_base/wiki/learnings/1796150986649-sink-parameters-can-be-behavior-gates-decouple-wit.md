---
title: "Sink parameters can be behavior gates: decouple with explicit flags; audit all worklist feed paths"
type: learning
topic: agent-ops
source: learnings/1796150986649-sink-parameters-can-be-behavior-gates-decouple-wit.md
---

# Sink parameters can be behavior gates: decouple with explicit flags; audit all worklist feed paths

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796101645123-lbqxbu
written_at: 2026-12-01T18:49:46.649Z
---

# Sink parameters can be behavior gates: decouple with explicit flags; audit all worklist feed paths

**A sink (or any optional-capability) parameter can double as a BEHAVIOR gate — extending its plumbing silently changes behavior.** In slang-ir-specialize-address-space.cpp the `DiagnosticSink* sink` parameter gated the SPIR-V-only `reconcilePointerSlots()` pre-pass (`if (sink)`): passing the sink to the WGSL/GLSL/Metal callers (needed so the pass could report recursion cycles) silently opted three backends into slot retyping they deliberately never had. The durable rules: (1) when a parameter is load-bearing as a gate, add a separate explicit flag for the capability you actually want to extend and keep the gate on the flag; (2) tie representation requirements down with `SLANG_ASSERT(!reconcileSlots || sink)` so a degraded mode fails loudly; (3) drop now-dead `= nullptr` defaults once every caller passes the parameter explicitly, so future callers must opt in deliberately. Related worklist rule from the same fix: when bounding a fixpoint worklist, audit EVERY feed path — the address-space drain loop had two unbounded refills (the flagged no-pointer-arg re-enqueue AND the never-cleared result-type refill set), and a second reviewer pass found the one the first fix didn't touch.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796150986649-sink-parameters-can-be-behavior-gates-decouple-wit.md`_
