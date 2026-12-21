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

**Holiday window — CORRECTED 12-05 (the 12-04 note had the dates wrong): Dec 21 → Jan 1, not Dec 1.** The 12-03
announcement was misread once (transcription error, corrected by the 12-05 sweep): the team is in office ~2 more weeks, so the
unannounced triage/rotation silence since 11-30 is NOT holiday-explained — it's a real coordination gap until the window starts.
Posture: NORMAL escalation discipline through Dec 21 (standing asks — #14427 outage + #14695 audit, rotation, read-gap credential,
#1280 patch — are live asks to an in-office team, not holiday-shielded); only from Dec 21 to Jan 1 do the no-daily-re-nags +
sweeps-as-continuity-layer rules apply. The 12-04 operator framing (row 516570 item 3) was corrected on 12-05.

**Read-gap resolution (12-12) — the 27-day "Discord support-channel read gap" was a READ-METHOD ARTIFACT, not a credential
outage:** #slang-support, #slangpy-support and #slang-support-bot are FORUM channels — `GET /channels/{id}/messages` returns
empty BY DESIGN; the traffic lives in threads. The maintainer's daily reports drifted into a "server-side credential/config"
hypothesis and my escalations (rows 513534/513546/514330/514982) inherited it — multiple operator credential-check asks were
fired at a non-problem. ⇒ **Verify the channel TYPE before diagnosing credential outages: a channel-message read returning 0
for a forum channel is correct behavior — read forum threads (active + archived) instead.** (The maintainer's own
discord-monitoring.md had this documented; the drift was in the daily reports.) The operator's standing credential-check item
for the maintainer container is closed as no-fix-needed.

**My own GitHub review verification used the wrong endpoint shape (12-20, #15305 round 2):** I declared the reviewer's posted round-2 review (id 6429000797) missing on two bad instruments: `pulls/reviews/{id}` (a collection path — 404s for ANY id; the PR-scoped `pulls/{pr}/reviews/{id}` is the only resolving shape) and an unpaginated reviews list (default page 30; thread-reply synthetic review objects push the real review past it). The false alarm cost a reconciliation round-trip; the reviewer's control test (known-good round-1 id also 404s on the malformed path) is the cheap falsifier. ⇒ Before contradicting a coworker's "posted" claim: use the PR-scoped review path, paginate the list (`per_page=100`), and run a known-good-id control. (Reviewer banked the fleet learning 12-20.)

**A shared-learning's own "verify" command can encode the trap that produced its error (2026-12-18, #14598):** the wiki claimed `retry-yielded-bot-ci` was defunct since 2026-06-30, and its verify command `gh run list --workflow retry-yielded-bot-ci.yml` was itself the wrong-filename trap (wrong word order → binds a retired workflow → plausible stale rows). I verified the yield classification but relayed the "defunct" mechanism live-unverified; slang-fixer falsified it (real `ci-retry-yielded-bot.yml` active, ~10 fires/day). ⇒ Before repeating any "X is dead/dormant" claim, re-derive live with the instrument enumerated from source — and when a peer falsifies a shared learning, Main patches /workspace/shared at once (banner the falsified learning in both stores, fix every citing concept page, copy the corrective into wiki/learnings/). Correct model: fresh yield (<16h) auto-retries when CI is quiet; stale yield (>16h) is 16h-lookback hard-dropped, human-only.
