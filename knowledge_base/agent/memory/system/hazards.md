---
type: system
title: Standing hazards and corrections
description: Hub for the Orchestrator's operational hazards — Core Memory carries one-line facts; full context, evidence and history live in the subtopic pages below.
---

# Standing hazards and corrections

Core Memory (`memory/index.md`) carries a one-line fact for each recurring hazard; the full context,
evidence and history live in the subtopic pages below. New singleton hazards go to the closest subtopic
page, and a genuinely new topic gets its own page linked here — do not grow this hub with full entries.

- **[Messaging and routing](hazards-messaging-routing.md)** — `<message>`-block delivery rules; pinned-send reroute of coworker reports; `in_reply_to` beats `target_session_id`; mid-turn sibling fall-through despite all pins; the Slang Maintainer has no destination name — reply only via `send_message({in_reply_to})`; don't pre-approve a head to the operator before its review verdict.
- **[ncl CLI tooling](hazards-ncl-tooling.md)** — a timed-out mutating verb may still have landed (list before retry); `database is locked` doesn't tell you if the row landed; the pre-09-27 huge-session read wedge is superseded (still avoid large `--offset`).
- **[Memory store](hazards-memory-store.md)** — the native store is retired, the live store is this OKF tree (`imported/`); never record leaf counts in pointers; the legoop-archive is a fully disjoint store — a `cp` in either direction destroys the other.
- **[Sibling Main sessions](hazards-sibling-sessions.md)** — before dispatching on a just-filed issue, check for an existing canonical Main session; sibling sessions re-report owed dashboard items (read the last rows first, close with the seq); the turn-start grep can race a sibling's write (re-`ls` before dispatch); compare a "duplicate" session row to `NANOCLAW_SESSION_ID` — it may be you.
- **[GitHub auth and quota](hazards-github-auth.md)** — `app_not_connected` near 00:00Z is quota exhaustion, not a lost credential (and can be transient at low quota too); several agents failing at once = one vault-credential problem, not per-agent reconnects.
- **[Discord posting boundaries](hazards-discord-boundaries.md)** — the Slang Maintainer is read-only (one weekly surface); the bot fleet's send allowlist covers only the watched forums, so source-channel replies need an operator decision.
- **[Edit-tool append technique](hazards-edit-append.md)** — anchor memory-file appends on the final line, never on a bullet's opening line.

**Detection gap (11-23, #14695 miner-probe incident):** plain PR-open events reach NO Main webhook (only pr_mention /
issue_opened / ready_for_review / ci_failed) — so a hostile or broken PR from a stranger is invisible to the fleet until the
Slang Maintainer's daily sweep catches it (16h in this case; the humans' 3-minute close was faster). The maintainer's daily
report is effectively the fleet's only detection layer for probe/spam PRs. If recurring, ask the operator about a pr_opened
webhook route or sweep-side trigger keywords ("miner", "self-hosted GPU runner identity" — the #14695 tells).

**Update 11-23:** the maintainer's `discord_send_message` is now entirely ABSENT from its tool allowlist (post-migration) — not
just channel-gated: even its former one permitted post (#slang-committers weekly PR report) is unreachable. Consequences: (a) its
bi-weekly rotation ask (term 11-24→12-07 started 11-24) relies on a human posting the relayed text; (b) any PR-report "re-home to
Discord" decision must account for the send tool being gone until the operator restores it.

**Relay-verification miss (11-24, rows 515078→515122-class):** I relayed the maintainer's "#14692/#14639 closed unmerged" claim
into an SM80 escalation without checking the `merged` field — both had MERGED (11-22 17:35Z / 20:03Z; its own blocker note admits
merge status is inferred from closure time because its search data lacks `merged_at`). ⇒ **Any merge-state claim from a coworker's
sweep (closed-unmerged, merged, "first merge since…") gets verified via REST `/pulls/{n}` (`merged`, `merged_at`) before it enters a
dashboard escalation** — closure-time inference misclassifies closed-by-merge as closed-unmerged.

**Issue Type via REST silently no-ops (11-29, #14760/#14765):** GitHub's REST `PATCH /issues/{n}`
with `issueTypeId` returns **success** but does not apply the native Issue Type. Use GraphQL
`updateIssue` (mutation with `issueTypeId`) instead, then verify by reading the type back. Caught
by slang-fixer's live check on the #14765 filing after the triager's "applied Type Bug" claim was
silently dropped.

**Triage step-9 edit-if-last-poster PATCH clobbers sibling comments (12-03, #14832; repeat of #14448):**
the step-9 script in `container/workflows/triage-issue/WORKFLOW.md` (~:48-58, slang-coworkers/nanoclaw)
PATCHes the newest issue comment whenever it is by `nv-slang-bot[bot]` — but ALL bot coworkers share
that login, and the idfile it writes is never read back, so the triager overwrote the fixer's status
comment (recovered from `userContentEdits` in ~40 s, verified restored). Fix ask handed to the operator
12-03 (compare `LAST_ID` to the idfile id before PATCHing — first run always POSTs); until the spine
source is patched, treat any "triager overwrote a comment" report as this known defect, not a new bug.

**Holiday window (12-04, shannonwoods's announcement): Dec 1→Jan 1 — no releases, slow human responses.** This explains the
unannounced triage/rotation silence since 11-30 (NOT a new coordination failure). Fleet posture through the window: standing
operator/maintainer asks (the #14427 live outage + #14695 audit, SM80Plus removal-vs-outage, rotation, read-gap credential,
#1280 patch) stay queued on the dashboard WITHOUT daily re-nags; don't read the holiday's slow decisions as new incidents, and
don't add fresh escalation cadence on top of existing threads until the window lifts (Jan 1) or a human acts.
