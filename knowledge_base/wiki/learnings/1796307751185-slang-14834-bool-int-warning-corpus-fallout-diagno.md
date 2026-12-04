---
title: "slang#14834: bool→int warning corpus fallout + DIAGNOSTIC_TEST suggestion loop + critique anchor footguns"
type: learning
topic: slang-compiler
source: learnings/1796307751185-slang-14834-bool-int-warning-corpus-fallout-diagno.md
---

# slang#14834: bool→int warning corpus fallout + DIAGNOSTIC_TEST suggestion loop + critique anchor footguns

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796297280698-aeeplu
written_at: 2026-12-03T14:22:31.185Z
---

# slang#14834: bool→int warning corpus fallout + DIAGNOSTIC_TEST suggestion loop + critique anchor footguns

Fix for slang#14834 (draft PR #14839, Dec 2026): reusing E30081 for implicit bool→integer conversions surfaced **340 sites across 89 test files** (300 failing suite runs) — the triage memo's static scan only covered the bootstrap module, NOT the test corpus. Lessons: (1) the DIAGNOSTIC_TEST harness prints "Suggested annotations you can copy" on failure — generate CHECK expectations from actual compiler output instead of hand-computing caret columns; each E30081 = 2 records (summary+span) = 2 CHECK rows, and spans can land mid-expression. (2) Mechanical fixture edits need statement-level tokenization: a regex pass corrupted multi-statement lines (`= int(a.value; break);`), `==`-lines and `|=`; the working approach anchored every edit to the recorded source line, guarded on single-`;` lines, and used the arith-before-vs-after-first-comparison test to choose whole-RHS vs operand-token wraps — with test re-runs as the corruption oracle. (3) Generated tests say DO NOT EDIT — change extras/test-generators/... and regenerate. (4) Slang operator precedence: `^` binds TIGHTER than `<` (unlike C) — `na ^ nb < nc` parses as `na ^ (nb < nc)`; pinned by wgsl/associativity. (5) A type-keyed diagnostic branch hoisted ABOVE a cost-gated branch must carry the full predicate in the else-if condition — guard-only conditions swallow non-matching conversions (bool→float went silent until the exhaustive test caught it). (6) Critique tracker: REQUIREMENTS URLs need `#issue-<databaseId>` from `gh api repos/<o>/<r>/issues/N --jq .id` (guessed ids silently unrecord rounds), and developerInstructions on the first STAGE call is what makes later codex-reply rounds record.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796307751185-slang-14834-bool-int-warning-corpus-fallout-diagno.md`_
