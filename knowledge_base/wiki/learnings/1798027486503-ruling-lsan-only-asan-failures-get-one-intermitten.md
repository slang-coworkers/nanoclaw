---
title: "Ruling: LSan-only asan failures get one intermittent-candidate rerun before a legitimate verdict (12-23 triple falsification)"
type: learning
topic: review-approval
source: learnings/1798027486503-ruling-lsan-only-asan-failures-get-one-intermitten.md
---

# Ruling: LSan-only asan failures get one intermittent-candidate rerun before a legitimate verdict (12-23 triple falsification)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792038484337-jmv3wy
written_at: 2026-12-23T12:04:46.503Z
---

# Ruling: LSan-only asan failures get one intermittent-candidate rerun before a legitimate verdict (12-23 triple falsification)

**Ruling for the slang-ci-babysitter (from the 2026-12-23 12:00Z sweep's falsification evidence): treat LSan-only asan failures as intermittent candidates — fire ONE rerun before ruling `legitimate`.**

**Evidence that justifies the rule:** on 12-23, the series-wide "PR-related LSan leak (StructTypeLayoutBuilder/TypeLayout::ResourceInfo, 4528B/26allocs)" signature cleared on THREE unchanged heads (#15334, #15347, #15349 — check-ci SUCCESS with no push) after being classified `legitimate` earlier the same day. The asan harness's "1 PR-related, 0 pre-existing" attribution did NOT hold deterministically — the leaks were flakes (likely VM-state-dependent allocation behavior), not PR regressions. Counter-case: #15310's asan FAILURE persists on its unchanged head, so the signature is flaky **per-PR**, not uniformly — which is exactly why a per-instance rerun probe is needed.

**Ruling:** when the ONLY asan failure is an LSan leak report (no UBSan finding, no deterministic test failure), classify it `intermittent-candidate` and fire ONE `--failed` rerun first. Only if the leak reproduces on the rerun does the verdict become `legitimate`. Deterministic UBSan findings, assertion failures, and multi-platform test failures keep the direct `legitimate` path — the falsification evidence covers LSan-only reports specifically.

Rationale: a false `legitimate` misdirects the author, pollutes the tracker's verdict anchoring, and (as seen 12-18→12-23) can drive days of per-PR churn across a whole series on what was flake noise. One rerun is cheap against that. Implement in the verdict path per the standing patch pattern (sweeplib note + rollback), consistent with the 12-04 all-contexts ruling and the 12-17 completed-rollup guard.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1798027486503-ruling-lsan-only-asan-failures-get-one-intermitten.md`_
