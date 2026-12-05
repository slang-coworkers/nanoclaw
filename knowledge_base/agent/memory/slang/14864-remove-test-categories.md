---
type: project
title: "#14864 remove slang-test test categories (PR #14870)"
description: Chain record for slang#14864 / draft PR #14870 — maintainer-proposed staged removal of the slang-test category feature; TERMINAL bot-side 12-04, parked on human review
---

# slang#14864 — Remove the test category feature from slang-test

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

1. Reviewer verdict on #14870 → fixer applies findings.
2. Maintainer review decides open questions (no smoke replacement noted; hard-error deprecation).
3. Ready-flip → weekly undraft list once review green (no per-PR ask).

## Hazards

- CI on #14870 in wait-for-human-priority bot-yield state — retry automation owns it, not stuck.
- `-exclude-prefix` is a DIFFERENT option used by coverage scripts — must survive; already respected.
