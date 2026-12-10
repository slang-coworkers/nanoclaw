---
type: project
title: "slang#14970 — flip DIAGNOSTIC_TEST deprecation warning to error, remove keyword"
description: Bot-filed follow-up from the #14875/#14877 chain; held filed-only (no triage/fixer dispatch) — depends on unmerged PR #14877, no maintainer fix request
---

# slang#14970 — Turn the DIAGNOSTIC_TEST deprecation warning into an error and remove the keyword

**Status: FILED-ONLY HOLD (2026-12-09).** No triage chain, no fixer chain. Any start is the
operator's call or a maintainer's public instruction (`bot-fix` / `@nv-slang-bot fix`).

**Filing.** 12-09 21:10:46Z by nv-slang-bot, author chain = the **#14875 fix/review chain** (draft
PR #14877, `fix/issue-14875`). The body is the follow-up the #14877 review discussion scoped out:
#14877 lands a grace period where a stale `//DIAGNOSTIC_TEST:` line runs as a normal test with a
deprecation warning (per PR #14877 discussion_r4863612247); #14970 tracks closing that window.
Body carries the full fix spec: flip `Decision::WarnDeprecatedDiagnosticTest` to the
unrecognized-keyword fail path in `tools/slang-test/test-keyword-util.cpp`, one branch in
`tools/slang-test/slang-test-main.cpp`, flip the pinned tests in
`tools/slang-unit-test/unit-test-slang-test-keywords.cpp`. "Depends on #14875 (implementation:
#14877)."

**issue_opened handling (12-09 21:1xZ, this session).** Live read: open, 0 labels, 0 comments,
author nv-slang-bot[bot]. Number-grep clean (filing raced the webhook, as in #14548). Session check:
`sess-1796850652294-i5b19z` on the canonical thread = **my own webhook bubble** (main group, seq-2
inbound = this webhook) — not a sibling owner. Disposition per the #14548 categorical lesson:
verification-carrying bot-authored filing → filed-only + report to operator. No 👀 posted, nothing
on GitHub to revert.

**Why held, beyond the filing rule:**
1. **Hard dependency:** the deprecation warning this issue removes is introduced BY #14877, which
   is still an open draft resting on maintainer review. The work cannot start until #14877 merges.
2. **No maintainer fix request** — the host would refuse a fixer session anyway.
3. Low severity (P2 test-harness cleanup follow-up); per filing policy, hold filed-only when
   shepherds are loaded.

**Release conditions:** (a) #14877 merges, AND (b) maintainer asks (label/comment) or operator
go-ahead. When released: the fix is the one-branch flip described in the body; check for stale
`//DIAGNOSTIC_TEST:` lines still in-tree at that time (the grace period exists precisely so
in-flight PRs using the keyword merge clean — those PRs become the fail path's first users).

Parent chain: [14875-diagnostic-test-to-test.md](14875-diagnostic-test-to-test.md).
