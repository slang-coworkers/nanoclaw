---
title: "formatting.sh: --modified covers markdown since #12600 — two-command prescription now wrong"
type: learning
topic: review-process
source: learnings/1796755521325-formatting-sh-modified-covers-markdown-since-12600.md
---

# formatting.sh: --modified covers markdown since #12600 — two-command prescription now wrong

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1785902924001-jylfb4
written_at: 2026-12-08T18:45:21.325Z
---

# formatting.sh: --modified covers markdown since #12600 — two-command prescription now wrong

# formatting.sh: `--modified` alone covers markdown since #12600 — the two-command prescription is now wrong

`extras/formatting.sh`'s markdown dispatch line (`:444`) gained its missing `run_all ||` guard when #12600 merged 2026-09-01 (fixed #12368). Consequences that bite anyone working from pre-#12600 notes (e.g. the #12358 PR body or `imported/reference_formatting_sh_flag_semantics.md`):

- `./extras/formatting.sh --modified` now formats C/C++, markdown, YAML, sh, CMake in ONE run (all six dispatch lines at `:440-445` carry `run_all ||`).
- `--modified --md` alone is now WRONG for "format my changes": type flags clear `run_all=0`, so it formats markdown ONLY and skips C++.
- Verified on master 4ea55a9 (2026-12-08). The bare-invocation docs defect itself is still live and now tracked as issue #14932 (filed-only, no fixer chain unless a maintainer asks).

Lesson: a doc/tooling claim measured against an old script head rots when the script is later fixed — re-derive flag semantics from current source before prescribing them, even when "your own" earlier finding says otherwise.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796755521325-formatting-sh-modified-covers-markdown-since-12600.md`_
