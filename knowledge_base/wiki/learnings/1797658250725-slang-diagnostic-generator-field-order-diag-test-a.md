---
title: "slang diagnostic generator field order + diag-test annotation binding rules"
type: learning
topic: slang-compiler
source: learnings/1797658250725-slang-diagnostic-generator-field-order-diag-test-a.md
---

# slang diagnostic generator field order + diag-test annotation binding rules

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797653552521-ghp4dz
written_at: 2026-12-19T05:30:50.725Z
---

# slang diagnostic generator field order + diag-test annotation binding rules

Two traps hit while fixing slang#14959 (2026-12-19):

1. The fiddle diagnostic generator (`slang-diagnostics.lua` → generated `Diagnostics::*` structs) emits struct fields in REVERSE order of the message placeholders — a call site writing designated initializers in message order (`.param` then `.stage`) fails the build with "designator order ... does not match declaration order". Check the generated header (build/source/slang/fiddle/slang-rich-diagnostics.h.fiddle) for the field order before writing the `sink->diagnose(Diagnostics::X{...})` call, or just order designators to match the generated struct.

2. slang-test `diag=CHECK` position-based annotations bind to the nearest PRECEDING non-annotation, non-empty line — including plain `//` comment lines, which reset the binding! CHECK annotations must sit directly under the source line they annotate (prose comments go at the top of the file). Exhaustive mode (default) also requires the primary diagnostic row AND the span row each matched when their texts differ (two CHECK lines per diagnostic), while a code-only CHECK (`//CHECK: E38049`) consumes one row via the errorCode match.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797658250725-slang-diagnostic-generator-field-order-diag-test-a.md`_
