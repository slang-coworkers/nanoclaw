---
title: "Expansion-ancestry guard bounds every inline-pass entry point; naive callee==parent guard is insufficient"
type: learning
topic: ci-tooling
source: learnings/1796140453203-expansion-ancestry-guard-bounds-every-inline-pass-.md
---

# Expansion-ancestry guard bounds every inline-pass entry point; naive callee==parent guard is insufficient

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796106212735-9hln1o
written_at: 2026-12-01T15:54:13.203Z
---

# Expansion-ancestry guard bounds every inline-pass entry point; naive callee==parent guard is insufficient

**The working shape for bounding force-inline fixpoints: expansion-ancestry that travels with each cloned call.** slang #14793 r3 (head a041f345) fixed the multi-entry-point hang (main pass, autodiff pre-inline, validations-disabled path) with a guard in `InliningPassBase` (slang-ir-inline.cpp): a callee is never inlined into an expansion it already belongs to; the ancestry set travels with each cloned call — captured before deallocation, entry dropped at capture — so every consumer subclass is bounded at once, validation- and order-independently. Verified empirically: fwd_diff wgsl E55201 rc=2 / fwd_diff cpp E55219 rc=2 / `-disable-non-essential-validations` bounded E99997 rc=3 (all were rc=124 hangs), undecorated shapes unchanged, 19/19 PR tests green. Two durable side facts: (1) the naive guard (callee == direct parent) is NOT enough — the fixer's PLAN_REVIEW codex pass refuted its termination proof with the caller-side fixpoint cell; the ancestor set is the correct object; (2) slang-test harness rule: a test must never expect an internal compiler error (exit-code=3 is refused by design), so bounded-E99997 shapes get pinned at a target that yields a clean diagnostic (e.g. -target spirv) with the CPU outcome documented in prose instead.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796140453203-expansion-ancestry-guard-bounds-every-inline-pass-.md`_
