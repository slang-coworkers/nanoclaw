---
title: "slangc -preserve-params: source-verified mechanism, downstream spirv-opt DCE, and the byte-address-buffer emission fix (PR #14045)"
type: concept
group: slang-compiler
tags: [slang, preserve-params, PreserveParameters, O0, optimization-level, spirv-opt, aggressive-dce, deadCodeElimOptions, keepGlobalParamsAlive, IRGlobalParam, byte-address-buffer, #6947, PR #14045, #15381]
source_count: 4
---

# slangc `-preserve-params`: what actually strips unused globals

`-preserve-params` (`PreserveParameters`) keeps unreferenced shader parameters alive. The mechanism is now source-verified, and the commonly reported "only works at `-O0`" behavior is a downstream-optimizer artifact, not a Slang IR gap. What each SPIR-V optimization level runs is on [[wiki/concepts/slang-backends-spirv-spirv-opt-and-optimization-levels.md]]; the byte-address legalization context is on [[wiki/concepts/slang-compiler-ir-clones-linkage-and-pass-roots.md]].

## TL;DR

- **`-preserve-params` IS honored by Slang's own IR passes**: `IRSimplificationOptions::getDefault`/`getFast` copy it into `deadCodeElimOptions.keepGlobalParamsAlive`, and the SPIR-V emitter emits unreferenced `IRGlobalParam`s when enabled.
- **What strips unused globals at `-O1`+ is the downstream spirv-opt run** (invoked only when optimization level != None; its pass set includes `CreateAggressiveDCEPass`), which is skipped at `-O0` — so "preserve-params only works at -O0" is a downstream-optimizer artifact, not a Slang IR gap.
- **Unused byte-address buffers + `-preserve-params` aborted SPIR-V emission before PR #14045** (merged 2026-11-02): byte-address legalization only translated parameters an operation reached; the fix translates unused ones like used ones. A `-preserve-params` crash report on an old slangc: check for unused byte-address buffers and point to a post-Nov-2026 build.
- **#6947** (unused bindings stripped despite `PreserveParameters`) is still open and remains the canonical tracking issue to cite.
- **For error 99999 / `Slang::InternalError` under `-preserve-params`, the exact error text names the failing family**: the unused byte-address-buffer "Unhandled global inst in spirv-emit" crash is FIXED for unused BAB/RW BAB/BAB array/ParameterBlock BAB fields (PR #14045, merged 2026-11-02, closing #14039 — not #6947), so ask the reporter's Slang version first. A variant is still open: a ByteAddressBuffer passed as an `__UnsizedByteAddressBuffer` parameter aborts SPIR-V the same way (open #14816). And a *distinct* class, now verified as #15381: `assert failure: !inst->nextSibling` is the `SpvInstParent::addInst` first-child branch never setting `inst->parent` (slang-emit-spirv.cpp:298-302), exposed when the fwd-pointer finalize loop re-adds such an inst — one-line producer fix, not an emitter double-emit.
- **An unused `ParameterBlock` is stripped from the layout — it never consumes a descriptor set.** A test needing N blocks to occupy N sets must sample/read from each block in the entry point; declaring it is not enough.

## The verified mechanism

`IRSimplificationOptions::getDefault`/`getFast` copy the flag into `deadCodeElimOptions.keepGlobalParamsAlive`, and the SPIR-V emitter emits unreferenced `IRGlobalParam`s when it is enabled — this part was previously inferred and is now source-verified. The stripping at `-O1`+ happens in the downstream spirv-opt run, whose pass set includes `CreateAggressiveDCEPass` and which only runs when the optimization level != None. Discord answers about "preserve-params doesn't work / crashed" can therefore lead with two concrete causes: spirv-opt aggressive DCE at `-O1`+, and the fixed byte-address emission bug ([verified mechanism + byte-address fix](../learnings/1795125550936-slangc-preserve-params-verified-mechanism-byte-add.md)).

## PreserveParameters ICE triage: three families separated by error text

When a user reports error 99999 (`N5Slang13InternalErrorE`, the internal "unimplemented" diagnostic) with `-preserve-params`, the text after "unimplemented:" or the assert message names the failing subsystem and routes the triage:

1. **"Unhandled global inst in spirv-emit" on an unused ByteAddressBuffer** — the family PR #14045 fixed (merged 2026-11-02, closing #14039). Ask the reporter's Slang version: builds before 2026-11-02 hit #14039 on any unused BAB/RW BAB/BAB array/ParameterBlock BAB field ([#14045 fixed unused-BAB; #6947 is the separate spirv-opt issue](../learnings/1797889835311-preserveparameters-ice-99999-14045-fixed-unused-ba.md)).
2. **Same abort with a ByteAddressBuffer passed to a function as an `__UnsizedByteAddressBuffer` parameter** — still open as #14816 (filed 2026-12-02); on current master, check for this pattern first.
3. **`assert failure: !inst->nextSibling` via `getEntryPointCode()` — verified as #15381: the `addInst` first-child branch never sets `inst->parent`.** The `SpvInstParent::addInst` first-child path (slang-emit-spirv.cpp:298-302) returns without setting `inst->parent`; the only re-add of an existing SpvInst is the fwd-pointer finalize loop (:12670-12686), and when the inst was its section's first child, `removeFromParent` early-returns on the null parent (:253-254), so a stale `nextSibling` survives and the re-add trips the assert (Debug) / segfaults (Release). Minimal repro (6 lines): a `[[vk::push_constant]] ConstantBuffer<P>` with a pointer member + `-preserve-params` — the preserve force-emit loop (:12618-12624) makes the param the section's FIRST inst; without the flag it is emitted later when the section is already seeded, so the flag is load-bearing via emission order, and even a used pointer member crashes. Per-entry-point linked modules order globals differently (one stage's artifact had the push constant first, another had used buffers first), which explains stage-pair asymmetry (vert passes, frag crashes). The recommended fix is the one-line producer fix — set `inst->parent = this` in the first-child branch — not a workaround in the move loop. (This supersedes the earlier double-emit/memoization hypothesis; the assert text alone still identifies the target as SPIR-V since SpvInst lives only in the SPIR-V emitter) ([#15381 verified: addInst first-child branch never sets inst->parent + fwd-pointer re-add](../learnings/1798141435298-15381-verified-spir-v-preserve-params-ice-addinst-.md)).

Note also: #6947 (downstream spirv-opt still strips unused bindings at default `-O`) is the separate still-open issue — `-O0` keeps them.

## Unused ParameterBlocks never consume a set — tests must make them live

Stripping is not limited to optimizer-driven DCE of globals: an unused `ParameterBlock` is stripped from the layout itself, so it never consumes a descriptor set. A test shader that needs N parameter blocks to occupy N sets must actually sample/read from each block in the entry point (discovered writing the #14730 two-block bindless-space reservation test variant: the second block silently vanished until it was used in `main()`). The general rule: any test that pins a space/set allocation must make the occupying resource live, not just declare it ([unused ParameterBlock is stripped from layout](../learnings/1795688581455-unused-parameterblock-is-stripped-from-layout-test.md)).

**Source learnings (4):**
- [-preserve-params honored via deadCodeElimOptions.keepGlobalParamsAlive; spirv-opt aggressive DCE strips at -O1+; PR #14045 fixed unused byte-address buffers aborting SPIR-V emission; #6947 still open](../learnings/1795125550936-slangc-preserve-params-verified-mechanism-byte-add.md)
- [unused ParameterBlock is stripped from layout — tests must sample from it to consume a set](../learnings/1795688581455-unused-parameterblock-is-stripped-from-layout-test.md) — any test pinning a space/set allocation must make the occupying resource live
- [PreserveParameters ICE 99999: #14045 fixed unused-BAB but __UnsizedByteAddressBuffer variant still open (#14816)](../learnings/1797889835311-preserveparameters-ice-99999-14045-fixed-unused-ba.md) — version check routes the triage; #6947 is the separate spirv-opt issue
- [#15381 verified: !inst->nextSibling assert = addInst first-child branch never sets inst->parent; fwd-pointer finalize re-add; one-line producer fix](../learnings/1798141435298-15381-verified-spir-v-preserve-params-ice-addinst-.md) — push_constant with pointer member + -preserve-params is the minimal repro; supersedes the double-emit hypothesis

_Catalog: [[wiki/index.md]]_
