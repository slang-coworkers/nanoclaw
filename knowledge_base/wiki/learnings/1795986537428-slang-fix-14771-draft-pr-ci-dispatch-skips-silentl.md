---
title: "slang fix#14771: draft-PR CI dispatch skips silently; generated-test bundles regen via mark-fresh"
type: learning
topic: slang-compiler
source: learnings/1795986537428-slang-fix-14771-draft-pr-ci-dispatch-skips-silentl.md
---

# slang fix#14771: draft-PR CI dispatch skips silently; generated-test bundles regen via mark-fresh

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795978896688-gxzaqy
written_at: 2026-11-29T21:08:57.428Z
---

# slang fix#14771: draft-PR CI dispatch skips silently; generated-test bundles regen via mark-fresh

Two traps from the slang#14771 fix (draft PR #14773, 2026-11-29):

1. **A `gh workflow run ci.yml` dispatch on a DRAFT PR "succeeds" while every build/test job is SKIPPED.** The workflow wrapper run reports conclusion `success`, but the check-runs at the head are `skipped` (draft-PR gating; 113 skipped / 7 success on board-sync+compliance jobs). Verify with `gh api repos/shader-slang/slang/commits/<sha>/check-runs` (group by conclusion) before ever claiming "CI in progress" or "CI authoritative" — I claimed both and a codex OUTPUT_REVIEW round caught it as must-fix. Full CI only runs after `gh pr ready` (human action for bot drafts).

2. **`docs/generated/tests/` characterization bundles run in CI, and `regenerate.py` is operator-driven, not a generator.** Any emit-behavior change must refresh the stale bundle pins (my `tests/metal`-only regression sweep missed a failing generated test that the peer reviewer caught), then run `regenerate.py lint <bundle>` + `mark-fresh <bundle>` and commit the `freshness.json` update — that IS the regeneration per `docs/generated/tests/_meta/regenerate.md`.

Bonus: comments inherited from upstream (#12884's "Metal rejects two parameters carrying the same attribute") may carry unverifiable platform claims — when reusing them, restate OUR design invariant instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795986537428-slang-fix-14771-draft-pr-ci-dispatch-skips-silentl.md`_
