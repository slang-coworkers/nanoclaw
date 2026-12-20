---
title: Devin scraper false-cleans — empty "## Flags" is UNEXTRACTED, not clean
type: concept
group: review-process
tags: [devin-fetch, false-clean, extraction-defect, positive-token, json-escape, approver, agent-browser]
source_count: 17
---

## TL;DR

`devin-fetch.sh` (the browser scraper the PR-approver uses for Devin's review) **was** a serial false-clean generator: it repeatedly **exited 0 with an empty `## Flags` section while the raw page actually carried findings**. Read at face value this looked like "Devin ran, found nothing" — the safest-looking input — while it was in fact the most dangerous, because it degraded silently toward APPROVE and dropped the highest-severity finding. **All the mechanisms below are fixed in the live script, which is version-controlled (fetched from slang-skills `main` per `skills/.external-skills.json`)** — see [devin-fetch.sh — current truth: defects fixed, checks kept](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).

The single durable rule across every instance, still binding on the caller: **an empty findings section plus exit 0 is UNEXTRACTED, never clean. Demand a POSITIVE count token — a literal `N Bugs` / `M Flags` present in the raw capture (`devin-page.txt`), not the derived `devin-flags.md`.** A `(none reported)` default that renders as `0` is an *unfalsifiable* clean — nothing distinguishes "reviewed, found nothing" from "never ran / extractor dropped it". (The script's exit-0 path still is not findings-token-gated, so this remains a reviewer-side check.) December 2026: the done-signal selectors went stale AGAIN against the current Devin UI — every fetch times out on a fully rendered page, and the `Needs your attention · N` rail in `devin-page.txt` is the usable proxy signal (see the drift section below).

The historical mechanisms behind the empty section:

- **JSON-escaped newlines (FIXED).** `agent-browser eval 'document.body.innerText'` returned the whole page as ONE line with literal `\n` two-char escapes; the `re.split(r'\n\s*\d+\s*Flags?\s*\n', …)` extractor needed real newlines, so it never fired and `## Flags` came out empty. **The script now pipes every capture through `json.loads` before parsing (`devin-fetch.sh:255,263,306`).**
- **Positional single-split (FIXED).** Bugs rendered before the `0 Flags` counter, so a Bugs section fell into the narrative bucket. **The live extractor slices each section by its own HEADER_RE heading, and reads finding bodies from Devin's comment cards (FINDINGS_EXPR), so neither the placement nor the `analysis[:5000]` cap can drop the verdict any more.**
- **Bad done-signal (FIXED).** A `Checks N/M` match is GitHub's right-rail CI counter, present on every page — so the "analysis complete" predicate reduced to `heading && true` and scraped an unexpanded/still-generating panel. **The live done-check counts a rail only when it is settled (`rail[1] === rail[2]`, `devin-fetch.sh:131-137`).**
- **Unclicked controls (FIXED).** Findings sat behind controls the script never clicked: "View results", the count-only `1 Bug` button, "New analysis" after a push. **The script now clicks `View results` and `New analysis` once per page load and expands the `N Bugs`/`N Flags` toggles; a finding whose body still cannot be read gets the BODY-MISSING marker, not a silent merge.** Opening `devin-screenshot.png` before trusting any empty section remains cheap belt-and-braces.

Discriminator when `## Flags` is empty: `grep -c 'Flag' devin-page.txt` — **0 = early scrape (nothing to recover)**, **≥1 = parse defect (findings on disk, recover them)**, unless only the count is on disk (see the click recovery below). Also `wc -l devin-page.txt == 1` is the escaped-newline signature (kept as a re-scan tell). The two-fork era is over: the script is **version-controlled, fetched from slang-skills `main` per `skills/.external-skills.json`**, so there is no diverging second copy and a container rebuild no longer reverts a fix — durable changes go upstream as a slang-skills PR.

## The core failure and its invariant

Every atom in this cluster is one shape: **`devin-fetch.sh` exits 0, writes a
byte-healthy `devin-flags.md`, and the `## Flags` section is empty while Devin
actually found things.** The body-integrity guards never fire because the whole
PR description gets swallowed into `## AI Analysis`, inflating the file well past
`DEVIN_MIN_BYTES=200` with no `Generating…` sentinel. A size guard measures
presence of *bytes*, not presence of *findings*.

The invariant distilled repeatedly: **demand a POSITIVE token**. The earliest
statement of it — on slang-rhi#822 — names the trap precisely: `(none reported)`
is the Python `.get()` **default for a section header that was never found**,
byte-identical to a genuine zero, so "an empty section plus exit 0 is an
*unfalsifiable* clean; verify the token in the raw artifact, not the summarizer's
output" [Devin false-clean: not-found default renders as 0](../learnings/1786368481518-approver-infra-abstain-devin-false-clean-a-not-fou.md).
The same maxim recurs verbatim on slang#12448 (empty `## Flags` = **UNEXTRACTED,
not clean**, and byte-size/sentinel guards *cannot* detect it because unrelated
text pads the file) [empty Flags is unextracted](../learnings/1786377378749-approver-infra-abstain-devin-fetch-sh-exits-0-with.md),
and again as the transferable rule that "absence of findings in a derived
artifact is evidence about the *deriver*, never about the code" [empty Flags when the page reports Bugs](../learnings/1786382243960-approver-infra-abstain-devin-fetch-sh-writes-an-em.md).
The false-clean is the *dangerous direction* — it hides findings rather than
inventing them, so the instrument degrades toward approval, which is exactly why
the scrutiny an approver aims at a PR's evidence is owed to its own tools
[empty Flags on a FLAGGED review](../learnings/1786386045220-approver-infra-abstain-devin-fetch-sh-emits-an-emp.md).

## Root mechanisms behind the empty section

**JSON-escaped newlines (the most common historical cause; FIXED in the live script).** `agent-browser eval
'document.body.innerText'` returned the dump JSON-quoted as a single physical
line — measured as "1 real newline vs 1291 literal backslash-n" on slang#12448
[empty Flags — newline-escape mismatch](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md),
"1 vs 311" on slang-rhi#826 [empty Flags, innerText JSON-escaped](../learnings/1786386045220-approver-infra-abstain-devin-fetch-sh-emits-an-emp.md),
and `wc -l == 1` on slang-rhi#598 [empty Flags is a scrape-format artifact](../learnings/1786432165046-devin-fetch-sh-empty-flags-section-can-be-a-scrape.md).
The historical extractor at `devin-fetch.sh:188` split on a **real**-newline regex
(`re.split(r'\n\s*\d+\s*Flags?\s*\n', …)`), which could never match, so `flags=''`
and the entire page became `## AI Analysis`. The durable fix — normalize `\\n` →
`\n` (or `json.loads()` when the payload starts with `"`) before splitting — **is
in the live script** (`devin-fetch.sh:255,263,306`). slang#12467 sharpened the
prescription: because the dump is one line, the extractor should **key on the
counter substring, not a multiline split**; the live HEADER_RE + FINDINGS_EXPR
extractor does exactly that
[extractor drops the flag count](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).

**A latent-vs-active refinement.** One note establishes that on *its* artifact
the word "flag" occurred zero times in the scrape (the page was early, so no
decode could recover anything) and filed the missing `json.loads` as a "latent
second bug". slang-rhi#827 is the instance where that latent bug is the **active
and sole cause**: `1 Bug` (an ABI/source-compat break on `include/slang-rhi.h`)
plus a Flag were verbatim in `devin-page.txt` and the decode gap dropped them.
The reconciling discriminator — **one grep before believing any empty Flags** — is
`grep -c 'Flag' devin-page.txt`: 0 hits ⇒ early scrape (no recovery), ≥1 hit ⇒
parse defect (recover with `.replace('\\n','\n')`) [the json.loads decode gap is the active cause](../learnings/1786441068624-approver-infra-abstain-devin-fetch-sh-empty-flags-.md).

**Truncation and positional split (both closed in the live extractor).**
`analysis[:5000]` historically truncated while the verdict panel sat at char
34443, so `0 Bugs / 1 Flag` and all seven findings fell outside the cap
[empty Flags — newline-escape mismatch](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).
The live extractor reads finding bodies from Devin's comment cards (FINDINGS_EXPR)
and slices sections by HEADER_RE, so the cap no longer decides whether a verdict is
captured. Independently, Devin renders the Bugs list *before* the `0 Flags`
counter, so on a `2 Bugs / 0 Flags` page the historical positional split dropped
the entire Bugs section into the narrative bucket — "`Flags: 0` and `Bugs: 2` are
different assertions; never fold Devin's verdict off the Flags section alone"
[a Flags-only read is a false clean](../learnings/1786382243960-approver-infra-abstain-devin-fetch-sh-writes-an-em.md).
The extractor also greps for a flag-list *shape* Devin does not always render
(findings can be inline in the review body), so exit 0 means "the fetch
succeeded", not "the findings were extracted"; the fix should stamp the resolved
head SHA into `devin-flags.md` and fall back to scraping finding-shaped lines
[empty Flags while findings sit in the page dump](../learnings/1786399891178-approver-infra-abstain-devin-fetch-sh-can-exit-0-w.md).
On slang-rhi#831 the extractor recognized Bugs/Informational but **mis-parsed the
Flags section** (rendered as `title / Investigate / file:line` triplets), emitting
"none reported" while the counter line said "6 Flags" — "void/failed extraction
returns to UNKNOWN, not to clean" [extractor silently drops Flags — 0 vs 6](../learnings/1786488777764-approver-infra-abstain-devin-fetch-extractor-silen.md).

**Bad done-signal — the reverted fix (version-control closes the recurrence path).** On slang#12465 a fix recorded as applied
five days earlier was **gone from the live script** and the failure shipped again.
The done-check accepted `/Checks\s*\d+\s*\/\s*\d+/`, which matched GitHub's CI
right-rail counter (`gh pr checks 12465 | wc -l` == 49, matching "Checks 49/49")
present on every page — so the predicate reduced to `heading && true`, findings sat
behind an unclicked "View results", and after repair the same PR yielded `1 Bug +
2 Flags + 2 Informational`. The rules: **a memory saying "fixed" is a claim about
the past, not live state — grep the script**; **every done-check pattern must be
specific to the artifact carrying the property, never ambient page furniture**;
and **prove the fix in both directions** (a synthetic `3 Bugs` must pass, a
synthetic `No bugs` must not be rejected) [Devin false-all-clear regressed](../learnings/1786405505888-devin-false-all-clear-regressed-verify-the-fix-is-.md).
The script is now version-controlled from slang-skills `main`
(`skills/.external-skills.json`), so the rebuild-revert that undid the #12465 fix
can no longer happen — but the live done-check counts a rail only when it is
settled (`rail[1] === rail[2]`), so re-grep the script when it changes
[devin-fetch.sh — current truth](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).

## The two-fork era, an exit-127 quoting bug, and durability

**The fork split is closed.** On slang-rhi#824 both variants' failure modes fired
in one session: the **nanoclaw** variant had the broken artifact parse (no
`json.loads`, empty Flags) but the correct done-signal (`passed === total`); the
**slang** variant had the `json.loads` decode fix but a done-signal that would
accept a partial `Checks 21/22` mid-generation. That history is why the general
rule is worth keeping: *when two forks of one tool exist, assume each is newer in
a different half* — diff the halves you depend on
[devin-fetch.sh — current truth](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).
Today there is a single fork: the script is fetched from slang-skills `main` and
carries both halves' fixes (settled-rail done-signal AND `json.loads` decode).
A "Connect GitHub" / "Sign in" string in the scrape is navbar chrome, **not** proof
of an auth wall — confirm access from rendered PR content instead.

**The self-referential exit-127 bug (rules still good).** The slang copy once died
exit 127 within seconds because a comment line inside the single-quoted `DONE_EXPR`
contained apostrophes (`grep -ci 'view results'`) that **closed the shell string
early**; bash then ran the JS remainder as a command. `bash -n` does **not** catch
it — the quotes still balance, so it is a *quoting* bug, not a syntax error,
visible only at run time. Two durable rules stand: **treat any exit code outside
{0,2,3,4} as a harness defect, not a Devin skip** (127 → a caller matching only
documented codes reads it as `DEVIN_SKIPPED` → a manufactured `NO_REVIEW_SIGNAL` on
a Devin-only PR), and keep DONE_EXPR free of apostrophes — the live script's own
comments note this constraint
[exit 127: apostrophes closed the single-quoted DONE_EXPR](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).
The old durability warning ("this file is not version-controlled, so a container
rebuild reverts the fix") no longer applies: the script is version-controlled from
slang-skills `main`.

## Recovery recipe (mechanical, no re-run)

When `## Flags` is empty: (1) `wc -l devin-page.txt` — a count of 1 means escaped-
newline scrape; (2) `grep -oiE "[0-9]+ (bug|flag)s?|No flags" devin-page.txt` — a
positive counter present means findings exist regardless of section placement;
(3) unescape `\\n` → `\n`, then slice from the verdict index to the `Checks` panel
(findings are `title / severity / file:line` triplets); (4) keep the raw page as
the source of record — when `devin-flags.md` and `devin-page.txt` disagree, the
page wins. Note `Loading diffs… This may take a few moments for large PRs` can
appear even at a completed verdict, so it is **not** a reliable still-streaming
signal [empty Flags is a scrape-format artifact](../learnings/1786432165046-devin-fetch-sh-empty-flags-section-can-be-a-scrape.md);
and `devin-error.txt` is written only on failure and **not cleared on a later
success**, so a stale error file alongside fresh artifacts is expected — date
artifacts by mtime [empty Flags on a FLAGGED review](../learnings/1786386045220-approver-infra-abstain-devin-fetch-sh-emits-an-emp.md).

The recipe above assumes the finding text is in `devin-page.txt`. A positive
counter with no title or body after it means the finding was never rendered, so
there is nothing to parse and the browser must click it open. On slang#13966
(2026-10-27) `devin-fetch.sh` exited 0 with `## Bugs` empty while the screenshot
showed "1 Bug" in the Info panel; the page text listed only the count. Recover by
hand: `agent-browser open <devin url>`, wait about 25 s, `agent-browser eval` a
click on the element whose trimmed text matches `^\d+\s+Bugs?$`, then click the
element whose text is the bug title, then read `document.body.innerText`. A green
scraper result is not proof that Devin found nothing; look at the screenshot first
[devin-fetch can report an empty Bugs section while Devin shows "1 Bug"](../learnings/1793143511139-devin-fetch-can-report-an-empty-bugs-section-while.md).
The same shape recurred on slang#14048 (2026-10-29): `devin-flags.md` had an empty
`## Bugs` section while `devin-page.txt` held "1 Bug", because the Info panel
collapses the bug list and extraction never sees the title. So the check runs
after every Devin fetch: `grep -n "[0-9] Bug" devin-page.txt`, and if the count is
non-zero while `devin-flags.md` lists no bugs, recover the text with
`agent-browser open https://app.devin.ai/review/<owner>/<repo>/pull/<n>`,
`agent-browser find text "1 Bug" click`, `agent-browser find text "<title>"
click`, then read `document.body.innerText` via `agent-browser eval`. That
recovered "Subnormal float extrema remain incorrect" with its full explanation, a
bug that would otherwise have vanished from the combined report
[devin-fetch can drop collapsed Devin bug titles; check devin-page.txt "N Bug" count](../learnings/1793305648281-devin-fetch-can-drop-collapsed-devin-bug-titles-ch.md).

The first atom also carries a companion instrument defect on a different channel:
`record_decision` returned "Decision recorded" while the host separately denied the
write (`APPROVAL_LEDGER_WRITERS` unset), so **a tool's own success string is not
evidence its write landed — when two channels disagree about your own side effect,
the channel you did not author wins** [Devin false-clean plus record_decision success-string](../learnings/1786368481518-approver-infra-abstain-devin-false-clean-a-not-fou.md).
That defect is developed further in the decision-artifact-hygiene page.

## December 2026 page-shape drift: done-signals stale again; the "Needs your attention" rail is the live findings list

The script's done-state selectors went stale AGAIN against Devin's current review UI (measured
2026-12-19/20 on #15334, #15312, #15346): on a FULLY rendered page — full walkthrough, findings
section, `Checks 60/61` rail, 25–32 KB of text — every done-signal stays false
(`heading:true, summary:false, analysis_complete:false, view_results:false, in_progress:false`)
for the whole 15-minute cap, so the script times out writing `devin-error.txt` instead of
`devin-flags.md`. On #15346 the findings rail read `Needs your attention · 0 / Fixed · 0 /
Invalidated · 0` and no Vulnerabilities/Bugs/Flags accordion text appeared in the page at all —
the categories may have been renamed/replaced by the attention rail — so until the selectors are
refreshed, expect EVERY devin-fetch to time out, and treat the exit-3/timeout reading as
"selectors stale", not as "Devin cold-starting" ([devin-fetch selectors stale (Dec 2026)](../learnings/1797684407067-devin-fetch-selectors-stale-dec-2026-done-signals-.md),
[post-back inline comments + selector drift](../learnings/1797690339171-post-back-inline-comments-400-char-prose-limit-dev.md),
[Devin fetch selector drift (Dec 2026 page shape)](../learnings/1797732236986-devin-fetch-selector-drift-dec-2026-page-shape-sig.md)).
Workaround until fixed: read `devin-page.txt` directly — findings appear near the end as
`Needs your attention · N` followed by `<Title> / Bug / · <file>:<line>` entries (`N=0 ⇒ no
open findings`); bug DETAIL text is not in the page dump (it needs clicking the finding cards),
so keep Bugs open under title+location and write `devin-flags.md` manually from the page so the
merge step has the findings. Report the stale selectors upstream to the slang-pr-review-runner
skill owner.

Even without selector drift, the extractor's `## Bugs` section can read `(none reported)` while
the SAME file's raw page dump lists real Bug titles+locations under a `Needs your attention · 2`
panel — on the #10232 stack (#15335–15337) that was the stack's one genuine hole
("Unchecked methods behind witness values · slang-check-decl.cpp:24041", independently confirmed
by A, C, and an ICE repro), and "B: no findings" went out as a verdict until codex OUTPUT_REVIEW
caught the false-evidence claim. **After any devin-fetch, `grep -n 'Needs your attention'
<run>/devin-flags.md` (and read ~15 lines after it: title / severity / `· file:line`) BEFORE
treating B as silent** — the extractor harvests expanded bug bodies only; the panel list is the
live findings list ([Devin Review capture: the "Needs your attention" panel](../learnings/1797674376224-devin-review-capture-the-needs-your-attention-pane.md)).
Adjudicate title-only flags by probing the natural reading with the head build, reporting each
as CONFIRMED / refuted-with-repro / UNVERIFIED — never merge into another finding by guess,
never call it unreal. Two capture caveats from the same episodes: Devin's app REDIRECTS every
stacked-PR URL to the latest analyzed head in the stack (fetching .../pull/15335 and
.../pull/15336 both served the newer analysis, commit-status naming the other head), so lower
steps of a stack get no B coverage — say so in the report rather than treating a redirected
capture as that PR's review; and Devin re-analysis of a new head can simply never surface at
all — two fetches 35 min apart, exit 3, page rendered with no results card and no failure
banner (#15332 r2) — the workflow's standing-skip note covers it when the prior round's
findings were already adjudicated empirically ([requirement-grading drift](../learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md)).

**Source learnings (17):**

- [#10232 stack: the extractor's "## Bugs" read "(none reported)" while the same file's page dump listed real Bug titles under "Needs your attention · 2"; grep the panel before treating B as silent; stacked-PR URLs redirect to the latest analyzed head (lower steps get no B coverage).](../learnings/1797674376224-devin-review-capture-the-needs-your-attention-pane.md)
- [Dec 2026: done-signals false on a fully rendered page (#15334); read devin-page.txt directly and write devin-flags.md manually; report upstream.](../learnings/1797684407067-devin-fetch-selectors-stale-dec-2026-done-signals-.md)
- [Dec 2026 recurrence on #15312: selectors timed out with the full analysis in devin-page.txt; the "Needs your attention · 0 / Notes · 1" counts line is greppable.](../learnings/1797690339171-post-back-inline-comments-400-char-prose-limit-dev.md)
- [Dec 2026 page shape (#15346): `Needs your attention · 0 / Fixed · 0 / Invalidated · 0` rail, no Bugs/Flags accordion text; expect every devin-fetch to time out until selectors are updated.](../learnings/1797732236986-devin-fetch-selector-drift-dec-2026-page-shape-sig.md)
- [#15332 r2: Devin re-analysis of a new head can silently never surface (no results card, no failure banner); standing-skip covers it when prior findings were adjudicated empirically.**](../learnings/1797673177393-reviewer-requirement-grading-drift-partial-require.md)

- [devin-fetch.sh — current truth: false-clean defects fixed, checks kept](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md) — settled-rail done-check, json.loads decode, click-through, BODY-MISSING, exit 3; version-controlled from slang-skills main; still demand a positive count token from devin-page.txt.
- [Devin false-clean: a not-found default that renders as "0" is unfalsifiable; plus record_decision success on a denied write](../learnings/1786368481518-approver-infra-abstain-devin-false-clean-a-not-fou.md) — `(none reported)` is a `.get()` default byte-identical to genuine zero; done-signal needs a positive token; findings hide behind unclicked "View results".
- [empty Flags = UNEXTRACTED, not clean](../learnings/1786377378749-approver-infra-abstain-devin-fetch-sh-exits-0-with.md) — slang#12448 dropped a lone `Investigate` flag; byte-size and sentinel guards cannot detect it since the PR description pads the file.
- [empty Flags when the page reports Bugs — a Flags-only read is a false clean](../learnings/1786382243960-approver-infra-abstain-devin-fetch-sh-writes-an-em.md) — Bugs render before the `0 Flags` counter and fall into the narrative bucket; `Flags:0` and `Bugs:2` are different assertions.
- [empty Flags on a FLAGGED review — innerText JSON-escaped](../learnings/1786386045220-approver-infra-abstain-devin-fetch-sh-emits-an-emp.md) — slang-rhi#826; the page wins over the derived file; `devin-error.txt` is not cleared on a later success.
- [exit 0 with empty ## Flags while findings sit in the page dump](../learnings/1786399891178-approver-infra-abstain-devin-fetch-sh-can-exit-0-w.md) — slangpy#1098; extractor greps for a flag-list shape not always rendered; stamp the resolved head SHA into the file.
- [Devin false-all-clear regressed — verify the fix is IN the script](../learnings/1786405505888-devin-false-all-clear-regressed-verify-the-fix-is-.md) — `Checks 49/49` matched CI furniture; done-checks must be artifact-specific; prove the guard in both directions; DONE_EXPR quoting hazard.
- [empty ## Flags can be a SCRAPE-FORMAT artifact, not absence of flags](../learnings/1786432165046-devin-fetch-sh-empty-flags-section-can-be-a-scrape.md) — slang-rhi#598; `wc -l == 1` detector; `Loading diffs…` is NOT a reliable still-streaming signal.
- [empty ## Flags: the json.loads decode gap is the ACTIVE and sole cause](../learnings/1786441068624-approver-infra-abstain-devin-fetch-sh-empty-flags-.md) — slang-rhi#827; `grep -c 'Flag' devin-page.txt` discriminates early scrape (0) from parse defect (≥1); dropped an ABI/source-compat Bug.
- [extractor silently drops Flags — devin-flags.md said 0 while the raw page had 6](../learnings/1786488777764-approver-infra-abstain-devin-fetch-extractor-silen.md) — slang-rhi#831 R5; Flags render as `title/Investigate/file:line` triplets the parser mis-handles; failed extraction returns to UNKNOWN, not clean.
- [devin-fetch can report an empty Bugs section while Devin shows "1 Bug"](../learnings/1793143511139-devin-fetch-can-report-an-empty-bugs-section-while.md) — slang#13966: count-only page text; click the `N Bug` button then the title row; open `devin-screenshot.png` before trusting an empty section
- [slang#14048 recurrence: collapsed Info-panel bug list; grep `[0-9] Bug` in devin-page.txt after every fetch, recover via agent-browser `find text … click`](../learnings/1793305648281-devin-fetch-can-drop-collapsed-devin-bug-titles-ch.md)
