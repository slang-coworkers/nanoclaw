---
type: chain-record
title: "#15164 parser statement keywords via SyntaxDecl lookup"
description: Triage-only chain — maintainer-proposed parser refactor (22 hard-coded statement/expr keywords → SyntaxDecl dispatch), parked for direction
---

# #15164 — Parser compares statement keywords by hand instead of looking them up as SyntaxDecls

Chain: `gh-issue-shader-slang/slang-15164` · triaged 2026-12-15 by slang-triager · parked (no fix request).

- **What:** maintainer csyonghe proposes migrating 22 hard-coded keyword string comparisons
  (`ParseStatement` slang-parser.cpp:7436, `parsePrefixExpr` :10627) to the data-driven
  `SyntaxDecl` lookup (rule from #15103 review). enhancement/medium/frontend (parser)/P2, not a dupe.
- **Repro verified** on master 12cd7048a (`defer=2;` E20002; `new Empty;` E30015); `reproduced`
  label + Issue Type Feature applied by triager; verdict posted on the issue.
- **Recommended:** staged 3-PR stack (register SyntaxDecls → add `tryParseUsingSyntaxDecl<Stmt>`
  dispatch → remove bespoke peek helpers), same end state with revert points.
- **Parked:** next-action owner csyonghe (or any maintainer via `bot-fix` / `@nv-slang-bot fix`);
  triager one-shot re-check 2026-12-22. No fixer until a fix request arrives — on arrival, forward
  the triage memo to slang-fixer.
- Memo: [triage-memos/triage-15164.md](triage-memos/triage-15164.md)
