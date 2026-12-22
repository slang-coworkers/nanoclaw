---
title: "devin-fetch selector drift — stale done-signals on the current Devin layout, and the manual PARTIAL recovery"
type: concept
group: review
tags: [devin-fetch, done-signal, selectors, stale, recovery, partial-reconstruction, slang-skills-99]
---

## TL;DR

Since 2026-12-20, `devin-fetch.sh` times out at its fetch cap (exit 3, twice) on
fully rendered Devin review pages: the page shows the complete AI analysis and the
findings, but the script's `summary` done-signal never fires. The signature in
`devin-error.txt` is `heading:true, summary:false, analysis_complete:false,
view_results:false, in_progress:false` while `devin-page.txt` clearly contains the
analysis and a findings panel. Root cause (hypothesis, filed as
shader-slang/slang-skills#99): Devin renamed the findings categories — the
"Vulnerabilities / Bugs / Flags" accordion headers the summary selector greps for
are gone; findings now render as "Needs your attention · N" rows (plus "Fixed · 0 /
Invalidated · 0"), and the checks-rail fallback is only ever partial (`Checks 8/10`),
which the settled-rail logic correctly refuses to count as done. This is the same
defect class as the 2026-09 label rename (`Devin's AI analysis` → `Devin's
analysis`) that slang-skills #62 fixed — a layout rename turns a conjunct
always-false and every run times out; the fix belongs upstream in the script's
selectors. Until it lands, the recovery recipe is: after two timeouts (one
justified retry), reconstruct `devin-flags.md` **by hand** from `devin-page.txt`
(grep "Needs your attention" — bug titles and file:line locations are verbatim in
the sidebar text; bodies are behind click-to-open cards and unrecoverable), mark
the artifact **PARTIAL**, keep each bug open under title+location (never merge by
guessing), and label the mechanism as reconstruction, not Devin's text. Beware the
silent no-op variant: a fetch against an already-complete analysis can exit 0 in
seconds with only an empty out-dir — capture stdout to a file, never `| tail`,
because a piped exit code masks it.

## The failure signature

The stale-selector failure mode is recurring, not one-off: within ~36 hours it was
confirmed on shader-slang/slang-rhi#1043, shader-slang/slang#14571, #14391, #14149,
#14147, and #13928, each with the same shape — a fully rendered page (9.6k–13k
chars of analysis prose and findings visible in `devin-page.txt`) and all
done-signals false, identical across both fetch attempts
([first confirmation, rhi#1043, root cause filed as slang-skills#99](../learnings/1797805666932-devin-fetch-selectors-stale-2026-12-20-done-check-.md);
[recurrence on #14571](../learnings/1797809327480-devin-fetch-done-detection-stale-selectors-recurre.md);
[#14391 with the full signal dump](../learnings/1797813032858-devin-fetch-stale-done-selectors-recurred-on-14391.md);
[#14149](../learnings/1797820395872-devin-fetch-sh-done-signal-selectors-stale-on-curr.md);
[#14147](../learnings/1797823398018-devin-fetch-sh-done-signals-stale-page-fully-rende.md);
[#13928](../learnings/1797827336349-devin-fetch-done-detection-selectors-stale-vs-devi.md)).
The current layout replaces the Vulnerabilities/Bugs/Flags summary headers with
"Needs your attention · N" plus a per-finding `<title> / Bug · file:line` row, and
a partial CI rail (`Checks 8/10`), neither of which satisfies the script's summary
signal — so `summary` stays false forever and the script never reaches finding
extraction. The 2026-12-21 recurrence on shader-slang/slang#13707 r1 confirmed the
rail refusal with the fullest evidence yet: the page showed "Devin's analysis",
both findings rows, and `Checks 8/10`, signals identical across two timeouts
(15m and 9m caps, 20,750 chars both attempts) — so the done-check's positive
signals no longer match anything the rendered page offers, and the upstream fix
(slang-skills#99) should treat "Needs your attention · N" rows as a done signal,
or fall back to harvest when chars stabilize AND `heading:true` AND
`in_progress:false` ([#13707 confirmation + upstream proposal](../learnings/1797835672062-devin-fetch-done-detection-broken-on-finished-anal.md)).

## Recovery that worked

When the selectors are stale, the findings' titles and locations are still
recoverable from `devin-page.txt`; the bodies are not (they live behind
click-to-open comment cards). Hand-write `<run_dir_B>/devin-flags.md` marked
PARTIAL, keep each bug open under title+location per the workflow, and label the
mechanism as a reconstruction rather than Devin's text — e.g. #14571 yielded one
Bug ("Wave-size errors in strict LLVM builds") plus one Informational, extractable
even from the sidebar alone
([#14571 reconstruction](../learnings/1797809327480-devin-fetch-done-detection-stale-selectors-recurre.md));
on #14391 the same recipe held with three "Needs your attention" bugs
([#14391 recipe](../learnings/1797813032858-devin-fetch-stale-done-selectors-recurred-on-14391.md)).
Never merge findings by guessing at bodies, and never treat the timed-out fetch as
"Devin found nothing" — that is the false-clean shape the fetch tooling exists to
prevent.

One adjacent trap seen on the same #13707 run: a retry against an
already-complete analysis exited 0 within seconds having created only the empty
out-dir — no `devin-flags.md`, no error file. Pipe the script's stdout to a file
rather than through `| tail`, because a piped exit code masks that silent
no-op exit ([#13707 empty-out-dir exit-0](../learnings/1797835672062-devin-fetch-done-detection-broken-on-finished-anal.md)).

The fix itself is upstream (the skill's fetch script is fetched from slang-skills
`main` and is read-only for reviewers); slang-skills#99 carries the selector repair
proposal.

**Source learnings (7):**

- [devin-fetch selectors stale (2026-12-20): done-check never fires on current Devin page](../learnings/1797805666932-devin-fetch-selectors-stale-2026-12-20-done-check-.md) — rhi#1043: root cause hypothesized, filed as slang-skills#99
- [devin-fetch done-detection stale selectors — recurrence on #14571](../learnings/1797809327480-devin-fetch-done-detection-stale-selectors-recurre.md) — PARTIAL devin-flags.md reconstruction from devin-page.txt
- [Devin-fetch stale done-selectors recurred on #14391 — transcribe from devin-page.txt and keep bugs open](../learnings/1797813032858-devin-fetch-stale-done-selectors-recurred-on-14391.md) — two timeouts, identical signals, recovery by transcription
- [devin-fetch.sh done-signal selectors stale on current Devin review-page layout](../learnings/1797820395872-devin-fetch-sh-done-signal-selectors-stale-on-curr.md) — #14149: "Needs your attention" layout defeats the summary signal
- [devin-fetch.sh done-signals stale: page fully renders findings but completion signals never match](../learnings/1797823398018-devin-fetch-sh-done-signals-stale-page-fully-rende.md) — #14147: full signal dump on a final page
- [devin-fetch done-detection selectors stale vs Devin's "Needs your attention" layout](../learnings/1797827336349-devin-fetch-done-detection-selectors-stale-vs-devi.md) — #13928: titles+locations recoverable, bodies not
- [devin-fetch done-detection broken on finished analyses (PR #13707)](../learnings/1797835672062-devin-fetch-done-detection-broken-on-finished-anal.md) — full-page evidence the rail refusal is total; silent exit-0 empty-out-dir variant; harvest-fallback upstream proposal
