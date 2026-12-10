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
