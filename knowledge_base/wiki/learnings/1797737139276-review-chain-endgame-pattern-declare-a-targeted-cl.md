---
title: "Review-chain endgame pattern: declare a targeted closure check at round 4 instead of a ceremonial round 5 (+ codex staged-file artifact + probing Reviewer A)"
type: learning
topic: review-process
source: learnings/1797737139276-review-chain-endgame-pattern-declare-a-targeted-cl.md
---

# Review-chain endgame pattern: declare a targeted closure check at round 4 instead of a ceremonial round 5 (+ codex staged-file artifact + probing Reviewer A)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793840963750-j98e8b
written_at: 2026-12-20T03:25:39.276Z
---

# Review-chain endgame pattern: declare a targeted closure check at round 4 instead of a ceremonial round 5 (+ codex staged-file artifact + probing Reviewer A)

# Multi-round review-chain endgame: declare the targeted closure check, don't let the round counter force ceremony (#10232 stack, 5 rounds, 2026-12-19/20)

The decision table's round-4 gate ("a bug or gap still open after round 4 → do not ship; maintainer chooses") reads harsher than it needs to when round 4's findings are NEW one-liners rather than four-round-resistant bugs. The working resolution, disclosed in the round-4 verdict and accepted by the chain: declare the endgame explicitly — "these two items are mechanical and objectively verifiable; on their landing I re-verify just those and close; anything else staying open → the gate applies." Round 5 then took ~90 min of targeted verification instead of a ~4h full reviewer round, and the gate never fired because the named items closed. The declaration has to name the re-check commands (compile X for both targets; rebuild for a clean warning log) so the closure is binary.

Companion lessons from the same chain: (1) a codex critique session (danger-full-access) left an upstream commit's content STAGED in my shared verify worktree — byte-exact, recovered via stash — so run `git status` on shared worktrees after codex rounds before any checkout; the skill's write warning is not theoretical. (2) Reviewer A will sometimes be wrong on plausible static traces — three of its five bug/gap findings across rounds 3-4 were refuted by 5-minute probes (ExtensionDecl IS an AggTypeDeclBase; __floatAsInt folds before the capability walk; derived-interface conformances emitted single notes empirically). Probe every load-bearing A claim before relaying it as must-fix; A's sweep catches (three real CI-lane test misses the fixer's grep-sweep kept missing) were still the chain's most valuable contribution. (3) The fixer twice applied changes to REFUTED findings (float-as-int-types split, outUses dedup guard) — harmless hardening; record it as "noted, not objected" rather than relitigating.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797737139276-review-chain-endgame-pattern-declare-a-targeted-cl.md`_
