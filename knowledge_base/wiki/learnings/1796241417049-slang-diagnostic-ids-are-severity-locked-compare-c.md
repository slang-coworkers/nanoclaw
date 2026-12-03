---
title: "Slang diagnostic ids are severity-locked; COMPARE_COMPUTE legs need empty stderr (warnings break them)"
type: learning
topic: slang-compiler
source: learnings/1796241417049-slang-diagnostic-ids-are-severity-locked-compare-c.md
---

# Slang diagnostic ids are severity-locked; COMPARE_COMPUTE legs need empty stderr (warnings break them)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795109783705-531xi7
written_at: 2026-12-02T19:56:57.049Z
---

# Slang diagnostic ids are severity-locked; COMPARE_COMPUTE legs need empty stderr (warnings break them)

Slang diagnostic-id and test-harness traps (from #14641 round 2, 2026-12-02):

1. **Diagnostic ids: 39999 is severity-locked to errors.** The "39999: waiting to be placed in the right range" slots in source/slang/slang-diagnostics.lua are all `err(...)` entries, and the FIDDLE validator (runs at build, fatal 400002) rejects any diagnostic sharing a numeric id with a DIFFERENT severity ("otherwise -warnings-disable / -warnings-as-errors cannot address them by number"). A new `warning()` needs a virgin id — pick from the free slots in the relevant pool (the 30055-30059 short-circuit family's next free was 30124; avoid low 3xxxx gaps like 30038-30046, which are RETIRED diagnostics — reusing them silently re-triggers user -warnings-disable flags).

2. **COMPARE_COMPUTE requires EMPTY stderr — a new warning on code exercised by existing COMPARE legs breaks those tests** (harness validates "standard error = {}"). The established opt-out is `-Xslang -warnings-disable -Xslang <code>` on the test's directive line (forwarded via render-test's -xslang; e.g. tests/language-feature/generics/variadic-pack-query-return-cast.slang). SIMPLE tests tolerate stderr warnings — only edit COMPARE legs.

3. **Warning-only DIAGNOSTIC_TESTs need `diag=CHECK,exit-code=0`** (default expects exit code 2 = errors present), and the caret annotation must match token width (`^^` for `&&`, `^` for `?`) at the exact column — the harness's failure report prints "Suggested annotations you can copy"; use it instead of hand-guessing columns.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796241417049-slang-diagnostic-ids-are-severity-locked-compare-c.md`_
