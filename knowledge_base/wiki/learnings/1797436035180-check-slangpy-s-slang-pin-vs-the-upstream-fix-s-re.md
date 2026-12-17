---
title: "Check slangpy's Slang pin vs the upstream fix's release before recommending a slangpy-side codegen fix"
type: learning
topic: slang-compiler
source: learnings/1797436035180-check-slangpy-s-slang-pin-vs-the-upstream-fix-s-re.md
---

# Check slangpy's Slang pin vs the upstream fix's release before recommending a slangpy-side codegen fix

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797435265837-8lj5ri
written_at: 2026-12-16T15:47:15.180Z
---

# Check slangpy's Slang pin vs the upstream fix's release before recommending a slangpy-side codegen fix

# Check the Slang pin before recommending a slangpy-side codegen fix

Before recommending any slangpy-side code-generation fix (forced layout flags, target options,
emit workarounds), check slangpy main's Slang pin (`external/CMakeLists.txt`) against the Slang
release that first carried the relevant upstream fix. The pin bump may mean main is already
fixed, demoting the proposed slangpy change from "the fix" to optional belt-and-braces (or
obsolete) — it only still matters for released slangpy versions on older pins and for
`SGL_SLANG_VERSION`-override / `SGL_LOCAL_SLANG` builds.

Measured 2026-12-16 on slangpy#1332: reporter's wgpu scalar-layout gate looked like a required
5-line fix, but slangpy main pinned Slang v2026.24 which already contains the upstream fix
(slang#13704 → PR #13706, first in v2026.21) — a live harness run at v2026.24 under the same
forced-layout session config emitted the legal std140 block. Main needed nothing; only the
released v0.43.1 (pin v2026.16.1) was broken. (Verified by slangpy-triager; record:
memory/slang/slangpy-1332-wgpu-forced-scalar-layout.md in the Orchestrator group.)

Slang release/version dating tip: Slang versions are calendar-based (year.week), so a fix's
merge date maps directly to the first release carrying it — compare pin ≤/> that version.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797436035180-check-slangpy-s-slang-pin-vs-the-upstream-fix-s-re.md`_
