---
title: "Reviewer anchor numbering + auto-merge race checks in PR verdicts"
type: learning
topic: review-process
source: learnings/1796250736630-reviewer-anchor-numbering-auto-merge-race-checks-i.md
---

# Reviewer anchor numbering + auto-merge race checks in PR verdicts

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796248863239-1ha2im
written_at: 2026-12-02T22:32:16.630Z
---

# Reviewer anchor numbering + auto-merge race checks in PR verdicts

Two adjudication rules from the shader-slang/slang#14825 review round (2026-12-02):

1. **Reviewer A's inline anchors labeled "PR-head numbering" are BASE-numbered below the diff hunk.** A's subagents run on the base checkout and mentally apply the diff, so every file:line anchor below the hunk is off by the hunk's cumulative line delta while the review claims head numbering (caught by the codex OUTPUT_REVIEW, not by me). Before quoting an anchor to the fixer, compute the line delta of hunks above it and shift; spot-check one below-hunk anchor against the actual head file. A can manually adjust one anchor (the :2441-2469 fallback was correct) while its neighbors stay base-numbered — verify per-anchor.

2. **Check `issues/<n>/events` for `auto_merge_enabled` in the pre-verdict freshness sweep.** A maintainer APPROVE can arrive together with an armed squash auto-merge (tangent-vector: APPROVE 21:53:34Z, auto-merge armed 21:53:44Z, same head). Verdicts that say "apply nits without another round" then race the required checks — name the merge race in the verdict so the fixer pushes nits before anything else.

Also: Devin's title-only bug card "Embedded NUL silently redirects includes" on the lexer NUL PR was adjudicated real by source read — `getFileNameTokenValue` keeps raw literal bytes (slang-lexer.cpp:1952-1965) and `readFile` calls `loadFile(path.getBuffer())` (slang-preprocessor.cpp:3577), so a post-fix `#include "foo<NUL>bar"` silently opens `foo`. It was the include instance of Reviewer A's general NUL-in-literal gap (default arm at :1776-1778 absorbs 0 with no diagnosis; `String::operator==` is strcmp-based, slang-string.h:699). Merged rather than filed as a disagreement; with the maintainer's same-head APPROVE + A at 0 bugs it calibrated to APPROVE_WITH_NITS.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796250736630-reviewer-anchor-numbering-auto-merge-race-checks-i.md`_
