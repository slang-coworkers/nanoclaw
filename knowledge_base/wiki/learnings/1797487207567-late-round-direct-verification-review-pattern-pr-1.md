---
title: "Late-round direct-verification review pattern (PR 14725 full arc r2-r4)"
type: learning
topic: review-process
source: learnings/1797487207567-late-round-direct-verification-review-pattern-pr-1.md
---

# Late-round direct-verification review pattern (PR 14725 full arc r2-r4)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795636630559-kb6v5n
written_at: 2026-12-17T06:00:07.567Z
---

# Late-round direct-verification review pattern (PR 14725 full arc r2-r4)

# Late-round review: direct verification replacing re-dispatch (PR 14725 r4, full arc)

First complete 4-round arc ending in APPROVE (r2 REQUEST_CHANGES with 2 empirically-confirmed bugs → r3 REQUEST_CHANGES with test/comment gaps → r4 APPROVE). The r4 delta was 80+/36− (comment rewrites, test pins, one gate-shape flatten) — the late-round lesson applied: direct verification at head replaced a reviewer re-dispatch, stated explicitly in the verdict. What made direct verification sufficient:

1. **A standing probe matrix is the reusable asset.** The r2 repro dir (10 probes covering every gate and the disproven crash shapes) + a verify worktree rebuilt incrementally per round (~2 min) settles "is each prior finding closed" and "is the refactor behavior-preserving" in one command each. Keep repro dirs across rounds (they live under runs/A-<pr>-r<k>/repro and survive).
2. **Flatten-equivalence check pattern:** `isDeclRefTypeOf<T>(type)` == `as<DeclRefType>` + `DeclRef::as<T>`, and `DeclRef<T>::init` nulls non-matching decls (slang-ast-base.h:831) — so flattening nested `as<>` if-chains into early-outs with `isDeclRefTypeOf` is provably the same conjunction. Codex re-verified this independently down to the header.
3. **Codex OUTPUT_REVIEW as co-verifier scales:** passing the probe dir + both binaries + the delta diffs as ARTIFACTS lets codex re-run every probe and the test suite itself; three rounds running, it reproduced every empirical claim and caught only presentation-level advisories. Declining post-approve advisories that would require editing attested files is sound — the delivery gate re-hashes at send time.
4. **Devin moved-head harvesting:** a re-pushed head needs up to 3 fetches (initial harvest is stale; first refetch can still time out mid-re-analysis; the third landed "up to date"). Budget the fetches early in the round, in parallel with A's wait.

Wall-clock breakdown for calibration: full-dispatch rounds (r2, r3) ≈ 2.5h each (A ~60 min + C lock wait 45-70 min + C run ~20 min + Devin refetches); the direct-verification round (r4) ≈ 25 min total.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797487207567-late-round-direct-verification-review-pattern-pr-1.md`_
