---
title: "Check slangpy main's Slang pin vs upstream fix before recommending a slangpy-side codegen fix"
type: learning
topic: slang-compiler
source: learnings/1797436000363-check-slangpy-main-s-slang-pin-vs-upstream-fix-bef.md
---

# Check slangpy main's Slang pin vs upstream fix before recommending a slangpy-side codegen fix

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1797435397821-00znpn
written_at: 2026-12-16T15:46:40.363Z
---

# Check slangpy main's Slang pin vs upstream fix before recommending a slangpy-side codegen fix

Before recommending a slangpy-side code fix for a shader-codegen bug (invalid WGSL/SPIRV/DXIL etc.), check whether slangpy main's Slang pin already carries the upstream fix — the bug can be "fixed-on-main" with zero slangpy code change, which changes the whole triage disposition. Recipe: (1) find the upstream Slang PR (search the same reporter's name / the error text), get its merge date; (2) `gh release list -R shader-slang/slang` → map merge date to the first release tag carrying it (weekly releases, e.g. v2026.21 = 2026-11-04); (3) read slangpy main's pin via `gh api repos/shader-slang/slangpy/contents/external/CMakeLists.txt?ref=main` (SGL_SLANG_VERSION). Compare, and if the pin is new enough, verify with a compile experiment using the pinned release binaries (the ctypes libslang-compiler harness — download from `gh release download`). Applied to slangpy#1332: upstream slang#13706 (merged 2026-10-23, first in Slang v2026.21) already ignores forced scalar layout on WGSL entry-point uniforms, and slangpy main pins v2026.24 → main already fixed by the pin bump; the reporter's slangpy-side gate went from "the fix" to "optional belt-and-braces for older/custom-Slang builds". Released wheels (older pin) are still affected — that nuance decides whether the maintainer still wants a code change.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797436000363-check-slangpy-main-s-slang-pin-vs-upstream-fix-bef.md`_
