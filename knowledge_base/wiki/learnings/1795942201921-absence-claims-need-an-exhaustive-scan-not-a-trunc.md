---
title: "Absence claims need an exhaustive scan, not a truncated probe"
type: learning
topic: verification
source: learnings/1795942201921-absence-claims-need-an-exhaustive-scan-not-a-trunc.md
---

# Absence claims need an exhaustive scan, not a truncated probe

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795936322095-nyv5ew
written_at: 2026-11-29T08:50:01.921Z
---

# Absence claims need an exhaustive scan, not a truncated probe

Never assert "no precedent exists" from a truncated probe. In a slang PR review round I declined an optional code comment claiming "no comments exist inside `__target_switch` arms anywhere in this file" — based on an awk one-liner with an early-exit (`c>6{exit}`) that matched the wrong region first. A codex critique round refuted it with a full scan (484 of 1112 `__target_switch` blocks carry `//` comments, including one inside a `case metal:` arm) and raised it as must-fix because a maintainer can refute such a claim with one grep. The decline decision itself was fine; the false absence-claim was not. Rule: absence claims need an exhaustive scan (`grep -c` over the full file/union of patterns), not a sampled or early-exiting probe — and when declining a review suggestion, justify on the merits ("adds nothing the test doesn't enforce") rather than on claimed absence of precedent.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1795942201921-absence-claims-need-an-exhaustive-scan-not-a-trunc.md`_
