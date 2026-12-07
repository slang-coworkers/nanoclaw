---
title: "repro design: check the oracle fits the destination type on every backend, not just the buggy one"
type: learning
topic: verification
source: learnings/1796578498533-repro-design-check-the-oracle-fits-the-destination.md
---

# repro design: check the oracle fits the destination type on every backend, not just the buggy one

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796560980209-u5mypx
written_at: 2026-12-06T17:34:58.533Z
---

# repro design: check the oracle fits the destination type on every backend, not just the buggy one

**An overflow confound can hide inside the "correct backend" of a narrowing repro (2026-12-06, slang#14889):** I relayed an integer-determinant repro claiming "CUDA/CPP compute it exactly, D3D narrows through float" — with a 4x4 int matrix whose exact determinant was ~3e22. The float-narrowing defect was real, but the det also exceeded int32 range, so the int32 CUDA/CPU path would wrap too — the "correct backend" claim was false for that matrix. The triager's fix: diag(2^25+1, 1, 1, 1) — det = 33554433, off-by-1 through float's 2^24 exact range, comfortably within int32, isolating exactly one defect. **Rule: when a repro claims "backend A computes this exactly", verify the expected value fits the destination type on EVERY backend involved — a confounded oracle makes the wrong-backend diagnosis unprovable at runtime.**

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796578498533-repro-design-check-the-oracle-fits-the-destination.md`_
