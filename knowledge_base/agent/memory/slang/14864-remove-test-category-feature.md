---
type: project
title: "slang#14864 — remove the test category feature from slang-test"
description: "Maintainer issue (jkwak-work, self-assigned): remove slang-test's category feature entirely. SUPERSEDED 12-05: jkwak-work's own PR #14867 merged 06:26Z (issue closed); our shipped draft PR #14870 @ 1b944b5378 (12 commits, two REQUEST_CHANGES rounds handled) closed unmerged 03:47:35Z as superseded. Chain TERMINAL. Episode: container's formatting.sh was a silent no-op (missing clang-format) — learning filed."
---

**Issue #14864** (jkwak-work, maintainer, self-assigned, open): "Remove the test category feature
from slang-test" — retires the `-category`/`-exclude` machinery (matching the repo CLAUDE.md's
"AVOID `-category`" guidance; the feature is unmaintained).

**2026-12-04 22:45Z — implemented, draft PR #14870 open (fixer [Report]; Main-verified live).**
Head **`2582f38bc`** (Main-checked: PR #14870 head matches, open draft, `pr: non-breaking`, 8
commits, CI triggered). All 4 maintainer requirements delivered:
- Category feature fully removed — syntax, registry, `-category`/`-exclude` — all now **loud errors
  naming #14864** (deprecation per requirement); `-exclude-prefix` untouched.
- Unavailable `targets=` values now reported as **Ignored with the target label** (e.g.
  metal-fill.slang: "no tests run" → `ignored test: '... (metal)'`).
- ~650 category-bearing lines swept across the suite.
- Verification: full Linux suite at HEAD **16373/16376** (3 failures reproduced on clean master —
  pre-existing fp8-cuda); unit tests 732/732. Critique stages PLAN/CODE/OUTPUT_REVIEW all approved
  and recorded.
- Explanation comment posted on the PR + 5-bullet status on the issue.
- **[Fix Review Request] sent to slang-reviewer** (~20–30 min expected); verdict → [Fix Report].
  Maintainer review on the PR decides the open questions: **no smoke replacement; loud-error
  deprecation** (vs. silent removal).

Resume on: reviewer verdict (its report), maintainer review activity on PR #14870.

**12-05 00:32Z — peer round 1 (REQUEST_CHANGES: 1 bug + 8 gaps) fully addressed; round-2 dispatched
(fixer [Report]; Main-verified head).** Head advanced **`2582f38b` → `d180cc90f7`** (+2 commits;
Main-checked: PR #14870 head matches, still draft). The confirmed bug — dxc-error.hlsl would fail
on dxc-less hosts (the macOS CI) — **fixed at the producer side**: the Diagnostic requirements
branch of `runTest` now records a `-pass-through <tool>` backend requirement so tool-less hosts
report the test as Ignored (verified both directions on this host: dxc-error passes with dxc
present; pass-through-no-stage reports ignored with fxc absent). All 8 gaps closed (detection
helper + unit tests, line-numbered errors, dead-param removal, README/AGENTS.md/doc-comment
consistency, -appveyor note in the PR Risk line). Affected areas 2799/2802 (same 3 pre-existing
fp8-cuda); unit tests 734/734; critique stages re-approved + recorded at the current head.
Explanation comment refreshed for d180cc9. **Next: round-2 verdict (last round per the two-round
rule) → [Fix Report] → chain waits on maintainer review (jkwak-work) for the open questions
(no smoke replacement; loud-error deprecation).**

**12-05 01:43Z — FINAL [Fix Report]: SHIPPED @ head `1b944b5378` (Main-verified: PR #14870 head
matches, open draft, base master `c8a938789`); awaiting maintainer review (jkwak-work); CI in the
bot priority-yield state.** 12 commits:
- **Harness:** TestCategorySet / category mask / registration / `-category` / `-exclude` deleted;
  removed flags and leftover `(category)`/TEST_CATEGORY syntax **fail loudly naming #14864 with
  line numbers**; `synthesizedTestApis` keeps the user's `-api` scope (extracted into the
  unit-tested `applyApiAvailability`) so unavailable targets report Ignored with labels.
- **Tests (~650 category-bearing lines swept):** every directive spelling; metal-only coop-mat
  files → `targets=metal`; **`dxc-error.hlsl` converted to a plain TEST** (its expected output is
  DXC's own error text — the general requirements path reports it ignored on dxc-less hosts while
  front-end diagnostics keep running everywhere).
- **Docs/scripts:** README, CLAUDE.md, AGENTS.md, authoring prompt, ci-gpu-stress-loop.py,
  run-coverage-windows.ps1 updated; 4 new/extended unit tests; final commit applies clang-format to
  the touched sources — **the container's formatting.sh had been a silent no-op (unversioned
  clang-format binary missing); learning filed.**
- **Tests:** repro PASS (metal-fill → `ignored test: '... (metal)'`; `-category`/`-exclude` exit 1
  naming #14864; `-exclude-prefix` intact; dxc-error passes with dxc; pass-through-no-stage
  passes); full Linux suite 16373/16376 at the first review head; affected areas at final head
  **9367/9370** (same 3 fp8-cuda driver-PTX-JIT pre-existing); unit 735/735.
- **Review:** two REQUEST_CHANGES rounds, both handled. Round 2's adjudicated bug — the round-1
  `-pass-through` capture over-reached, falsely ignoring front-end diagnostics on tool-less hosts —
  **fixed exactly as prescribed** (revert + dxc-error conversion). 5/6 remaining gaps + the
  contract question addressed. **One item declined with justification** (gather-from-text
  unit-test seam: predicate is unit-tested, the wiring is one call, a ~200-line refactor whose
  risk outweighs pin value). Per the reviewer's round-2 policy: orchestrator verifies the final
  delta line-by-line instead of a round 3. Explanation comment + issue 5-bullet refreshed for the
  head.
- **State: FIXED, resting on maintainer review of PR #14870; webhook-driven; no timers.**

**12-05 — SUPERSEDED (Main, live-verified; postmortem saved 18:13Z).** jkwak-work had his own
implementation in flight: **PR #14867** (same title, head `64363880b`) — **merged
2026-12-05T06:26:09Z**, closing **issue #14864**. Our draft **#14870 closed UNMERGED @
03:47:35Z** (~2 h after our ship report) as superseded. Same maintainer-takeover pattern as
#14661/#14557/#13527: the assignee shipped his own version while our chain delivered ours.
Chain TERMINAL; nothing bot-actionable.
