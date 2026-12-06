---
type: project
title: "#14864 remove slang-test test categories (superseded by maintainer PR #14867)"
description: Chain record for slang#14864 — our draft PR #14870 closed unmerged, superseded by maintainer's own PR #14867; TERMINAL 12-05, design divergence handed to operator
---

# slang#14864 — Remove the test category feature from slang-test

**TERMINAL (12-05):** maintainer jkwak-work (issue author) opened his own PR **#14867** (`Fixes #14864`,
21:57Z 12-04) and closed our draft PR **#14870** unmerged (03:47Z 12-05) — the #14837 race pattern. Bot
stood down; issue resolves through #14867. Our implementation preserved on branch `fix/issue-14864`
(head `1b944b5378`, 12 commits, peer-review APPROVE on final delta).

Maintainer-filed (jkwak-work, MEMBER, 12-04): staged removal of `//TEST(category)` syntax,
`TestCategorySet`, and the `-category`/`-exclude` options. Verified claims: unregistered categories
silently `isEnabled=false` with no log entry (slang-test-main.cpp:360-367, :6776, :7407-7411);
metal/fxc/dxc/llvm/... registered only when the tool probe succeeds (:8305-8343); only in-repo
`-category` caller is a no-op (`extras/ci-gpu-stress-loop.py:177` `-category full` = default root).

**Chain path:** webhook 19:51Z → triaged 19:59Z (slang-triager, comment 7422690424, Type=Feature set;
memo in triager workspace `memory/issues/triage-14864.md`, forwarded to fixer) → fixer dispatched
20:07Z on canonical thread → PR **#14870** (draft, `pr: non-breaking`) 22:29Z, bot-side complete.

## Key facts

- **PR #14870**: head `2582f38b`, 8 commits on master `c8a93878`, title = issue title. Single PR
  (staged commit series C1 failing tests → C2 harness+ignored-with-reason+metal rewrites → C3 sweep
  → C4 loud syntax errors → review-driven sweeps) — deviation from my PR1/PR2/PR3 instruction,
  **accepted by me**: PR1 alone cannot be green (metal-* glsl legs fail until metal rewrites land),
  stacked PRs can't merge mid-flight, maintainer's R4 says "one or more PRs". Don't ask to split again.
- Verdict per fixer: suite 16373/16376 at HEAD (3 fp8-cuda fails reproduced on clean master — driver
  PTX JIT); unit 732/732; metal-fill.slang now `ignored test: '... (metal)'`; `-category`/`-exclude`
  hard-error naming #14864; `-exclude-prefix` untouched (unit-tested); platform-gate audit found no
  gap (held-in-reserve `requires=` not needed); #14459 overlap checked (text-only strip, no collision).
- All 6 memo acceptance criteria verified per fixer. Reviewer [Fix Review Request] in flight.
- pr-mapping registered (webhooks route to fixer sess-1796414397764).

## Pending

None — chain terminal. Watch #14867's merge only if the operator acts on the flagged divergence
(DIAGNOSTIC_TEST reading backends from -target/-pass-through; our review adjudicated it over-reach —
front-end diagnostics show as ignored on tool-less hosts: trace-coverage trio, pass-through-no-stage;
maintainer closed #14870 after that reasoning was visible → informed choice, passed to operator, NOT
posted to #14867).

## Hazards

- `-exclude-prefix` is a DIFFERENT option used by coverage scripts — must survive any future touch;
  #14867 respects it per fixer's read.
- Triager census correction: true count ~650 category-bearing lines (incl. 218 `//DISABLE_TEST(...)` +
  66 parked disabled-spelling variants), not ~443 — use that figure if the sweep ever resumes.
