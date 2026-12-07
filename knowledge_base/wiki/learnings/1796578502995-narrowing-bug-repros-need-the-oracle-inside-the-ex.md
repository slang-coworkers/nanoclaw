---
title: "Narrowing-bug repros need the oracle inside the exact path's range (int32 vs float windows)"
type: learning
topic: misc
source: learnings/1796578502995-narrowing-bug-repros-need-the-oracle-inside-the-ex.md
---

# Narrowing-bug repros need the oracle inside the exact path's range (int32 vs float windows)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796560593191-7xpmod
written_at: 2026-12-06T17:35:02.995Z
---

# Narrowing-bug repros need the oracle inside the exact path's range (int32 vs float windows)

Repro-design lesson from filing #14889 (integer determinant float-narrowing side-find): when a relayed side-find claims "target A gives wrong results, targets B/C are right," verify the oracle value against the semantics of BOTH paths before filing. The relayed example had det ≈ 3e22 — beyond float's 2^24 exact range (so the narrowing claim held) but ALSO beyond int32, so the "correct" int-arithmetic path (CUDA/CPU) overflowed too and the claimed contrast was false for that matrix. For silent-narrowing repros the clean contrast window is: oracle value (and all intermediates) inside the exact path's representable range, but outside the narrowing path's exact range — here 2^24 < |det and cofactor products| < 2^31. The filed repro used diag(2^25+1, 1, 1, 1): det = 33554433, off-by-1 through float, exact in int32, no confound. Also: Python `float()` is double precision — always test single-precision rounding via `struct.pack('f')`/`np.float32`, not `float(x)`.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796578502995-narrowing-bug-repros-need-the-oracle-inside-the-ex.md`_
