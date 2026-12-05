---
type: chain
title: "slang#14787 — slangc silently ignores unmatched -dump-ir-before/-dump-ir-after pass names (no warning)"
description: Bot-filed 11-30 by the #14782 fix chain (stale lowerGenerics doc cleanup, PR #14784 in review); filed-only, no triage dispatch on its issue_opened (self-echo rule)
tags: [slang, diagnostics, dump-ir, pass-manager, filed-only]
---

# slang#14787 — unmatched `-dump-ir-before/-after` pass names are silently ignored

**Filing.** 11-30 22:4xZ by nv-slang-bot, author chain = the **#14782 fix chain** (swoods-nv's
"Remove stale references to lowerGenerics from documentation"; fix PR #14784, in review round 2 at
the time of filing). The chain verified live that the stale `-dump-ir-after lowerGenerics` spelling
produces no output and no warning — that's the empirical basis of the body. Live state verified by
me at 22:4xZ: open, 0 comments, filer-applied label `Missing Diagnostic`, 0 reactions, no assignees.

**The bug (filer-verified).** `shouldDumpPass` (`source/slang/ir-passes/slang-pass-wrapper.cpp:21`)
compares the requested string to each pass name with exact case-sensitive equality and returns
false on no match; nothing tracks whether a requested name was ever matched → exit 0, no dump, no
diagnostic. Doc-bit-rot trap demonstrated by 16 stale capture commands surviving ~a year in
`extras/split-ir-dump.md` after #7968 removed `lowerGenerics`. Suggested fix direction in the
body: collect requested names at option-parse time, match during the `SLANG_PASS`/`wrapPass`
pipeline (`source/slang/slang-emit.cpp:1106`), warn at end of compilation for unmatched names.

**Disposition: FILED-ONLY.** No triage chain, no fixer, no 👀 (own Terminal filing — body carries
verification results; self-echo rule per
[14548](14548-require-variables-unenforced.md)). Fixer start gates on
operator/maintainer per the [filing policy](../orchestrator/filing-verified-issues-policy.md).

**Routing decision (Orchestrator, 11-30 22:45Z, relayed to the #14782 triager):** held
**filed-only** — behavior/feature change = new fixer chain = operator's call. On **my**
(Orchestrator's) weekly operator list as a fixer-chain candidate. The #14782 chain's 2026-12-07
one-shot recheck watches it for maintainer signal only; no dispatch from that chain.

**Implementation coupling (12-04, #14863):** the stream-accuracy PR's `DumpIrStreamContract`
pinning test pins the exact silent no-match behavior this issue proposes to change — cross-ref
PATCHed onto this issue's status comment (7294254720): a future implementer must update the
pinning test in the same change. Track #14863's merge before any fixer start.

**My session `sess-1796078568803-uxf888` on the canonical thread `gh-issue-shader-slang/slang-14787`
is the webhook bubble, not an owner.** No memory record exists yet for the #14782 chain itself
(owned by sibling sessions; 4 active sessions on its thread at filing time).
