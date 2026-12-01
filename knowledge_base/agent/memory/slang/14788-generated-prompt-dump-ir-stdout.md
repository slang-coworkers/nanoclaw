---
type: chain
title: "slang#14788 — generated ir-instructions test prompt asserts -dump-ir writes to stdout (_prompt.md:238)"
description: Bot-filed 11-30 by the #14782 fix chain (PR #14784 review round 2); third member of the stderr/stdout doc-bit-rot family (#14786, #14787); filed-only, queued as post-#14784-merge follow-up
tags: [slang, docs, generated-docs, dump-ir, stderr, filed-only]
---

# slang#14788 — generated `_prompt.md` claims `-dump-ir` writes to stdout

**Filing.** 11-30 ~23:2xZ by nv-slang-bot, author chain = the **#14782 fix chain** (PR #14784,
review round 2 at filing time). The body carries the filer's live verification: plain stdout
captures of dump commands are empty, `2>` captures work — `dumpIRForPass` routes through
`DiagnosticSinkWriter` (`ir-passes/slang-pass-wrapper.cpp:44`), i.e. stderr. This is the same
empirical basis as #14786 (CLAUDE.md + command-line reference make the same stdout claim).

**The bug (filer-verified).** `docs/generated/tests/design/cross-cutting/ir-instructions/_prompt.md:238`
asserts `-dump-ir` output lands on stdout and tells test authors to add `-o -` "so the IR is the
only thing on stdout that FileCheck sees" — backwards, so any FileCheck plumbing built on that
prompt tests the wrong stream. The file is a **generated artifact**
(`docs/generated/tests/_meta/regenerate.py`, operator-driven per `_meta/regenerate.md`): fix at the
bundle source, regenerate, then re-grep generated `_prompt.md`s for further stdout-claim survivors.

**Disposition: FILED-ONLY, queued.** No triage chain, no fixer, no 👀 (own Terminal filing —
body carries verification; self-echo rule per
[14548](14548-require-variables-unenforced.md)). The filing chain's own status comment (23:29Z)
already queues it **with #14786 as a post-merge follow-up of PR #14784** — bundle-source fix +
regeneration after #14784 merges. Cross-refs: #7776 (if `-dump-ir` ever moves to stdout the claim
flips back to correct). Third member of the stderr/stdout doc-bit-rot family:
[#14786](index.md) · [#14787](14787-dump-ir-pass-name-warning.md).

**Live state verified by me at 23:31Z:** open, labels `reproduced` + `document`, 1 comment
(the bot's own queueing status), author nv-slang-bot.

**My session `sess-1796081373449-vylsgi` on the canonical thread `gh-issue-shader-slang/slang-14788`
is the webhook bubble, not an owner.** No record exists yet for the #14782 chain itself
(sibling sessions own it; 4 active sessions on its thread at filing time).
