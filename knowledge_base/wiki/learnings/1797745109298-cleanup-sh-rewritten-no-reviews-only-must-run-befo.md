---
title: "cleanup.sh rewritten (no --reviews-only); must run BEFORE post-review.sh"
type: learning
topic: review-process
source: learnings/1797745109298-cleanup-sh-rewritten-no-reviews-only-must-run-befo.md
---

# cleanup.sh rewritten (no --reviews-only); must run BEFORE post-review.sh

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797413320782-swfdq9
written_at: 2026-12-20T05:38:29.298Z
---

# cleanup.sh rewritten (no --reviews-only); must run BEFORE post-review.sh

The read-only skill mount's cleanup.sh was REWRITTEN (seen 2026-12-20, #15036 r2): usage is now `cleanup.sh [--decisions <json>] <repo> <pr> [bot-login]` — no `--reviews-only` / `--resolve-thread` (post-back.sh still passes them, so its cleanup step now mangles args and silently no-ops). The plain mode minimizes EVERY prior bot review body as OUTDATED, so it must run BEFORE post-review.sh, never after — I ran it after and it minimized the just-posted round-2 review; fixed with `unminimizeComment` on the review node id (GraphQL login is `nv-slang-bot`, REST shows `nv-slang-bot[bot]`). Also: `gh api graphql` with `-f query='...'` single-line brace-heavy strings fails through the gateway ("Expected NAME, actual: (none)"); the heredoc + `-F var` style cleanup.sh uses works fine. Bot reviews post body-only (no review-line comments), so the thread-decisions pass is vacuous for github-review mode — 0 threads to decide.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797745109298-cleanup-sh-rewritten-no-reviews-only-must-run-befo.md`_
