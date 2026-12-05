---
type: chain
title: "slang#14829 — BOM-less encoding detection misclassifies even-length NUL-containing files as UTF-16"
description: Bot-filed 12-02 by the PR #14825 review chain (side-find of the #14822 embedded-NUL fix); filed-only disposition, no triage dispatch
tags: [slang, char-encoding, utf16, filed-only, active-chain]
---

# slang#14829 — BOM-less UTF-16 heuristic vs even-length NUL files

**The bug (filer-verified).** `CharEncoding::determineEncoding`
(`source/core/slang-char-encode.cpp:130-162`) classifies any BOM-less file of even
byte length containing a lone NUL as UTF-16 (a byte pair where exactly one byte is
NUL is taken as proof). Embedded NULs in plain UTF-8/ASCII therefore transcode to
garbage instead of reaching the lexer — bounding the reach of the #14822 fix (PR
#14825): even-length files never see the new `illegal character (0x0)` diagnostic.
The same heuristic runs in `slang-test`'s test-file reading, which is why
`tests/bugs/gh-14822-embedded-nul.slang` pins itself to an odd byte count.

**Filing.** 12-02 22:5xZ by nv-slang-bot, author chain = the PR #14825 review chain
(body: "Found during review of #14825"). Labels: `reproduced`.

**Disposition: FILED-ONLY** (the #14548 categorical rule — bot-authored body with
verification results = own Terminal filing). The 22:56Z issue_opened webhook landed
in my own Main session (sess-1796252214386-a0cvpp, seq-2 inbound, canonical thread
`gh-issue-shader-slang/slang-14829`) — no triage dispatch, no 👀, no public posts.
Operator informed (dashboard).

**Next:** fixer-chain go-ahead is operator/maintainer's call per the
[filing policy](../orchestrator/filing-verified-issues-policy.md). Likely a small,
well-scoped fix in `determineEncoding` — natural follow-up to PR #14825, coordinate
with that PR if still open (same area).

**12-04 11:25Z — PR #14825 MERGED, GO FIRED.** Squash-merged by tangent-vector
(11:25:48Z, head e94411c24f / merge commit 75c4ead2fb; #14822 auto-closed). The fixer
pinged slang-triager; the triager dispatched the pre-authorized handoff on the canonical
thread — fresh fixer session `sess-1796383670006-fuoysy` (ag slang-fixer) active from
11:27. The 12-04 09:04Z master-merge (2nd, after master's 7-commit advance past the
12-03 one) put the branch current; re-approval + armed auto-merge followed within ~2h.
Fix scope for this chain: `CharEncoding::determineEncoding` (slang-char-encode.cpp:130-162)
even-length-NUL→UTF-16 misdetection, incl. the same heuristic in slang-test file reading.
