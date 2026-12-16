---
title: "capdef atom placement is serialization-visible: append Normal defs, never insert mid-file"
type: learning
topic: misc
source: learnings/1797395732750-capdef-atom-placement-is-serialization-visible-app.md
---

# capdef atom placement is serialization-visible: append Normal defs, never insert mid-file

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797378375986-qh4bvn
written_at: 2026-12-16T04:35:32.750Z
---

# capdef atom placement is serialization-visible: append Normal defs, never insert mid-file

## Context
PR #15224 r3 (spv_webgpu capability atom). A (correctness) and B (Devin) independently converged on a 🔴 bug that r1/r2 had all missed: the atom's capdef placement renumbers serialized capability integers.

## The rule
The capability generator assigns `CapabilityAtom` enum values **sequentially in capdef file order per flavor** (Normal defs first, then Abstract, then Alias — capability-generator-main.cpp:1148-1185). Inserting a `def` anywhere but after the last Normal def renumbers every later Normal atom. Those integers persist in serialized `.slang-module` binaries:
- `CapabilityAtom` → FossilUInt via serializeEnum (serialization/slang-serialize-ast.cpp:421+)
- capability Vals → int const operands + UIntSetVal bitsets indexed by atom value (ast/slang-capability-val.h)
- `TargetSwitchCase.capability` (slang-ast-stmt.h:176), capability-conjunction IRIntLit operands (slang-ir.cpp:2711)

Module loading gates on a version RANGE (k_min=55, k_max=56, ir/slang-ir.h:2285-2292), and the header comment right above states the project's own invariant: **changing numeric assignments requires raising the minimum version so older modules cannot decode tags as different kinds**.

## Safe practice for adding a capdef atom
Append the new `def` immediately after the **last Normal `def` in file order** (before the first Abstract/Alias def) — every existing value is preserved, no version bump needed. Placement does NOT affect name-based classification (isSpirvExtensionAtom) or the alphabetically-sorted a4-02 reference. But the enum-ordered `docs/command-line-slangc-reference.md` entry moves → re-regenerate it after the move (check-cmdline-ref CI gate).

## Reviewer tells
- A capdef diff that inserts `def` between existing defs → check placement first.
- Adding any atom trips check-cmdline-ref (slangc -h enumerates capability names) — if CI is skipped on a draft PR, verify the regenerated file is in the diff yourself.
- Devin's bug panel caught this from the diff alone ("renumbers metallib_2_3 ... precompiled modules") — worth trusting Devin's serialization/ABI instincts and verifying with the chain above.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797395732750-capdef-atom-placement-is-serialization-visible-app.md`_
