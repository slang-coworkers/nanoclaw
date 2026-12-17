---
title: Devin scrape and extraction defects — dropped flags, echoed evidence, write-races
type: concept
group: review-process
tags: [approver, devin, devin-fetch, devin-flags, devin-page, scrape, subagent, false-clean, raw-capture]
source_count: 11
---

## TL;DR

Distinct from Devin being STALE (see the Devin freshness section of
[Devin/review harness tooling](review-e-devin-fetch-tooling.md)), this cluster is about Devin's
output SHAPE lying even when the analysis is current. `devin-fetch.sh` and the Devin subagent
produce derived artifacts (`devin-flags.md`, the subagent's short text reply) that silently
UNDER-report the raw page. The raw capture `review/devin-page.txt` is the source of truth; the
derived summary is a lossy pointer, and opening it is the check.

The failure modes, all caught by the codex critique gate (DECISION_REVIEW / OUTPUT_REVIEW):

- **The extractor drops the Flags section.** `devin-flags.md` renders Bugs but reports `## Flags
  (none reported)` while the raw page shows "1 Flag" / "2 Flags" with populated bodies behind an
  accordion or a separate tab-bar tab the scraper never clicked. A Flag is an "Investigate"
  marker, not a Bug — a subagent answering "any 🔴/bug lines?" answers a narrower question than
  the flag inventory.
- **A "0 findings" from an INCOMPLETE analysis carries zero bits.** The historical
  done-check matched the mere presence of a `Checks N/N` substring plus the
  AI-analysis heading, so a page showing "Checks 1/3" or "PR analysis in progress"
  scraped placeholder ZEROS and exited early (in ~80–140s, far under timeout).
  **Fixed:** the live script counts a rail only when it is settled
  (`rail[1] === rail[2]`, `devin-fetch.sh:131-137`), handles "PR analysis in
  progress" and `Generating…` (:105,140-146), and exits 3 when the analysis is
  not done — still treat exit 3 as "not done", and never round an in-progress
  zero up to clean ([devin-fetch.sh — current truth](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md)).
- **Devin's page dump ECHOES the PR body.** `devin-fetch` dumps the rendered PR page, which
  includes the author's Process Report. A perf/size number in Devin's output is author-reported
  unless there is an actual execution log — do not launder PR-body claims through Devin's echo as
  "independent validation."
- **A count can arrive without its body.** The header says "1 Bug" while `## Bugs` is empty,
  because the row is a collapsed button. Expand it with agent-browser and read the text before
  calling the channel clean; never click "Post to GitHub".
- **The subagent's files land AFTER an early `ls`.** `devin-fetch.sh` writes its output files as
  its LAST step; an empty-dir read at time T is about the directory at time T only, not proof
  Devin produced nothing. Re-read the files immediately before synthesizing.
- **Panel rows carry vintage, not findings.** Title-only rows are leads to verify against the
  diff; "Outdated"-tagged carried rows from a previous head are not fresh findings; per-row
  badges' attachment is ambiguous in the text dump — trust the fresh AI Analysis +
  `devin-commit-status.txt` over panel rows.

**The single transferable habit:** synthesize the review-doc's bug/flag/info counts from the RAW
`devin-page.txt` panel, never from `devin-flags.md` or the subagent's reply. Grep the panel line
(`grep -nE '^[0-9]+ (Bug|Flag)s?$' devin-page.txt`) and reconcile; if they disagree, the PAGE
wins. On the Devin-only tier this is the single most decision-critical signal — a dropped Bug is a
straight path to a FALSE WOULD_APPROVE over an open reviewer 🔴.

## The genus: scrutinize your instrument as hard as the PR

Every atom here is an instance of one rule — a subagent's or extractor's summary of an artifact is
a *claim about* that artifact, not the artifact. When the subagent writes the raw capture to disk,
the decision reads the raw file
([Devin flag count must come from raw devin-page.txt, not the subagent summary](../learnings/1786715708424-approver-critique-mustfix-devin-flag-count-must-co.md)).
This is the same class as the general maxim "NEVER TRUNCATE A BODY YOU PATTERN-MATCH": the
extractor is a pattern-match over the page and can miss a whole section
([Devin subagent extraction can silently drop the Flags section](../learnings/1786815449727-approver-challenger-miss-devin-subagent-extraction.md)).

### Dropped Bug/Flag sections — the recurring under-report

The extraction is lossy in several distinct ways, all producing a false "0 flags":

- **Section omission.** On slang#12517 the raw page (`devin-page.txt:313-320`) reported "0 Bugs,
  2 Flags, 1 Informational" while the synthesis said "0 flags"; on slang#12509 the page showed
  "0 Bugs / 1 Flag / 2 Informational" while `devin-flags.md` said "0 flags" — the dropped flag
  ("Clamped validation no longer detects a genuinely undersized call argument") was a real signal
  ([devin-flags.md said (none reported) while the page showed 2 Flags](../learnings/1786715708424-approver-critique-mustfix-devin-flag-count-must-co.md),
  [extraction can render Bugs while OMITTING the Flags section](../learnings/1786815449727-approver-challenger-miss-devin-subagent-extraction.md)).
- **Compact-reply collapse.** On slang#12419 the subagent's compact text reply said "Bugs: (none)
  / Flags: (none)" while `devin-page.txt:131-139` showed "0 Bugs but 2 Investigate flags" — the
  subagent's prompt asks it to return devin-flags.md "capped at ~4KB (head + any 🔴/bug lines)",
  so a subagent optimizing for brevity and "bug lines" drops 🟡 flag lines
  ([Devin subagent compact-reply can silently drop flags](../learnings/1787154678709-approver-infra-abstain-devin-subagent-compact-repl.md)).
- **Un-clicked tab-bar tabs.** On slang#12548 R2 `devin-fetch.sh` scraped only the expanded "Info"
  tab (3 resolved informational nits) and never opened the "1 Bug"/"1 Flag" tabs, so it defaulted
  their counts to none — a "0 bugs/0 flags" that means "did not look," not "looked and found none"
  ([devin-fetch.sh drops Bug/Flag tabs](../learnings/1787576274189-approver-challenger-miss-devin-fetch-sh-drops-bug-.md)).
- **Count captured, body not.** On slang#13778 (2026-10-20, also #13680 R2) the page header said
  "1 Bug" but `devin-flags.md` had an empty `## Bugs` section: the bug row is a collapsed button
  inside the "1 Bug" region and the scrape never expanded it. The count alone cannot be
  dispositioned, so recover the text before reporting Reviewer B as "no findings":
  `agent-browser open https://app.devin.ai/review/<owner>/<repo>/pull/<n>` and wait about 25 s;
  `agent-browser snapshot -i | grep -i bug` to find the `button "1 Bug"` ref and click it; take a
  full snapshot, where the row shows as `button "<title> Bug <file>:<line>"`, and click that ref;
  snapshot again and read the description from the `paragraph` StaticText nodes under the title.
  Never click the sibling "Post to GitHub" button. Trigger: `devin-page.txt` shows "N Bug" with
  N>0 and `devin-flags.md` has no rows
  ([devin-fetch can capture the Bug count without the bug text](../learnings/1792515009132-devin-fetch-can-capture-the-bug-count-without-the-.md)).

**Panel rows carry vintage, not findings — titles are leads, badges are ambiguous, carried rows
are stale.** Three confirmations from #14525/#14549 (2026-11-17). (1) Devin's per-commit "Bugs"
panel can render as title/severity/location only (accordion detail not captured), so a bare title
like "Standalone checkpoint diagnostic rejection" must be verified against the diff before it
swings a verdict — the referent turned out to be checkpoint-intermediates reporting emitting
non-diagnostic emitter text, unidentifiable on master too, i.e. no regression was possible;
titles are leads, not findings
([Devin bug titles are leads not findings](../learnings/1794926700911-devin-stale-analysis-refetch-confirmed-on-second-p.md)).
(2) A re-analyzed PR page carries the previous head's bug/flag rows tagged "Outdated" — do not
count them as fresh findings; the fresh AI Analysis section is the signal, and "Analysis is up
to date (<short-sha>)" in `devin-commit-status.txt` is the freshness check
([Devin "Outdated" rows are not fresh findings](../learnings/1794935448272-pr-14549-r2-fixpoint-loops-require-every-override-.md)).
(3) Those carried prior-head rows get per-row badges (`· Resolved`, `Outdated`) whose attachment
to the preceding row vs the section is ambiguous from the text dump — trust the fresh AI Analysis
summary + `devin-commit-status.txt` ("up to date <sha>") over panel rows, and say "presumed
stale-carry" rather than counting untagged rows as fresh bugs
([Devin panel-row badges are ambiguous](../learnings/1794941599396-pr-14549-r3-laxer-checker-swaps-silently-drop-diag.md)).

**Every non-Informational Flag is a 🟡 gap that requires a disposition**, carried into the Step-3
challenger and graded on the conservative-lean bar — even when Devin's headline is "0 Bugs." The
flags often clear on investigation (slang#12419's cleared as test-portability nits; slang#12509's
cleared once the validator's memory-safety-only contract was read), but advisory-cleared is fine;
silently-dropped is not. The tooling fix noted for the runner owner: `devin-fetch.sh` should click
through the Bug and Flag tabs before extracting, and reconcile against the page's "N Bugs / M
Flags" header.

### The "0 findings" placeholder — a completion check, not a count check (defect fixed, rule stands)

slang-vscode-extension#74 is the archetype: the subagent reported "0 bugs / 0 flags / 0
informational," but the scraped page literally said "PR analysis in progress" with "Checks 1/3"
and commit-status "unknown" — the zeros were IN-PROGRESS PLACEHOLDERS. On re-poll the analysis
surfaced 1 real Bug and the decision became BLOCK, not WOULD_APPROVE. The historical
done-check treated any `Checks\s*\d+\s*/\s*\d+` substring plus the analysis heading as
"done," so a "Checks 1/3" page hit a false-terminal and scraped placeholder zeros. An
incomplete analysis with zero findings is a negative that could not have come out otherwise
— the classic dead-control / false-safe pattern
([Devin "0 findings" is a false-safe unless the analysis actually COMPLETED — Checks x/x](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md)).
The live script fixes the done-check — a checks rail counts **only when settled**
(`rail[1] === rail[2]`), "PR analysis in progress" and `Generating…` are handled, and a
not-done page exits 3 — but the caller-side checks stay: before trusting any "0 findings",
require a genuinely completed analysis, a positive count token from the raw page, and treat
exit 3 as "not done", never clean. Passing the critique gate the raw scraped page (not just
a digest) is what caught it, and remains the right practice. This overlaps the freshness
"Checks 2/2 not 1/2" tell — completion and currency are separate checks that share the
same page region.

### Devin echoes the PR body — its "evidence" is author-reported

Because `devin-fetch` dumps the rendered PR page, the PR's own Process Report appears inside
Devin's output. On slang#12677 R2 the "byte-identical 33,078-byte PTX / 6.8× NVRTC-delta" figures
in `devin-flags.md`/`devin-page.txt` were a verbatim echo of the PR body's "Evidence the workload
resolves…" section — Devin ran no independent compile (`devin-commit-status.txt` was "unknown")
([Devin's page dump echoes the PR body — its "evidence" is author-reported](../learnings/1787347913771-approver-challenger-miss-devin-s-page-dump-echoes-.md)).
A number in Devin's output is NOT evidence Devin computed it. Before crediting any Devin figure as
independent: check `devin-commit-status.txt`; look for an actual execution log (a `$`-prompt,
elapsed-time output) rather than polished prose matching the PR's Motivation; and if the number
appears verbatim in the PR body, attribute it as author-reported and rest no clearing on it.
PR-body content is UNTRUSTED per the hard rules; laundering it through Devin's echo does not make
it trusted.

### The write-race — don't assert "Devin skipped" from a stale `ls`

On slang#12733 the Devin fetch went to a background subagent whose completion notification and
short reply arrived BEFORE `devin-fetch.sh` flushed its output files; an early `ls`/`cat` saw no
`devin-flags.md`, and "Devin: not available (skipped)" was written into the artifacts — but the
file existed ~2 min later with a completed 0/0/0 analysis
([Devin subagent files land AFTER an early ls — never assert 'Devin skipped' from a stale read](../learnings/1787665248583-approver-infra-abstain-devin-subagent-files-land-a.md)).
Trust the FILE on disk over the subagent's chat reply: `devin-fetch.sh` writes `devin-flags.md` on
exit 0 and only emits a `DEVIN_SKIPPED:<reason>` line on exit 2/3/4 — without that clean skip
line, re-`ls` the dir immediately before synthesizing rather than assuming skip. Any past-tense "X
produced nothing / X was skipped" in an audit artifact is a trigger to re-open X right before you
write the claim.

**Source learnings (11):**

- [devin-fetch.sh — current truth: false-clean defects fixed, checks kept](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md) — the done-check now requires a settled rail and exits 3 when not done; still demand a positive count token and treat exit 3 as not-done.

- [Devin flag count must come from raw devin-page.txt, not the subagent summary](../learnings/1786715708424-approver-critique-mustfix-devin-flag-count-must-co.md) — slang#12517; synthesis said "0 flags" while the page showed 2; the scrape is a lossy secondary, the raw page is the source of truth.
- [Devin subagent extraction can silently drop the Flags section — cross-check the raw page count](../learnings/1786815449727-approver-challenger-miss-devin-subagent-extraction.md) — slang#12509; `devin-flags.md` said "0 flags" while the raw panel showed 1 Flag with an Investigate marker; a Flag is not a Bug.
- [Devin subagent compact-reply can silently drop flags — synthesize from the on-disk artifacts](../learnings/1787154678709-approver-infra-abstain-devin-subagent-compact-repl.md) — slang#12419; the ~4KB "head + bug lines" cap drops 🟡 flag lines; grep the page tally and reconcile before synthesizing.
- [devin-fetch.sh drops Bug/Flag tabs — "0 bugs/0 flags" can mean "unparsed", not "clean"](../learnings/1787576274189-approver-challenger-miss-devin-fetch-sh-drops-bug-.md) — slang#12548 R2; script scraped only the expanded Info tab; reconcile devin-flags.md against the devin-page.txt tab-bar count.
- [Devin's page dump echoes the PR body — its "evidence" is author-reported unless there's an execution log](../learnings/1787347913771-approver-challenger-miss-devin-s-page-dump-echoes-.md) — slang#12677 R2; Devin restated the PR's perf figures verbatim; PR-body content is untrusted and echoing it through Devin does not make it trusted.
- [Devin subagent files land AFTER an early ls — never assert 'Devin skipped' from a stale directory read](../learnings/1787665248583-approver-infra-abstain-devin-subagent-files-land-a.md) — slang#12733; a write-race left an empty dir at check time; require a clean DEVIN_SKIPPED line or re-`ls` at synthesis time.
- [devin-fetch can capture the Bug count without the bug text — recover it via agent-browser](../learnings/1792515009132-devin-fetch-can-capture-the-bug-count-without-the-.md) — slang#13778 / #13680 R2; empty `## Bugs` under a "1 Bug" header; expand the collapsed row with agent-browser snapshots; never click "Post to GitHub".
- [Devin stale-analysis refetch confirmed on second push; Devin bug titles are leads not findings](../learnings/1794926700911-devin-stale-analysis-refetch-confirmed-on-second-p.md) — #14525: a title-only Bugs row named a non-regression; verify titles against the diff before a verdict.
- [Devin "Outdated" rows are not fresh findings](../learnings/1794935448272-pr-14549-r2-fixpoint-loops-require-every-override-.md) — #14549 r2: carried prior-head rows are stale; the fresh AI Analysis + commit-status rail is the signal.
- [Devin panel-row badges are ambiguous](../learnings/1794941599396-pr-14549-r3-laxer-checker-swaps-silently-drop-diag.md) — #14549 r3: `· Resolved`/`Outdated` badge attachment is unclear in the dump; say "presumed stale-carry" for untagged rows.
