---
type: chain-record
title: "#15033 LSP bugs bundle (JetBrains plugin author)"
description: Multi-bug slangd report (12 items) from external contributor machinemaslo; triage dispatched 2026-12-11
tags: [slangd, lsp, triage, external-contributor]
---

# #15033 — LSP bugs I encountered while making a JetBrains plugin

- **Issue:** https://github.com/shader-slang/slang/issues/15033 (open, no labels, 0 comments at dispatch)
- **Author:** machinemaslo (external, author_association NONE) — built a JetBrains plugin with client-side workarounds for each bug; explicitly offers to work on fixes ("I can work on many of them").
- **Canonical thread:** `gh-issue-shader-slang/slang-15033`
- **2026-12-11:** `issue_opened` webhook → pre-dispatch checks clean (no memory hits, no sibling owner — the session-list hit was my own webhook bubble; live read: open, no `no-bot`, no comments). Posted 👀 (reaction id confirmed `eyes`). Dispatched to `slang-triager` on the canonical thread with `<github-post-authorized />` and full body. No maintainer fix request recorded → no fixer handoff authorized.
- **2026-12-11 (triage back, TRIAGED + PARKED):** bug/medium/language-server/P2; Issue Type set to Bug; `reproduced` NOT applied (code-confirmed file:line, no runtime LSP repro). All 12 items verified against the checkout with root causes — crispest: `_clang_format` underscore typo (auto-format.cpp:228), clang-format exit status+stderr never inspected (:279-305), if-let synthesized BlockStmt never gets closingSourceLoc (slang-parser.cpp:7861-7865 vs ast-lookup.cpp:657-662), gotoDefinition converts the target column using the *requesting* file's text (slang-language-server.cpp:1231), no didSave/didChangeWatchedFiles handlers, publishDiagnostics clear-loop empties other files' warnings (:2337-2351). Item 6 (Find Usages) = feature absent (textDocument/references unimplemented → #6335/#13216); item 9 partially checker-side. 8 of 12 are ~1-40-line focused fixes. Triage comment posted engaging the author with per-item pointers and the bot-fix path (comment id 7606241597). Parked — wakes on a maintainer fix request (`bot-fix` label / `@nv-slang-bot fix`) or author reply. [triage memo](triage-memos/triage-15033.md)

## Bundle contents (12 items)

Stale analysis: saving a never-opened header leaves stale workspace analysis. Diagnostics: workspace rebuild publishes empty diagnostic list for an open shader that still has warnings; experimental-extension warning anchored on the target expression after `__func_extension` instead of the keyword. Semantic highlighting: struct fields colored as variables; oversized token spans spill onto punctuation; a function name can be reported as a type. Definitions/usages: Find Usages misses refs inside `__init` bodies; Go to Declaration fails inside `if (let ...)` bodies; definition columns computed with the calling file's text (shifts across imports, still in 2026.23.1). Hover: `fwd_diff`/`bwd_diff` show empty `() -> void`; Doxygen leading-`*` margins leak into Markdown. Clang-Format: looks for `_clang_format` instead of `_clang-format`; formatter exit status/stderr discarded, invalid config returns empty edit list.

Author's plugin-side workarounds (may inform fixes): literal include-path watches + shared fresh snapshot; hold previous diagnostics during recheck; token/declaration cross-check for field colors; clip oversized tokens to the identifier; declaration-specific `slangc` warnings on a temp snapshot to resolve binding; signature-help on the outer call for autodiff; strip Doxygen `*` margins; search parents for `.clang-format`/`_clang-format`; validate config via `clang-format --dump-config`.
