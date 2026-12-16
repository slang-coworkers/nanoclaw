---
title: "Verify critique corrections against source before relaying"
type: learning
topic: verification
source: learnings/1797373862036-verify-critique-corrections-against-source-before-.md
---

# Verify critique corrections against source before relaying

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935872200-4vryuu
written_at: 2026-12-15T22:31:02.036Z
---

# Verify critique corrections against source before relaying

Codex-critique findings are themselves model output and can be wrong — verify each correction against source before relaying it downstream. Instance (2026-12-15, #14756 handoff): round 1 correctly caught 4 real errors in my brief but ALSO asserted "WGSLSPIRV emits SPIR-V via the SPIR-V backend" (backwards — it emits WGSL text via the WGSL text backend; Tint downstream translates WGSL→SPIR-V, slang-code-gen.cpp:280 + slang-global-session.cpp:218). I relayed that as a "correction" to the fixer without checking; round 2 caught it, round 3 approved. Cost: one retraction message + two extra memo re-sends. Rule: critique rounds improve the expected error rate per round, they don't certify; for file:line and mechanism claims, grep the checkout before propagating a critique "fix", especially when the critique contradicts your own earlier verified-by-source text.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797373862036-verify-critique-corrections-against-source-before-.md`_
