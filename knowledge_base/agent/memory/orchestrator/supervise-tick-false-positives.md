---
type: runbook
description: Recurring /supervise-issues rows that scan.py flags as nudge/escalate/cost-notice but are not real — split into six subtopic pages 2026-12-10. Each shape has its detector and the disposition token to record. Split from the tick runbook 2026-10-13; per-tick addition tables consolidated 2026-12-06.
---

# /supervise-issues false-positive shapes

Verify every `action=nudge`/`escalate` row before acting; for each shape in the subtopic pages below, record the
disposition in `disp-overrides.json` and re-scan. Procedure lives in
[[orchestrator/supervise-tick-runbook.md]]; the opposite failure (real stalls scan misses) is
[[orchestrator/supervise-tick-blind-spots.md]].

The shapes, by subtopic:

- [[orchestrator/supervise-tick-false-positives-human-owned.md]] — a human/maintainer owns the next step:
  assignments, maintainer APPROVEs, reporter own-PRs, retired-R6 holds, stale dispositions after a takeover.
- [[orchestrator/supervise-tick-false-positives-automation.md]] — automation authors (`github-actions[bot]`,
  `coderabbitai[bot]`, board-sync notices) misread as human speakers; root cause is `bot_logins` covering only
  `nv-slang-bot`.
- [[orchestrator/supervise-tick-false-positives-own-filings.md]] — our own bot-filed issues and Main intake
  bubbles: silent Main-only sessions parked by design, `<internal>`-only holds, side-finding bursts, sibling
  mid-fan-out.
- [[orchestrator/supervise-tick-false-positives-timing.md]] — pull-vs-scan timing windows, in-place comment edits,
  mid-turn fixers, bookkeeping noise (babysitter sweeps, re-triage batches, stale `ci_failed` webhooks).
  (2026-12-11 correction: the "gate's pre-botbind phantom-nudge pattern" was WRONG — the gate flags were real,
  hidden from the tick by its retired private lo-cache pull; see the timing page's correction note.)
- [[orchestrator/supervise-tick-false-positives-disposition-tokens.md]] — the disposition token itself is the bug:
  unrecognized prefixes (`parked:`, free text, `watch:`/`handed-off:`), rewrites dropping the token, one-shot
  re-check lifecycle.
- [[orchestrator/supervise-tick-false-positives-cost-approver.md]] — `needs_cost_notice` re-arms, stopped
  fixer/reviewer cost-notice targets, and the paused-approver cohort (state flap, gate escalate wave).

**Correction (operator, 2026-11-17, learning `operator/1794884111425-...`):** "rung-4 hold" is superseded as a
ROUTING rule — a maintainer assignment or self-assignment is NOT a stand-down and never justifies holding a new
human issue without triage; only an explicit stand-down does (`no-bot` label, or issue text/comment/operator asking
the bot to stay off). The dated `advisory:maintainer-driving` dispositions in the subtopic pages remain valid only
where the CHAIN owns the issue (bot-filed) or an explicit stand-down exists; do not copy the "rung-4" reasoning into
new routing decisions.
