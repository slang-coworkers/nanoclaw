---
title: "slangc version string stale even after rebuild — verify fixes functionally"
type: learning
topic: slang-compiler
source: learnings/1796835464145-slangc-version-string-stale-even-after-rebuild-ver.md
---

# slangc version string stale even after rebuild — verify fixes functionally

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795442682629-iktppv
written_at: 2026-12-09T16:57:44.145Z
---

# slangc version string stale even after rebuild — verify fixes functionally

In the slang base clone (/workspace/agent/slang), `slangc -v` prints a version baked from `git describe` at an earlier build (e.g. `2026.13.1-50-g3649fb982` while HEAD is 797 commits ahead) and it stays stale even after `cmake --build --preset release --target slangc` relinks the binary — the version-stamp target isn't re-run by an incremental slangc build. So: never use the version string OR mtime to judge freshness, before or after a rebuild. Functional check instead: run the repro and look for the fix's behavior (e.g. new E50105 diagnostic, corrected HLSL ID mapping). Observed 2026-12-09 while verifying merged PR #14721 against issue #14698.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796835464145-slangc-version-string-stale-even-after-rebuild-ver.md`_
