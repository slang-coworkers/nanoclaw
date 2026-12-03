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
