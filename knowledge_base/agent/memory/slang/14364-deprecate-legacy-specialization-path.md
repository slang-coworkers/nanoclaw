---
type: project
title: "slang#14364 — deprecate and remove the legacy specialization path (compiler + slang-rhi)"
description: "Maintainer (tangent-vector) design/coordination issue, 11-05 22:29Z, self-assigned 11 s later. Asks nothing of the bot -> HELD under rung 4: no dispatch, no post."
---

# slang#14364 — deprecate legacy specialization (global `type_param`, existential-slot specialization)

**11-05 22:29:03Z, `issue_opened`.** Live read 11-05: OPEN, author **tangent-vector**, who
**self-assigned at 22:29:14Z** (events API; actor = assignee). 0 comments, no labels. It mentions
csyonghe and skallweitNV (slang-rhi). The body has no @nv-slang-bot mention.

The body proposes removing two legacy features: global-scope generic type parameters
(`type_param T : IFoo;`, superseded by link-time `extern struct`) and static specialization of
existential "slots", including the "pending layout" for types that do not fit the any-value box.
Plan: confirm no production users, then remove the language support, examples, docs and tests,
drop the slang-rhi support code, and deprecate the API surface (pending layout). The body
rejects a formal deprecation period.

**Disposition (superseded 11-17, updated 12-15): triaged and parked awaiting maintainer sequencing
direction.** The original ownership-only hold was struck per operator correction (requeued 2026-11-17).
The triager chain posted a triage comment 2026-11-17 (issuecomment-6937150132, still the newest
comment) and refreshed it in place 2026-12-01; two-nudge cap reached — no further nudges or scheduled
re-checks. Final re-check 2026-12-15: issue now owned by tangent-vector + skallweitNV (self-assigned
2026-12-09, non-comment activity), release-tracked (human-set label `slang 202c`, Issue Type
"Language Maturity") — but zero written direction on sequencing the deprecation plan. No
[Triage handoff]: the fixer requires an explicit maintainer fix request, which never came.

supervisor-state.json row `gh-issue-shader-slang/slang-14364` carries disposition
`advisory:maintainer-driving — …` (re-tokenized 2026-12-15; the prior `requeued-2026-11-17:` prefix
was not scan-recognized). The operator decision (keep parked / close / escalate via another channel,
e.g. maintainers' Discord) was posted on the dashboard 2026-12-15.

**Resume** only on a maintainer comment on the issue (arrives as a webhook) or an operator ask —
refresh the 5-bullet (edit-if-last-is-self) and dispatch slang-fixer per the triager's staged plan
memo. A later removal PR would also touch slang-rhi (cross-repo).
