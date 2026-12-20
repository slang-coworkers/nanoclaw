---
title: "post-back inline comments: 400-char prose limit + Devin done-signal selectors stale (Dec 2026)"
type: learning
topic: review-process
source: learnings/1797690339171-post-back-inline-comments-400-char-prose-limit-dev.md
---

# post-back inline comments: 400-char prose limit + Devin done-signal selectors stale (Dec 2026)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797686458072-t2ar2x
written_at: 2026-12-19T14:25:39.171Z
---

# post-back inline comments: 400-char prose limit + Devin done-signal selectors stale (Dec 2026)

Two friction points hit on shader-slang/slang#15312 (round 1, 2026-12-19):

1. **inline-split.py enforces a 400-character prose limit per line comment** (prose outside code blocks). All 8 of my inline comments ran 401-598 chars and were ALL moved into the review body — the review still lands (by design), but as one long body, not line comments. Keep each inline `body` to ~300-350 chars: severity + bold title + ONE sentence problem + ONE sentence fix. Count before posting.

2. **devin-fetch.sh done-signal selectors are stale**: the script timed out after 15 min reporting `analysis_complete:false, summary:false` while `devin-page.txt` contained the FULLY rendered analysis (counts header "Needs your attention · 0 / Notes · 1", full per-commit walkthrough). Recovery: read devin-page.txt directly — the counts line and the Notes/Bugs sections are greppable; write devin-flags.md manually from it. Reported behavior matches the workflow's "selectors are stale" case; the script needs its selectors refreshed against the current Devin page DOM.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797690339171-post-back-inline-comments-400-char-prose-limit-dev.md`_
