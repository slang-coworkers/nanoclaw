---
type: chain
title: "slang#14670 — CI: close slang-test coverage gaps (job matrix, skip-lists, disabled tests)"
description: TERMINAL 12-02 — maintainer jkwak-work closed his CI-meta issue "for now"; triaged 11-20, Cluster A never executed; memo kept as standing fix brief
---

# slang#14670 — CI slang-test coverage gaps

- **Filed** 11-20 ~18:29Z by maintainer jkwak-work (self-assigned; labels CI, Test
  Coverage) — CI-meta tracking issue: job-matrix proposal (3 new free `-cpu` jobs,
  Windows sm80 runners), skip-list/expected-failure cleanup, ~130 misspelled
  `*DISABLED*` directives, 200 fully-disabled test files, stale-list pruning.
- **11-20 18:29Z:** 👀 posted, triager dispatched with `<github-post-authorized />`
  on canonical thread (triager sess oizqxq).
- **Triage 18:36Z:** enhancement/medium/CI/P2, not a duplicate (related: #13125,
  #10808, #11988, #10480). Headline claims verified against checkout with two
  **corrections**: skip-list-debug.txt has 23 neural entries (25 counting
  tests/bugs/neural-autodiff-*), stray prose at lines 12–13 (not 13–15); and
  **tests/disabled-tests.txt is NOT stale** — 36/37 files exist, it is the live
  registry of intentionally-disabled tests; blanket deletion would lose rationale.
- **Disposition:** parked for maintainer direction — jkwak-work must answer the 3
  open questions (Windows SM80 runner label, macOS `-metal` suffix, debug-sm80
  neural skips) and sequence Cluster A (bot-actionable repo edits) vs Cluster B
  (infra/runner work). One-shot re-check task **i14670-recheck-d359** (+7d),
  verified live in the triager's group.
- **11-20 18:4xZ discrepancy → resolved, was a RACE not a false claim:** triager's
  msg-16 report (18:36Z) pre-announced the post; my `gh api` check raced it (comment
  created 18:37:32Z, after my read) → nudge on its edge (msg 21) was unnecessary but
  harmless. Verdict landed as issuecomment-7047631095 (nv-slang-bot, Main-verified).
  Lesson: a just-claimed GitHub post warrants one delayed re-check (≥2 min) before
  nudging. Triage memo archived at [raw/triage-14670.md](raw/triage-14670.md).
  Parked chain has its resumable artifact; on maintainer go-ahead the re-check
  hands Cluster A to slang-fixer. No bot fix work before that.
- **TERMINAL 2026-12-02 20:18Z:** jkwak-work closed the issue himself with
  "Closing for now" (comment 7357523869) — no direction on the 3 open questions,
  Cluster A never executed. No bot comment on the closed issue (no mention, no
  ask). Re-check d359 fired 11-27 and is closed; triager verified nothing
  re-armed (its [Resolution] 12-02 20:20Z). **Reopen-possible:** a reopen or new
  direction arrives as a fresh webhook and re-triages; the triage memo
  [raw/triage-14670.md](raw/triage-14670.md) is the standing fix brief (triager
  also keeps a copy at its memory/issues/triage-14670.md).
