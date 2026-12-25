---
type: runbook
description: /supervise-issues false-positive shapes where the DISPOSITION TOKEN itself is the bug — unrecognized prefixes, rewritten text dropping the token, one-shot re-check lifecycle expiring a park. Split from supervise-tick-false-positives.md 2026-12-10.
---

# False positives: disposition-token failures

Parent: [[orchestrator/supervise-tick-false-positives.md]]. scan.py recognizes only `advisory:` / `external-pr` /
`maintainer-driving` / `human-debate` / `awaiting-pickup` / `stood-down` / `closed-by-us`. Verify the row, fix the
token in `disp-overrides.json`, re-run apply_disp → scan.

| Shape | Detector | Disposition |
|---|---|---|
| A disposition with no recognized token at all — free text such as "side find of #N chain … held filed-only" or `claimed-by-contributor: …` (#14291, #14301, #13399, tick 325) | the row flags although its state `disposition` already explains the hold | prefix `advisory:operator-decision —` (filed-only) or `advisory:maintainer-driving —` (contributor/maintainer claim), keeping the text |
| A disposition rewritten with a `parked:` prefix (by a Main chain session editing `supervisor-state.json`) | row quiet last tick, flags `human spoke last` now; state `disposition` starts `parked:` (vscode-ext#78, tick 310) | re-tokenize to `advisory:` keeping the text |
| A re-chase/session **rewrote** a chain's disposition text and dropped the `advisory:maintainer-driving` token in the rewrite (slangpy#1216, tick 343: FINAL re-chase stamped "parked-no-timer (re-ask cap) — …" mid-gate-window) | compare the disposition against the pre-tick text; substance (human owns next step, re-ask cap) unchanged | re-tokenize by **prefixing** the missing token in `disp-overrides.json` (`'advisory:maintainer-driving — ' + cur`), re-run apply_disp → scan; don't nudge |
| A deliberate **operator-decision park** whose disposition was stamped with an unrecognized prefix — `parked: operator …` (slang#14691, tick 393: a re-check run wrote "parked:" prose instead of a scan-recognized token) | verify all three surfaces live: the operator ask (ask_user card), the scheduled one-shot's session (`system:tasks:…` in the fixer group), GitHub's park comment still last | re-tokenize in disp-overrides (`parked:` → `awaiting-pickup:` prefix, context preserved), re-run apply_disp → scan; `awaiting-pickup` **auto-expires when the one-shot acts** — correct lifecycle, unlike `advisory:`. Also give the note's next-cell a ⚠️ operator marker or the row silently drops into the collapsed bucket when its delta goes `same` (14691 fell off the inline board until re-noted) |
| The **scheduled one-shot re-check itself expiring the park** (slang#14691, tick 395: the re-check wake + ack are *our activity after the disposition*, so scan expires `awaiting-pickup` — but that means "we acted", not "the operator answered") | check WHAT the post-disposition activity was: a `system:tasks:…` one-shot's [Report] + ack naming "re-check … still blocked" is the re-check lifecycle, not new owed work; GitHub still shows the park comment last | re-stamp the same `awaiting-pickup:` disposition in disp-overrides with the re-check evidence inline, re-run apply_disp → scan. Recurs while the park stands — re-stamp, never switch to `advisory:` (never expires, would hide a real operator answer) |

`watch:` / `handed-off:` are not tokens scan.py recognizes — re-tokenize to `advisory:…` or the row keeps re-flagging.

**Tick 488 (2026-12-12) recurrence — batch of four in one gate window.** The 12-12 morning writers re-introduced
unrecognized tokens at scale: the 08:10Z TOT filing batch journaled #15086/#15087 with bare `filed-only`, and the
morning one-shot re-checks rewrote #14817/#14820 to `parked:human-decision` (both chains had recognized
`advisory:filed-only` / `active:human-debate` at tick 487). All four flagged at the 10:00Z gate (3 nudge + 2
escalate). Verified each against GitHub (filings carry full verification in-body; #14820 zero comments +
self-assigned; #14817 jkwak-work 12-07 "discuss in a meeting", no outcome), re-tokenized `advisory:filed-only` ×3
and `advisory:human-debate` ×1 in `disp-overrides.json`, re-scanned → must_nudge 3→0, escalate 2→0. **Fix
direction (still unowned): the WRITERS must check the token against scan.py's tuple before saving** — the filing
policy's "journal with the filed-only disposition" instruction and the one-shot re-check prompt both name the
substance but not the recognized-token requirement (memory/index.md core bullet now states it).

**2026-12-15 instance (fixed at source, no tick needed):** slang#14364's row carried `requeued-2026-11-17:` —
the 11-17 requeue stamp itself was an unrecognized prefix (same writer class as tick 488). Found while rolling up
the triager's final re-check; re-tokenized in place to `advisory:maintainer-driving — …` preserving the text,
and updated the chain memory page (memory/slang/14364-…md still said "held, nothing dispatched" from 11-05 —
stale against the triager's posted nudges).

**2026-12-18 instance (tick 505):** slang-rhi#1045 — the filing session (02:34Z) *reported* "journaled at filing
time as maintainer-driving / filing-only" but never wrote the state key; the 04:00 gate flagged the silent chain and
the tick journaled the canonical key with `advisory:maintainer-driving — …` via disp-overrides. Third instance of
the tick-487 shape. The report-vs-write gap (claiming the journal in prose without saving it) is the part the writer
prompt still does not enforce — worth adding an explicit "verify the key exists in supervisor-state.json after
writing" step wherever filings are journaled.

**2026-12-22 instance (caught at filing time, pre-gate — but the journal landed in the WRONG CONTAINER; corrected at tick 530):**
slang#15372 — the ci-nightly-filings-2026-12-22 chain (operator-authorized) filed at 10:17Z and reported
"[Report] Item-2 matcher blind spot filed as #15372" but wrote no top-level supervisor-state key (5th report-vs-write
instance). The `issue_opened` webhook echo reached Main, which recognized the bot-authored Terminal filing (per this
file's rule below), confirmed the filer via `ncl sessions messages` (canonical thread had only Main's own webhook
bubble), and journaled `advisory:filed-only — …` + `githubArtifactUrl` before the 11:00Z gate. **But it wrote the key
into the state's `chains` sub-object, not top-level — and pull-universe rehydrates dispositions from
`prior_state.get(thread)` (TOP-LEVEL keys) only.** The sibling's "verified post-write" check read the wrong container.
The 12:00Z gate therefore re-flagged the silent chain (nudge); tick 530 diagnosed the wrong-container write, copied the
entry to top level (backup `supervisor-state.json.bak-15372-toplevel`), and must_nudge went 1→0. **Writer-side rule
(tick-506 lesson now sharpened): after journaling, verify the key exists as a TOP-LEVEL key of
supervisor-state.json — `st['chains'][key]` is invisible to the gate.** The echo path closing the gap at filing time is
the intended lifecycle; this instance shows its verification step must check the container pull-universe reads.

**Filing-time journaling rule (tick 487, 2026-12-12):** when a filing chain lived on a NON-canonical thread
(a TOT-scan or filing batch, not `gh-issue-<owner>/<repo>-<num>`), journal the canonical `gh-issue-…` key into
`supervisor-state.json` AT FILING TIME with the disposition + `githubArtifactUrl` — else the hourly gate
false-flags a silent chain it has no session row for. The journaled disposition must of course start with a
recognized token (usually `advisory:filed-only — …`). Related: a bot-authored issue body that already carries
verification results (master sha, repro status, root cause) is our own chain's Terminal filing — do NOT
dispatch a triage chain on its `issue_opened`, even when the number-grep and session list are clean (the grep
races the webhook); disposition filed-only + report to the operator
([[orchestrator/filing-verified-issues-policy.md]], instance [[slang/14548-require-variables-unenforced.md]]).

**2026-12-18 instance (tick 506, 4th):** slang#15303 — same report-vs-write gap, now ON the canonical thread itself: the 04:08Z filing session (sibling Main, #15281 PR chain) wrote "Filed-only (no dispatch)" in its own outbound but never wrote the state key; the 06:00 gate flagged the new silent chain and the tick journaled `advisory:filed-only — …` via disp-overrides (must 1→0). Note: the tick-487 rule names the NON-canonical-thread precondition, but this instance shows the unjournaled-disposition defect is thread-independent — the writer-side fix (verify the key exists in supervisor-state.json after writing) is what actually matters.

**2026-12-21 instance (tick 524, recurring gate re-flag):** slang#10232 — the gate re-flagged the chain a 3rd time (12:00Z) because its payload never runs the tick-side prfix pass: the closed first cross-ref #14332 masks the live bot draft #15335, so once the fixer's 06:04Z answer aged past the silence threshold the gate read "no PR, silent" again. Tick 523 had cleared the same flag with evidence only and left the disposition null — and the gate re-flagged within 4 h, waking a full tick. Tick 524 dispositioned `advisory:maintainer-driving` via disp-overrides (fixer parked on maintainer decisions over drafts #15335/#15336) so the gate's scan suppresses the class. Trade-off accepted: `advisory:` never expires, so if #15335 closes unmerged and the fixer goes silent the silence-nudge stays suppressed — mitigated because the fixer session owns #15335 via pr-mappings (webhooks wake it directly, not the supervisor nudge). Generalize: when a gate flag is a stale-binding false positive AND the chain legitimately awaits a human, disposition it — evidence-only clears do not stop the hourly re-flag once the silence clock crosses threshold.

**2026-12-21 instance (tick ~526, HUMAN-SPOKE-LAST nudges a stood-down chain):** slang-rhi#1040 — maintainer jhelferty-nv posted an explicit stand-down (20:29Z, cmt 7925618788); Main relayed it with "do not post anything" and journaled `stood-down: …` in supervisor-state.json at ~20:31Z. The 22:02Z gate still nudged the triager: "[Supervisor nudge] The human spoke last and we haven't answered. A maintainer directed us to stand down, verbatim: …" — the nudge itself quoted the stand-down as the comment needing an answer. The triager read the nudge as Main's direction and posted an ack (cmt 7928090949, "Acknowledged — standing down") 3.5 h after being told to post nothing. **New false-positive shape: the human-spoke-last nudge class ignores dispositions entirely (or at least `stood-down`) — but a stand-down comment IS the expected last word; a stood-down chain must never be nudged to answer it.** The token suppresses the silent-chain flag but not human-spoke-last. Fix directions: (a) gate-side — scan.py / the gate's nudge generator must skip human-spoke-last nudges for `stood-down` rows (skills-registry code → operator hand-off, not editable here); (b) nudge-receiver-side — the triager spine should treat a stand-down as overriding any later nudge on that chain (worth adding to the triager spine via the operator). Post-hoc disposition: the ack comment left as-is (benign terminal note; deletion would be further activity on a stood-down issue); triager's state-page claim "ack posted per your direction" corrected — the nudge was the auto-gate, not a Main judgment call.

**2026-12-24 instance (tick 535, latent unrecognized-token disposition):** slang#13458 — the gate flagged a nudge and the tick scan agreed (action=nudge, 86-min silence), but the chain had carried a disposition since October whose text began `filed-only — …`: NOT a scan-recognized token (scan.py matches substring tokens — advisory/maintainer-driving/human-debate/external-pr/stood-down/awaiting-pickup/closed-by-us), so the human-owned park never engaged. It lay latent for 2+ months because the chain had no clock movement; the 11:33Z re-delivered `issue_opened` self-echo (triager correctly dispatched nothing, replied 11:34Z) restarted the silence clock and tripped the soft-nudge threshold. Tick 535 live-verified (open, jkwak-work assignee, 0 comments) and re-tokened `advisory:maintainer-driving — filed-only: …` via disp-overrides (must 1→0). **Lesson: when the disposition's MEANING is filed-only, the TOKEN must still be a recognized one — journal `advisory:filed-only — …` (advisory prefix), never a bare `filed-only` prefix. An unrecognized-token disposition is a landmine that detonates on the first echo/refresh of the activity clock, months later, and reads as a genuine stall.** Same tick: #14105's `advisory:maintainer-decision` prefix was protected by the `advisory` substring — token placement anywhere in the text works.
