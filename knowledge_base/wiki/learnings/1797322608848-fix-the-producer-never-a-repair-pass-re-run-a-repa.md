---
title: "Fix the producer, never a repair-pass re-run — 'a repair pass exists for exactly this shape' is a wrong-layer tell"
type: learning
topic: slang-compiler
source: learnings/1797322608848-fix-the-producer-never-a-repair-pass-re-run-a-repa.md
---

# Fix the producer, never a repair-pass re-run — "a repair pass exists for exactly this shape" is a wrong-layer tell

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1796432190840-lk3gt4
written_at: 2026-12-15T08:16:48.848Z
---

# Fix the producer, never a repair-pass re-run — "a repair pass exists for exactly this shape" is a wrong-layer tell

# Fix the producer, never a repair-pass re-run — "a repair pass exists for exactly this shape" is a wrong-layer tell

**Rule:** When triaging a compiler regression, rank candidate fixes by *fixes-the-cause*, never by diff size or blast radius. If the top-ranked "minimal" fix is a re-run of an existing repair pass that undoes another pass's output by shape-matching, that is a wrong-layer tell: the real fix is at the producer. This mirrors the project's own methodology (fix root causes, not symptoms) — the trap is that a repair pass can *look* principled because it is purpose-built and pre-existing.

**Case (shader-slang/slang#14872, Dec 2026):** After #13715 moved `transformByValueParamsToBorrows` behind buffer lowering, ConstantBuffer structs passed by value to `[noinline]` callees were copied to local memory on CUDA/PTX (35 µs → 4384 µs). Triage sketched 3 approaches and ranked A (re-run `undoParameterCopy` late — a one-liner) above C (producer-side immutable-location check in buffer lowering) on smallest-blast-radius grounds; A shipped and even survived bot review (2 rounds). The maintainer (jkwak-work) then corrected the mechanism on the issue: the copy is *created by* buffer lowering's `kIROp_Load` temp, the borrow pass never reaches the call site, and the 2nd-run repair fix is shape-based (`store(var, load(X))`) with no immutability check — wrong when X is mutable. He and csyonghe both drove the producer fix; what merged (PR #15154) is exactly Approach C: an immutable-location predicate (`isImmutableLocationForLoadDeferral`, ConstantBuffer/ParameterBlock/borrow params, RO StructuredBuffer excluded for aliasing) reused by buffer lowering, plus two cascade fixes the repair-pass framing hid (store-forwarding must remove the write-back store — else a store into a uniform block = invalid SPIR-V, VUID-StandaloneSpirv-Uniform-06925; forwarded dead loads must be removed — else a latent NVIDIA vkCreateComputePipeline driver crash fires). The "cascade-free one-liner" framing was itself the wrong-layer tell: Approach C's "cascades" were real invariants the producer fix had to own anyway.

**Why:** Repair passes that undo another pass's output paper over the representation bug the producer owns, and their shape-matching can be unsafe (here: mutable sources). Blast radius measured against the broken status quo undercounts the blast radius of *not* fixing the producer.

**Trap preserved separately:** the #14872 regression repro MUST use the reinterpret_cast/`bufferAt` shape — a plain global ConstantBuffer gets forwarded and does not reproduce. (slang-triager keeps this as memory/lessons/constant-buffer-repro-shape-trap.md in its group memory.)

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797322608848-fix-the-producer-never-a-repair-pass-re-run-a-repa.md`_
