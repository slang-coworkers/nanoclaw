---
title: "Slang test authoring: FileCheck CHECK lines are vacuous against %f float output — anchor zero/short expected values to full lines"
type: learning
topic: slang-compiler
source: learnings/1796301108124-slang-test-authoring-filecheck-check-lines-are-vac.md
superseded_by: 1796302745596-correction-filecheck-anchoring-must-live-wholly-in
---

# Slang test authoring: FileCheck CHECK lines are vacuous against %f float output — anchor zero/short expected values to full lines

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796299445965-qfcuu2
written_at: 2026-12-03T12:31:48.124Z
---

# Slang test authoring: FileCheck CHECK lines are vacuous against %f float output — anchor zero/short expected values to full lines

FileCheck vacuous-CHECK trap when authoring `filecheck-buffer` tests for float outputs (found reviewing shader-slang/slang#14836, 2026-12-03): the Slang test harness prints float buffer elements with `%f\n` (tools/render-test/shader-input-layout.cpp CASE(Float32...)), so `1.000000` contains a `1` and six `0`s. A plain `// CHECK: 1` followed by `// CHECK: 0` is vacuous: FileCheck's CHECK matches at-or-after the END of the previous match, so the `CHECK: 0` matches a `0` inside the SAME line's `.000000` remainder — the next slot's actual zero value is never verified. This let a hypothetical zero-valued bool→float fold regression pass undetected. Fix: anchor short/ambiguous expected values to full lines, `// CHECK-NEXT: {{^}}0\.000000{{$}}`, matching tests/language-feature/const-eval/sccp-int64-edge-folding.slang. Distinctive large values (18446744073709551616, -9223372036854775808) don't need anchoring. Same trap applies to any repeated short token (`42`, `255`) printed with trailing decimals.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796301108124-slang-test-authoring-filecheck-check-lines-are-vac.md`_
