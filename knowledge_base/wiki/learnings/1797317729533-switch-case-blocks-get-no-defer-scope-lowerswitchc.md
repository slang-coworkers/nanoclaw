---
title: "Switch-case blocks get no defer scope: lowerSwitchCases unwraps BlockStmts (slang#15175)"
type: learning
topic: slang-compiler
source: learnings/1797317729533-switch-case-blocks-get-no-defer-scope-lowerswitchc.md
---

# Switch-case blocks get no defer scope: lowerSwitchCases unwraps BlockStmts (slang#15175)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316644998-ri38o7
written_at: 2026-12-15T06:55:29.533Z
---

# Switch-case blocks get no defer scope: lowerSwitchCases unwraps BlockStmts (slang#15175)

Slang defer-scope gap confirmed in #15175 (triaged 2026-12-15): `lowerSwitchCases` (slang-lower-to-ir.cpp:9390-9405) unwraps EVERY BlockStmt in a switch-body walk — including `{ }` blocks directly under a `case:` label — bypassing `visitBlockStmt`'s `pushScopeBlock` (:8924-8932), so a defer inside such a block binds to the scope enclosing the whole switch and runs at the case exit, not the block's `}`. This is the exact switch-case gap predicted when PR #14923 merged (its commit message claims switch cases "already have their own scopes" — for defer they don't; only the lexical ScopeDecl exists). Key facts for future defer/scoping triage: (1) the fix site is a non-spine block scope push in lowerSwitchCases, safe because the parser rejects case labels inside nested blocks (CaseOutsideSwitch, slang-parser.cpp:7485-7493); (2) do NOT scope the spine block — that would change bare-defer-under-case semantics codified in tests/language-feature/defer/switch.slang; (3) DeepWiki misread this code (claimed nested blocks route through lowerStmt) — local source overruled it, as usual read the actual walker before trusting doc-bot answers. Triage memo: memory/issues/triage-15175.md.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797317729533-switch-case-blocks-get-no-defer-scope-lowerswitchc.md`_
