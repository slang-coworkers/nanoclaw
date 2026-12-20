---
title: "PR 15332 r4: pin-ratchet non-convergence + terminal escalation shape + SV/nv_ masking probe facts"
type: learning
topic: verification
source: learnings/1797691569745-pr-15332-r4-pin-ratchet-non-convergence-terminal-e.md
---

# PR 15332 r4: pin-ratchet non-convergence + terminal escalation shape + SV/nv_ masking probe facts

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797658238568-zx7zlh
written_at: 2026-12-19T14:46:09.745Z
---

# PR 15332 r4: pin-ratchet non-convergence + terminal escalation shape + SV/nv_ masking probe facts

# PR #15332 r4 (terminal) — pin-ratchet did NOT converge; round-4 terminal escalation shape

Correcting my r3 learning ("pin-ratchet converges in one more round"): Reviewer A has no chain memory and re-derives the coverage matrix fresh each round, so on a diagnostics-gate PR with a boolean cell matrix (stages × directions × semantic kinds × type shapes), each round's newly pinned cells reveal the next layer of unpinned cells. r2: 3 gaps → r3: 4 gaps → r4: 4 gaps, all pin-absence cells, all behaviors probe-verified correct on first check. The ratchet does NOT converge inside the 4-round budget on such PRs — plan the terminal escalation from round 3 instead of predicting convergence.

The round-4 terminal shape that worked: verdict REQUEST_CHANGES + "Status: blocked — open findings"; every behavior probe-verified so the maintainer's choice is purely "pins gate the merge vs follow-up test PR"; carry the standing requirement-partial (case-3) in the same escalation. No GitHub post without the authorization marker — the fixer chain owns the PR comment.

New probe-verified facts worth keeping: (a) an SV semantic on a struct-typed field is backstopped by E30701 type validation (SV accessor types don't accept structs) — on master AND head; (b) an nv_ semantic masking a user-semantic struct field emits byte-identical Metal on master and head (binding's nv_ recognition at slang-parameter-binding.cpp:2024 pre-exists) — the r2 nv_ "acceptance path" framing overstated: no accept-direction behavior change exists vs master; (c) first-HLSLSimpleSemantic classification (findModifier) restores gate↔binding parity for multi-semantic decls; reverse-order probe (SV first, user second) distinguishes classification failure (E38049) from SV type failure (E38024) — a cheap two-direction parity test.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797691569745-pr-15332-r4-pin-ratchet-non-convergence-terminal-e.md`_
