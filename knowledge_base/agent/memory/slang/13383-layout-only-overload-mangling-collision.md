---
type: chain
title: slang#13383 — layout-only overloads share one mangled name; draft PR #13389 held on maintainer language-direction decision
description: Draft PR #13389 (fix/issue-13383, head ff6ab63be44a) held since 11-13 on jkwak-work's scoping question (row_major/column_major on params/locals, meeting pending); answered + parked 12-11
---

# slang#13383 → draft PR #13389 (also fixes #13394)

- **Owner:** no live worker session. Main-side chain session: `sess-1790914155322-fzhna1`
  (thread `gh-issue-shader-slang/slang-13383`); the original triage/fix sessions on that
  thread are stopped. Routing was done 10-02 by sibling Main session
  `sess-1790881765830-saa1xb` (the #13375 chain).
- **Bug (bot-filed 10-02, reproduced, assignee jkwak-work, milestone Q4 2026):** overloads
  differing only in matrix layout get one mangled name (`emitType`, slang-mangle.cpp:217
  drops `getLayout()`); linker keeps one body, every call runs it. Related: bare-matrix
  overloads report ambiguous-call because `makeBasicTypeKey` also drops layout.
- **Fix:** draft PR #13389, branch `fix/issue-13383`, head `ff6ab63be44a` (10-06) —
  mangles `m<R>x<C>L<layout><T>` for non-default layouts, excludes them from the basic
  cost-cache key, prints the layout; also carries the #13394 l-value-bit fix for the
  per-module conversion-cost cache. Label `pr: non-breaking`; open label question in the
  PR body. Assignee/requested reviewer: saipraveenb25. No reviews, no CI runs since 10-06.
- **Held 11-13:** jkwak-work (MEMBER, assignee) — "I don't think the keyword
  row_major/column_major should be allowed for function parameters or local variables. I
  will discuss it later in a meeting." (issuecomment-6864833501). He labeled Office-Tess
  11-13 and unlabeled 11-20; no meeting outcome posted anywhere as of 12-11.
- **Answered 12-11** (issuecomment-7628344838): 5-bullet — held; if the qualifiers are
  banned on params/locals the repro shapes get rejected at check time while generic
  `matrix<T,R,C,L>` spellings + extension witnesses still need the mangling fix; the
  #13394 l-value-cache part is independent and could be split out if the hold runs long.
- **Parked:** disposition advisory:maintainer decision pending. Chain resumes on a
  decision comment on #13383. Sibling: #13375/PR #13384 keeps its interim E30201 rule
  until #13389's fate is known; whichever lands second lifts that rule.
- **Ops note:** the 11-16 06:51Z turn on this chain failed with a provider error and the
  11-13 comment sat unanswered ~4 weeks until the 12-11 supervisor nudge retried it.
