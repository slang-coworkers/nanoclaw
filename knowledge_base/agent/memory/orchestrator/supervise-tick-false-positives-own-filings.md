---
type: runbook
description: /supervise-issues false-positive shapes around OUR OWN bot filings and Main intake bubbles — silent Main-only sessions that are parked by design. Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: own filings & Main intake bubbles

Parent: [[orchestrator/supervise-tick-false-positives.md]]. Verify the row, record the disposition in
`disp-overrides.json`, re-scan.

| Shape | Detector | Disposition |
|---|---|---|
| Main held a new issue **only inside `<internal>`**, so its session has no `out` row; scan reads "dispatched ≥ 4h, zero activity — handoff bounced" and escalates (#13997, tick 313) | the Main session's newest row is the `issue_opened` webhook; the `.claude-trace` final text deltas start `<internal>Held slang#…` | `advisory:maintainer-driving …` (or `external-pr`) per the held reason |
| Side-finding burst from one chain: the bot files N issues, each gets a Main-only session that reads `silent` → nudge/escalate (#13973 → #13989/#13990/#13994, tick 312). Since tick 320 the Main session may hold only the webhook row and **no `out` at all** (silent terminal turn; #14139/#14140/#14142/#14143/#14145/#14146) | verify with `grep -rl <num> memory/slang/` and the owning chain's dashboard relay, read with `--full` from its own Main session | `advisory:operator-decision — held filed-only by #<owner> Main` |
| A NEW silent chain that is a **deliberate bot-filed follow-up** of an active chain (slang#14503, tick 343: the #14496 record says the follow-up needs NO dispatch; its webhook session holds one inbound row, zero outbound) | `grep -rl '<num>' memory/slang/` + read live assignees (Core Memory rule) before any nudge | `advisory:follow-up-backlog — …` with the owning chain named; the issue body is the artifact |
| A mid-tick **bot-filed CI infra-flake** issue that a maintainer assigns within minutes (slang#14504, tick 343: maintainer assigned 9 min after filing) | `gh api …/issues/<n>/events` — `assigned` with `.assigner`/`.assignee` | `advisory:maintainer-driving — …` journaled by hand: add a minimal chain record to payload2b (model on an existing no-PR chain, `sessions` from the new session id) + disp-overrides entry, re-run apply_disp → scan |
| A sibling Main session is mid-fan-out on the same family the gate flagged (tick 350: the operator's retro-dispatch, batches 1–7). Dispatching from the tick would mint duplicate sessions and collide with operator-fed waves | `ncl sessions list` shows triager/fixer sessions **created ≥ 03:00 this hour** on the flagged threads; read the dispatcher session's newest `out` rows for batch wording | none — verify the flagged chains live (open, no `no-bot`, no stand-down, no human fix PR), patch the payload with the fresh sessions (they post-date the pull), board the rest as "queued for batches N+1–7"; **do not persist `advisory:` tokens** — they'd hide a batch that never lands |
| A fixer-shaped `silent` chain whose only session is **Main's own `issue_opened` bubble that dispositioned at intake** (#14882, tick 444: Main posted "#14882 — resolved-elsewhere, no dispatch" 1 min after the webhook; tick 443's 🆕 note then misread it as "triager dispatched", so no disposition was recorded) | the session's agent group is `main` and its one outbound is the intake disposition itself — check the issue for the author's own open PR (`closedByPullRequestsReferences` / cross-refs) | verify the human PR live, then disposition **`external-pr: author's own open PR #N…`** via disp-overrides so scan parks it permanently |
