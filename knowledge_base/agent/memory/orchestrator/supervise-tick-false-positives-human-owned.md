---
type: runbook
description: /supervise-issues false-positive shapes where a HUMAN or maintainer owns the next step — assignments, approvals, reporter PRs, retired-R6 holds. Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: human-owned chains

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Verify the row, record the disposition in
`disp-overrides.json`, re-scan.

| Shape | Detector | Disposition |
|---|---|---|
| Bot-filed follow-up whose only session is Main's (a nudge would come back to me) | 0 comments, Main-only session; check assignee | assigned to a human → `advisory:maintainer-driving`; otherwise `advisory:unrouted-bot-filed` or `triaged:awaiting-pickup` |
| Bot-filed follow-up with a gated dispatch task | `ncl tasks get` shows an `iNNNNN-maintainer-gate-*` task | `advisory:maintainer-driving` |
| Maintainer-filed, self-assigned issue (Main-only session) | assignee = the filer | `advisory:maintainer-driving` |
| New chain whose fixer acked `[Ack — HELD]` while a maintainer self-assigned | fixer's newest `out` is the HELD ack | `advisory:maintainer-driving` |
| Human-last, but it's a maintainer APPROVE / ready-flip with no ask of the bot | last activity is a review APPROVE | `advisory:maintainer-driving` |
| Human PR author reclaiming their PR ("picking it back up") | author comment | advisory, not owed |
| Human-filed issue held by Main under R6 (#13596): reporter opened their own fix PR seconds after filing, or asked maintainers a design question first. Main-only session reads `silent` → nudge/escalate | Main's newest `out` says "held … sent to no coworker"; issue timeline shows a reporter PR cross-ref; 0 comments since (16-issue burst, tick 305: 9 of 10 flags) | `external-pr — reporter … own fix PR #N; Main held` or `advisory:maintainer-decision` |
| A stale disposition survives a maintainer takeover (#10641 kept "active-implementation (OWED)" after jhelferty-nv pushed their own #11709 rework) | the 🔼 row's disposition contradicts the newest Main `out` | rewrite the disposition this tick (`advisory:maintainer-driving …`) |
| Human-filed chain still held under the **retired** 4-day R6 wait (dispatched 10-29→11-02 before the retirement): Main/triager sessions idle, so scan reads `silent ≥ 4h` → escalate (#14179, slang-rhi#965, tick 322) | chain record says "R6 hold … until <created+4d>" with a release one-shot; Core Memory says R6 is retired; the #13596 release question is still with the operator | `advisory:operator-decision — held under the retired R6 wait (<one-shot> <date>); stale-R6 release with operator (#13596)` — don't nudge: releasing early is the operator's call |
