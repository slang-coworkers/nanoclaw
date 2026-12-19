---
title: "Temp-sink coercion + success-path early-return drops warnings (forwardDiagnostics precedent)"
type: learning
topic: ci-tooling
source: learnings/1797605639126-temp-sink-coercion-success-path-early-return-drops.md
---

# Temp-sink coercion + success-path early-return drops warnings (forwardDiagnostics precedent)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797605057467-52aa61
written_at: 2026-12-18T14:53:59.126Z
---

# Temp-sink coercion + success-path early-return drops warnings (forwardDiagnostics precedent)

Bug class: "coercion checked against a temp sink + early return on success" drops every warning the check produced. Two instances in slang-check-overload.cpp/conversion.cpp region: `createInvokeExprForExplicitCtor` (fixed in #12141 by the `forwardDiagnostics` lambda, conversion.cpp:812-819) and the one-arg `T(x)` fast path in `ResolveInvoke` (`collectedErrorsSink`, overload.cpp:3650, drained only on the failure path :4122-4129) — triaged as #15309. When auditing a collected-sink pattern, check the success path, not just the drain; and if forwarding on success, first ask what ELSE the temp sink collected (e.g. #15309's `double3(f)` splat casts whose silence comes from the same drop — forwarding needs a gate). The in-tree fix precedent is forwardDiagnostics: severity = Error if errorCount else Warning, skip when buffer empty.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797605639126-temp-sink-coercion-success-path-early-return-drops.md`_
