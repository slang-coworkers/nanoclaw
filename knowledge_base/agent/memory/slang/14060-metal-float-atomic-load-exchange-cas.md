---
type: chain
title: slang#14060 — Metal rejects Atomic<float> load/exchange/compareExchange with E55204
description: "TERMINAL 11-05: PR #14210 MERGED (37fc7aa7d), issue CLOSED. Fix: address-space-aware float-atomic gate moved into checkUnsupportedInst per jkwak-work's direction. Durable lessons: checkUnsupportedInst is skippable validation; one-shot task sessions hold first-claim PR mappings and die."
tags: [metal, atomics, float, e55204, terminal]
---

# slang#14060 — Metal `Atomic<float>` load/exchange/CAS → E55204 (TERMINAL)

**Bug.** `diagnoseFloatAtomic()` (slang-emit-metal.cpp:454) fired for every float operand,
including device-buffer atomics, before the `isTextureAccess` branch (:491/546/554). Metal 3
`atomic_float` is **device-only**, so the reporter's threadgroup guess was wrong (textures,
groupshared and half correctly keep E55204). #8117 had already removed the same check for
Add/Sub. Related-but-separate chains (do not merge): #14054 (Metal weak CAS, filed 27 s
earlier), #14026 (float min/max).

**Fix shipped (PR #14210, APPROVED by jkwak-work, MERGED 11-05 21:53Z as `37fc7aa7d`; issue
CLOSED/COMPLETED).** Human-filed 10-29, so R6 parked all public action until 11-02 21:51Z:
triage comment 6589572152 and the draft PR were timer-released on 11-02, then the triager
edited the comment in place with the PR link. Final shape after jkwak-work's design
iterations: the float-atomic, both texture-atomic and coop-matrix checks moved into
`checkUnsupportedInst` (helper `getUnsupportedFloatAtomicReason`, mirroring #14044's naming);
the `precise` warning stayed in the emitter (shared by the C++/WGSL/Metal emitters);
`slang-emit.cpp` ended identical to master. Textual conflicts with #14170 (reporter's own
PR — bot does not comment there) and #14044 were reconciled by merging master (never
force-push/rebase). PR mapping was remapped to chain session `ytzi3p` 11-05 01:23Z.

**Durable lessons from this chain:**
- **`checkUnsupportedInst` is skippable validation.** jkwak-work reversed the always-run
  attempt (r4484016682: validation may be skipped for input known to compile; "keep the
  previous implementation") — don't propose forcing it to run under
  `-minimum-slang-optimization`. Disclosed side effect he accepted: a saturating coop-matrix
  MAD then silently compiles as plain `simdgroup_multiply_accumulate`.
- **One-shot task sessions hold first-claim PR mappings and then die.** The draft PR opened
  by fixer timer `t-0e0a49` mapped #14210 to its task session; when that session closed,
  jkwak-work's 6 inline comments + ready-flip sat unread ~2 h. On the first human event
  after a task-opened PR, check `ncl sessions get <mapped sid>` for `closed` and remap to
  the chain session.
- **Master has a merge queue.** When a PR is APPROVED but BEHIND, tell the fixer not to merge
  master; merge only if the queue evicts the PR for a conflict.
- The 3 fp8-cuda `CUDA_ERROR_INVALID_PTX` failures are pre-existing on master (verified on
  base 977df1246 and 1f0b33b86 across this chain's review rounds).

**Not filed (fan-out held):** SPIR-V float CAS fails spirv-val; half/double Metal atomics.
Successor handoff to #14044's chain (11-05 21:56Z, sess uqb9b4): merge master, then move the
64-bit check into `checkUnsupportedInst` following jkwak-work's direction. The R6×PR
policy question (do PR/commit cross-references count as public action during the wait?) was
asked of the operator 10-29 and never answered; it no longer affects this chain.
