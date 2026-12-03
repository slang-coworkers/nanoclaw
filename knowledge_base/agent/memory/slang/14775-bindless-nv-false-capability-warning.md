---
type: chain-record
title: "slang#14775 false spvBindlessTextureNV warning — PR #14776"
description: Chain record: capability-attribution fix in DescriptorHandle pack ctor, PR #14776 held for human review 2026-11-30; follow-up #14777 filed for unpack mirror
tags: [slang, chain, capability, descriptor-handle, core-module]
---

# slang#14775 → PR #14776 (2026-11-30)

**Chain:** issue #14775 (external, codecnotsupported; false E41012 "profile implicitly upgraded → spvBindlessTextureNV" under `-profile spirv_1_6` on `RWStructuredBuffer<float>.Handle(0)` — warning fires, no NV capability/extension in emitted SPIR-V) → triager (bug/P3, reproduced on master 8ccdd2724, labels reproduced + Bug, comment 7270238817) → fixer → draft PR #14776 (branch fix/issue-14775, label `pr: non-breaking`), head `7c9e65d3c7`, 9 commits, 10 files +255/−27. Terminal: resting on human review. Canonical thread `gh-issue-shader-slang/slang-14775`; fixer session sess-1796018513262-kn05br (pr-mapping verified).

**Root cause:** shared `DescriptorHandle.__init(uint64_t)` (hlsl.meta.slang ~29399) carried a blanket `[require(spvBindlessTextureNV, ...)]` for ALL handle kinds; the scalar-literal overload resolved buffer handles to it, so a buffer handle inherited the NV *texture* capability — doubly false since buffers use the uint2 heap-index rep (slang-ir-util.cpp ~4136) and E41012's upgrade is diagnostic-only (slang-emit-spirv.cpp ~1719 reads un-upgraded caps). Same bug class as #11874; shipped with #8534, not a regression. Codegen unaffected — warning-only.

**Fix (Approach A, per triage memo):** ctor converted to body-based with per-target-family declared requires (spirv/cuda) and a kind-conditional `__requireCapability(spvBindlessTextureNV)` guarded by `__isBindlessTextureNVEncodable<T>()` inside the `case spirv:` arm; the representation cast moved to requirement-free `__castUInt64ToDescriptorHandle`. IR and emitted SPIR-V byte-identical to master — only capability attribution moved. 5 new test files / 16 invocations pin buffer+SubpassInput silence, per-kind texture/texel-buffer retention, NV cast `OpConstant`, and glsl/hlsl/wgsl/metal E36107 gating. Suites: descriptor-handle 150/150, tests/diagnostics 1124/1124, late-capability-requirement 7/7, doc lints clean.

**Review:** r1 REQUEST_CHANGES (GLSL-exposure regression — fixed, GLSL keeps master's E36107, pinned) → r2 REQUEST_CHANGES (4 gaps + clarity: doc anchors, metal gating, SubpassInput pin, per-kind split) → r3 APPROVE_WITH_NITS, all applied. Gates PLAN_REVIEW / CODE_REVIEW / OUTPUT_REVIEW approve at final head. Declined advisory: pinning today's buggy unpack warning (would assert the false E41012 this fix removes) — owned by #14777.

**Post-report state (11-30):** master advanced 2 unrelated commits (ir-sccp, typeflow) after branch point; merge-base diff clean, no rebase needed. CI re-triggered at final head (draft gating caveat applies — see 14771 record). **Ready-flip pending → 12-07 weekly operator list** (P3, no per-PR ask). Follow-up #14777 (unpack mirror, `uint64_t(handle)`) filed by the chain, filed-only, fixer start gates on operator — see [14777 record](14777-handle-unpack-bindless-nv-warning.md). Chain parked on webhooks.

**12-02 19:25Z — master re-merge (fixer [Report]; Main-verified live).** Master merged into
fix/issue-14775 — **merge commit `95f35e9b50`** (Main-checked: PR #14776 head matches; a merge
commit, no force-push, reviewers' incremental diff preserved; no conflicts — upstream touches no
file this PR owns). Pre-push verification on the merged tree: incremental rebuild green; the
#14775 repro compiles with zero diagnostics and **byte-identical SPIR-V** vs the original master
baseline; descriptor-handle suite 150/150 (8 pre-existing ignores). CI re-dispatched — run
**46951672857** @ 95f35e9b5 (Main-checked: `waiting`). Explanation comment updated for the new head
(merge adds nothing reader-visible). **State unchanged: resting on human review; webhook routes CI
results to the fixer; ready-flip stays on the 12-07 weekly list.**
