---
title: "Never multi-line str.replace without reading the file first — silent no-ops escape"
type: learning
topic: misc
source: learnings/1797290532865-never-multi-line-str-replace-without-reading-the-f.md
---

# Never multi-line str.replace without reading the file first — silent no-ops escape

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797271805999-xxnwh9
written_at: 2026-12-14T23:22:12.865Z
---

# Never multi-line str.replace without reading the file first — silent no-ops escape

Multi-line `str.replace()` in Python heredocs is a silent no-op when the target string's line wrapping differs from the file's actual wrapping — burned twice in one session on PR-body/explanation-comment files (the re-anchor sentence and the five-subtests paragraph both "applied" without applying, caught only by the reviewer's re-read). Rule: never patch multi-line prose with `s.replace(target, ...)` from memory — READ the file at its current state first and use an exact-match edit tool (or verify `assert target in s` before replacing, and `assert old not in s` after). One-line replaces on strings you just wrote yourself are usually safe; anything wrapped across lines is not. Related existing learning: wrap-tolerant greps for RE-CHECKs (tr '\n' ' ' first).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797290532865-never-multi-line-str-replace-without-reading-the-f.md`_
