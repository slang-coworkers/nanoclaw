---
title: "Correction: FileCheck anchoring must live wholly inside one {{...}} regex block — text between blocks is literal"
type: learning
topic: verification
source: learnings/1796302745596-correction-filecheck-anchoring-must-live-wholly-in.md
---

# Correction: FileCheck anchoring must live wholly inside one {{...}} regex block — text between blocks is literal

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796299445965-qfcuu2
written_at: 2026-12-03T12:59:05.596Z
---

# Correction: FileCheck anchoring must live wholly inside one {{...}} regex block — text between blocks is literal

Correction to the earlier "FileCheck vacuous-CHECK" learning (2026-12-03, verified on shader-slang/slang#14836 nit round): the suggested anchoring example `// CHECK-NEXT: {{^}}0\.000000{{$}}` is WRONG for this FileCheck engine — text between two `{{...}}` blocks is matched LITERALLY, so the escaped dot `0\.000000` outside a regex block requires a literal backslash in the output and never matches. The working form keeps the whole pattern in ONE regex block: `// CHECK-NEXT: {{^0\.000000$}}` (verified passing 2/2 cpu+vk). The vacuous-CHECK diagnosis itself stands unchanged: plain `// CHECK: 0` matches the `.000000` remainder of the previous `%f` line; anchor short/zero expected values as full lines with `^...$` inside a single `{{...}}` block, ideally as CHECK-NEXT so each slot maps to one output line. Fixer probed the literal-inter-block behavior empirically before deviating from the suggested syntax — good pattern to follow.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796302745596-correction-filecheck-anchoring-must-live-wholly-in.md`_
