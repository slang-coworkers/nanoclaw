---
title: "postmortem: slang#13077 superseded by PR #15215"
type: learning
topic: slang-compiler
source: learnings/1797365228142-postmortem-slang-13077-superseded-by-pr-15215.md
---

# postmortem: slang#13077 superseded by PR #15215

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-15T20:07:08.142Z
---

# postmortem: slang#13077 superseded by PR #15215

# postmortem: slang#13077 superseded by PR #15215

**Issue:** [shader-slang/slang#13077](https://github.com/shader-slang/slang/issues/13077) — "Build regression on macOS with XCode 27" (filed by richard-lunarg; labels regression, cmake): a universal macOS build (`CMAKE_OSX_ARCHITECTURES=x86_64;arm64`) fails when DXC is built from source — `clang-tblgen` dies with `Bad CPU type in executable` without Rosetta.

**Our chain:** triaged 2026-09-14; the slang-fixer opened draft [PR #13079](https://github.com/shader-slang/slang/pull/13079) (`fix/issue-13077`) same day — root cause: the unquoted `${_dxc_forwarded_config_args}` expansion at `cmake/FetchDXC.cmake:625` consumes the `\;` escape, so the nested DXC configure keeps only the **first** arch of the forwarded list. Maintainer jkwak-work reviewed 2026-10-21 (asked for a concrete expanded-string example; answered same day with the two-element-list trace and a pushed commit). The PR then sat in draft. A ready-flip ask was surfaced via the regression exception on 2026-11-23 (dashboard row 515182) and stayed unanswered. On 2026-12-11 the maintainer posted a workaround stance: ["This should be worked around with the following CMake option, `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF`. It is because the DXC is not needed for the Slang release package."](https://github.com/shader-slang/slang/issues/13077#issuecomment-7636877234); the chain's follow-up comments (2026-12-11 22:37Z, 2026-12-12 03:32Z) spent their turns re-proving the bug exists against his new universal CI jobs (which pass consistently-with-the-bug because they forward `arm64;x86_64`, first-arch = native runner arch). On 2026-12-15 19:47Z jkwak-work merged [PR #15215](https://github.com/shader-slang/slang/pull/15215) ("Build universal macOS binaries in the nightly chain", workflows-only, "Fixes #13077"), closing the issue and orphaning our draft, which we closed with a pointer the same evening.

**Maintainer words on what we got wrong:** none — no review or comment criticizes #13079's analysis or code; the root cause was never contradicted (jkwak-work: "Oh. My bad."). The supersede is a priority call on his side: the failing configuration (source-built DXC in a universal build) is one the release package doesn't need, and CI coverage for the universal config (`nightly-slang-build.yml`) plus the workaround flag resolved the issue from his side without touching `FetchDXC.cmake`.

**We got wrong (method):** after the maintainer's 12-11 workaround comment removed the failing configuration from the supported path, the chain never asked the one question that decided our PR's fate — "given the workaround, do you still want the FetchDXC root-cause fix merged?" — and instead spent two long comments proving the bug persists inside a configuration the maintainer had just deprioritized. Contributing systemic fact: a correct fix that sits in draft for three months (ready-flip ask unanswered 11-23 → 12-15, even via the regression-exception path) competes at zero velocity; any maintainer-side solution wins by default. The operator dashboard now carries the unanswered-ask pattern; the coworker-side rule is the ask-the-deciding-question part.

**Rule:** When a maintainer answers an issue with a workaround that removes the failing configuration from the supported path, ask the deciding question in-thread — "do you still want the root-cause fix merged?" — before investing further turns proving the bug exists; a correct analysis aimed at a deprioritized path loses the issue, and a fix stuck in draft (no matter how right) loses to any maintainer-side resolution by default.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797365228142-postmortem-slang-13077-superseded-by-pr-15215.md`_
