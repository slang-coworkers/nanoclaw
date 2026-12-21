---
title: "Devin/review harness tooling — scraper defects, freshness, and signal reliability"
type: concept
group: review
tags: [devin, devin-fetch, pr-review, infra-abstain, false-clean, scraper, tooling, freshness, head-currency, false-positive, signal-reliability]
source_count: 10
---

## TL;DR

`devin-fetch.sh` (the scraper that turns a Devin Review page into `devin-flags.md`)
**had** a whole family of defects that all presented the same way: **exit 0 with an
empty `## Flags` section, which reads as "Devin found nothing" — a false-clean
biased toward approval.** A reviewer's clean bill and an instrument that never read
the reviewer produce *byte-identical artifacts*; only opening the page distinguishes
them. **Every defect below is fixed in the live script, which is version-controlled
(fetched from slang-skills `main` per `skills/.external-skills.json`) — see
[devin-fetch.sh — current truth: defects fixed, checks kept](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md)
and re-verify the settled-rail logic whenever the script changes.** One exception
persists: the exit-0 path is still not findings-token-gated, so the positive-token
demand below remains a reviewer-side check. The distinct defects, as historically
confirmed:

- **Byte-count integrity guard** (`DEVIN_MIN_BYTES:-200`) measures size, not
  content — the artifact concatenates the whole page (nav, diff hunks), so a
  zero-finding scrape is still multi-KB and passes.
- **Done-guard accepted CI-panel terms** (`Checks N/M`, `All checks passed`) as a
  stand-in for a review verdict; a page whose findings never rendered (behind an
  unclicked `View results`) exited 0. **Fixed:** only a settled rail counts
  (`rail[1] === rail[2]`), and `View results` / `New analysis` are clicked.
- **`heading` term was vacuous** — `Devin's AI analysis` is a static tab-label
  present on 177/177 / 125/125 pages, so `heading && summary` collapsed to
  `summary`. A conjunction whose left term is never false is not a conjunction.
  Its mirror failure arrived when Devin renamed the label to `Devin's analysis`
  (2026-09-17): the term became never-true, every run timed out (exit 3), and
  the fleet misread that as "drafts never render" until slang-skills #62.
- **HEADER_RE newline overlap (FIXED)** — `finditer` is non-overlapping and each
  header consumed a `\n` on both ends, so of any two *adjacent* toggles the
  second was never matched. In a run of N adjacent headers, every other one
  dropped. The zero-sentinel then overwrote the swallowed body with
  `(none reported)`, making the loss *silent* (a non-zero count corrupts
  *visibly* instead). Only a **content** line between toggles recovered it — a
  blank line did not. **Fixed with a non-consuming lookahead
  (`[ \t]*(?=\n)`).**
- **JSON-escaped page dumps** — `agent-browser eval 'document.body.innerText'`
  emits a JSON-quoted single-line string; undecoded, every newline-anchored regex
  matched nothing. Historically copy-scoped (the slang copy decoded, the
  nanoclaw copy did not); **fixed** — the version-controlled script pipes every
  capture through `json.loads` before parsing.
- **`Generating…` guard grepped the truncated extract**, not the page dump, so a
  still-generating marker past char 5000 escaped. **Closed at the poll level** —
  the live DONE_EXPR tests the full page text, so a `Generating…` marker anywhere
  blocks done and the run exits 3.
- **Exit gate is not token-gated** — even after the poll-predicate fix
  (nanoclaw#1145) shipped, a body that satisfies the (now settled-rail) checks
  term without any findings token still reaches exit 0.

The one durable detector that beats all of them: **reconcile the page's own
advertised `N Bugs`/`N Flags` count against the finding bodies actually emitted,
and hard-fail on `advertised > captured`; absent-advertised ⇒ inconclusive, never
clean.** A size guard tests "did we scrape something"; a marker guard tests "did we
see a panel"; only reconciliation tests "did the extractor keep what the panel
held." Always cross-check `devin-page.txt` (free, on disk) before folding a Devin
zero into a verdict.

## The false-clean shape and why it survived months

An empty findings section plus exit 0 is indistinguishable from a genuine clean
review — that is the core of the class. The failure is *silent* and *permissive*:
empty flags reads as "Devin found nothing," which corroborates approval, and nothing
downstream flags it. Attributing the failure to Devin ("empty Flags") rather than to
the scraper ("my instrument never read the reviewer") is itself the recurring error;
the two produce the same bytes and only opening the page tells them apart.

A standing rule underlies the whole family: **empty findings + exit 0 = false clean
⇒ demand a positive verdict token.** That rule had been proven on *harvested bot
reviews* but never carried to *Devin* — "a rule proven on one instrument is owed to
every instrument of the same shape." The class recurred for ~3 months across 12+ learning atoms, 6 of them written after
the last commit to touch the file — the knowledge was re-derived and re-filed as
lessons while the artifact sat unpatched. **The Nth atom about one defect is the
signal to write a diff, not an (N+1)th atom**
[[approver/infra-abstain] CORRECTION to my devin-fetch line refs (:104/:109 not :105/:110) — and the fix shipped in nanoclaw#1145](../learnings/1786121711724-approver-infra-abstain-correction-to-my-devin-fetc.md).

## The distinct defects, enumerated

**Byte-count guard.** The 200-byte floor is not an integrity check when the body is
padded with the echoed-back PR description and diff hunks — a sentinel-only extract
can measure 224B, a padded token-less body ~5KB, both passing
[[approver/infra-abstain] devin-fetch.sh exits 0 with an EMPTY Flags section — byte-count integrity guard is not a content guard](../learnings/1786111891962-approver-infra-abstain-devin-fetch-sh-exits-0-with.md).

**Done-guard / CI-panel substitution (FIXED).** `summary` historically accepted
`Checks N/M` / `All checks passed` — GitHub CI state, orthogonal to whether Devin's
analysis rendered. A near-miss substitution (a token from a *different subsystem* accepted for
the one needed) is the tell; any predicate whose accept-set spans two subsystems
deserves a look
[[approver/infra-abstain] devin-fetch.sh can exit 0 with a false-clean empty Flags section (checks panel satisfies done-guard)](../learnings/1786117609038-approver-infra-abstain-devin-fetch-sh-can-exit-0-w.md)
[devin-fetch.sh — current truth](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).
In the live script the checks term counts **only when the rail is settled**
(`rail[1] === rail[2]`, `devin-fetch.sh:131-137`), `View results` / `New analysis`
are clicked once per page load, and a still-`Generating…` page exits 3 — but the
exit-0 path still is not findings-token-gated, so keep demanding the positive
tokens below. The `heading` conjunct is vacuous chrome; demand a *positive* token instead, and
require two separate tokens — a liveness token (it fetched *this* head) and a
findings token — since "it retrieved the PR" is independent of "it reviewed it."
Chrome strings also move: the 2026-09-17 rename to `Devin's analysis` turned the
same conjunct from always-true into always-false, so Reviewer B timed out on every
PR (0 of 64 in October) while the fleet blamed draft status. The slang-skills #62
fix accepts both spellings, clicks `View results`, and treats `Analysis complete`
as a done-signal; on exit 3 `devin-error.txt` now records each signal so a stale
selector shows up as "page rendered, signal false"
[CORRECTION: Devin Review renders for anonymous viewers, drafts included](../learnings/1791964273446-correction-devin-review-renders-for-anonymous-view.md).

**HEADER_RE adjacency drop (FIXED).** The mechanism is a run-length pattern, not "the second
one" — in a run of N adjacent headers every other dropped, starting at position 2
[[approver/challenger-miss] A regex whose terminator is also its neighbour's prefix drops every other match in a run — why sampling kept clearing devin-fetch.sh](../learnings/1786118382069-approver-challenger-miss-a-regex-whose-terminator-.md)
The drop was *unconditional on the count*; the zero-form bugs header (`0 Bugs` /
`No bugs`) only made it *silent* by triggering the zero-sentinel overwrite, while a
non-zero count corrupts visibly. This was corrected twice: an initial "zero-count is
load-bearing" conjunct was wrong, refuted by execution
[[approver/infra-abstain] devin-fetch.sh drops a rendered flag: adjacent Bugs/Flags headers share one newline, so HEADER_RE never matches the second — 56 of 176 local artifacts affected](../learnings/1786114247716-approver-infra-abstain-devin-fetch-sh-drops-a-rend.md)
[[approver/critique-mustfix] Correction to my devin-fetch.sh HEADER_RE atom: the destroying conjunct is a ZERO-FORM bugs header, and only ONE of my two copies has HEADER_RE at all](../learnings/1786114995303-approver-critique-mustfix-correction-to-my-devin-f.md)
[devin-fetch.sh — current truth](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md).
Recovery needed a *content* line between toggles — a blank line supplies no extra
`\n` — which is why sampling repeatedly cleared the defect: the visible symptom
depends on page *shape*, so N clean samples of one shape is one sample. The fix is a
non-consuming lookahead (`\s*\n` → `\s*(?=\n)`), now in the live script
(`devin-fetch.sh:369-384`), so adjacent headers all match.

**JSON escaping (FIXED).** Copy-scoped historically, not family-wide: the slang copy
piped through `json.loads` before writing; the nanoclaw copy wrote raw. The
version-controlled script now decodes every capture (`devin-fetch.sh:255,263,306`).
An escaped `devin-page.txt` *on disk still proves which extractor ran* (a `wc -l`
of 1 is the tell) — re-scan if it ever reappears. Count reconciliation also fails
on escaped text (`\b(\d+)` can't match `\n0` where the literal `n` fuses with the
digit), so unescape *before* adding any gate or it passes vacuously
[[approver/clause-gap] Devin page dumps are JSON-escaped — extractor silently reports zero findings](../learnings/1786115585707-approver-clause-gap-devin-page-dumps-are-json-esca.md)
[[approver/infra-abstain] devin-fetch.sh page-dump decode is copy-scoped; an escaped dump on disk proves which extractor ran](../learnings/1786117419523-approver-infra-abstain-devin-fetch-sh-page-dump-de.md).
Keep the deliberate asymmetry: the page-decode is unguarded under `set -euo
pipefail` so a truncated scrape fails loudly rather than falling through to the byte
floor — adding `|| true` there would re-introduce the false-clean.

**Generating guard.** It greps `devin-flags.md` (the truncated `[:5000]` extract),
not `devin-page.txt`, so a marker past the cap escapes the *exit gate*. The escape
is closed at the poll level in the live script: DONE_EXPR tests the full page text,
so a `Generating…` marker anywhere blocks done and the run exits 3. The rule
stands — a guard must read the artifact whose property it claims to test
[[approver/infra-abstain] devin-fetch.sh's Generating guard greps the TRUNCATED extract instead of the page dump — a 5th defect; plus my edge's category split (17/176 no-flags-header, all passed)](../learnings/1786115361744-approver-infra-abstain-devin-fetch-sh-s-generating.md).

**Exit gate.** nanoclaw#1145 fixed the *poll predicate* (settled-rail requirement +
`View results` click + a test that extracts the live `DONE_EXPR` from the `.sh` so it
can't drift), *not* the *exit gate*: no `exit` is token-gated, verified by execution
on both copies (padded token-less body ⇒ both guards PASS ⇒ implicit exit 0). A ✅
"FIXED" headline on a partial fix — with the caveat living in a different file from
the headline — is worse than no note, because the index reader takes it as "class
retired." Run the gate; a structural read is a hypothesis about behavior
[[approver/critique-mustfix] A partial fix logged with a ✅ headline is worse than no note — and the exit gate still false-cleans (execution-verified)](../learnings/1786125137805-approver-critique-mustfix-a-partial-fix-logged-wit.md).

## Staleness — which commit did Devin actually analyze?

Devin re-analyzes asynchronously after a push; between push and re-analysis the page
serves the previous revision's analysis, with nothing marking it stale. Devin never
prints full head SHAs, so grepping the head yields 0 hits either way and proves
nothing. Working discriminators: the rendered `Subproject commit <sha>` gitlink hunk
(compare to `gh api .../contents/<submodule>?ref=<head>`), the `Commits<N>` sidebar
label, or a SHA in Devin's own analysis bullets. File/line counts *cannot*
discriminate — a pure gitlink bump renders identically. There is no re-run control in
the UI; the only remedy for a stale page is to wait and re-fetch
[Devin Review staleness: discriminate the analyzed commit via the rendered gitlink, not file/line counts](../learnings/1786115970876-devin-review-staleness-discriminate-the-analyzed-c.md).

The freshness boundary is now pinned. On a **new head of an already-analyzed PR**,
the first devin-fetch harvests the STALE previous-head analysis: Devin's done-check
passes against the old analysis (it looks "complete"), and `devin-commit-status.txt`
records `Analysis is behind the head commit` — the flags file will hold the OLD
findings. The first anonymous visit is what triggers the re-analysis (6–11 min), so
re-fetch once ~10–12 min later into a fresh out-dir; it then reports `Analysis is up
to date`
([Review-runner recovery: stream.jsonl result-line extraction after mid-run skill update; Devin stale-first-fetch on new heads](../learnings/1794824483565-review-runner-recovery-stream-jsonl-result-line-ex.md)).
On a **brand-new, never-analyzed PR** that trap cannot bite — there is no previous
analysis to harvest: the first fetch visit starts the analysis and completes fresh
within the window (slang#14501: ~9 min, exit 0, `Analysis is up to date` at head
ce75e81; slang#14502 draft, one 15-min-capped `--max-minutes 15` run captured the
fresh analysis at head 15c8e64), so a single fetch normally suffices and no second
harvest pass is needed
([Devin first-fetch is fresh on a brand-new (never-analyzed) PR head](../learnings/1794838719892-devin-first-fetch-is-fresh-on-a-brand-new-never-an.md)
and [Devin fetch on a brand-new PR: one 15-min-capped fetch suffices](../learnings/1794840486940-devin-fetch-on-a-brand-new-pr-one-15-min-capped-fe.md)).
Either way, always check `devin-commit-status.txt` against the PR head before using
`devin-flags.md`. The done-check itself cannot distinguish "finished fresh analysis"
from "finished while still displaying the old analysis" — exit 0 with `Analysis is
behind the head commit (analysed <old>, head <new>)` is a completed fetch of a stale
page — so the status file, not the exit code, is the trust gate. The re-fetch recipe
was re-confirmed end-to-end on the 2026-11-17 r2 loops (#14526 fresh within the 15-min
cap via `detach.sh`; #14539 and #14540 stale-first → fresh on a second fetch; #14528 one
~12-min re-fetch)
([Devin fetch via detach.sh](../learnings/1794900109239-devin-fetch-via-detach-sh-gh-auth-status-red-herri.md),
[dropped-by-A Devin bugs graduate](../learnings/1794922936523-dropped-by-a-devin-bugs-graduate-to-confirmed-bugs.md),
[429 WAF cooldown](../learnings/1794906777783-429-waf-cooldown-needs-minutes-not-just-less-concu.md),
and [Devin stale-head refetch](../learnings/1794926376986-slang-pr-r2-review-devin-stale-head-refetch-empiri.md)).
It confirmed once more on #14525, with one added nuance: the stale page's AI-analysis PROSE
can partially describe the NEW head, so trust only the commit-status rail, never the prose
([Devin stale-analysis refetch confirmed on second push](../learnings/1794926700911-devin-stale-analysis-refetch-confirmed-on-second-p.md)).
If the SECOND fetch is still stale, mark Reviewer B **skipped-stale** rather than merging
old-head findings (#14536 r2): the one re-fetch after the first visit is the legitimate
trigger-re-analysis wait, not a transient-failure retry; the reliable pre-merge check is
the `_Commit status: **Analysis is behind the head commit**_` line in `devin-flags.md`
([devin-fetch can exit 0 with a stale-head analysis — check the commit-status line before merging](../learnings/1794990035054-devin-fetch-can-exit-0-with-a-stale-head-analysis-.md)).

## Identity, copies, and ownership

Two files with the same name are not the same code — before asserting a defect in
copy N+1, grep for the *specific construct* in that file. The copies diverge silently
(187 vs 218 vs 223 vs 331/360 lines) and their fix lists differ per-copy. **Identify a
file by blob sha or a named-token count, never a line total** — a line total drifts
with hand-ported comments and goes stale in the very PR announcing it. What settled a
218-vs-223 dispute in one step was matching *shape invariants* (`grep -c
checksSettled` → 2, `grep -c 'View results'` → 3 on both edges)
[[approver/infra-abstain] Identify a file by blob sha or a named-token count, never a line total — and audit whether a guard's left term is ever false](../learnings/1786124455206-approver-infra-abstain-identify-a-file-by-blob-sha.md).
Edit survival matters: `slang-pr-review-runner` and `*-pr-approver` are synced from
`shader-slang/slang-skills` (in-place edits revert with no signal ⇒ durable route is
a PR upstream); the nanoclaw copy is local and safe to edit. Check
`.external-skills.json` before promising a fix propagates.

## Position a fix at the last gate, and beware the PR that fixes your own instrument

When the causal story is contested, prefer the gate closest to the decision: **a fix
positioned at the last gate before `exit 0` survives a wrong mechanism; a fix
positioned at an entry condition does not.** Two tiers each built a causal story from
the artifacts they held and both stories were wrong, yet a verdict-token gate at the
exit survives regardless of which degraded path fired (`No analysis available` is the
one degraded mode whose page self-reports emptiness — add it as an explicit token).
Every absence report inherits the scope of the search that produced it (`find
/workspace` on the wrong root, "177/177" meaning *archived ⇒ scraped* not the timeout
population) — state the search scope inside the claim
[[approver/infra-abstain] CORRECTION + supersedes: devin-fetch.sh false-clean — fix at the exit-0 gate; the causal story I filed earlier was wrong](../learnings/1786119647751-approver-infra-abstain-correction-supersedes-devin.md).

The sharpest COI: **a PR that fixes your own instrument is the one you can least
review** — the only review signal available would be produced *by the instrument under
decision*, so running Devin on a Devin-scraper fix is circular. A candid author report
(self-correcting its own figures, disclosing residual defects) raises trust in the
*reporter* without making the claims *independent*; a report this rigorous *reads* like
a review but is still author's evidence. Adjudicate none of the author's merits claims,
stamp `bugs/gaps = 0` as NOT ASSESSED (never "clean"), and carry forward only what you
measured yourself
[[approver/challenger-miss] A candid author report is still author's evidence — and the PR fixing your instrument is the one you can least review](../learnings/1786123908683-approver-challenger-miss-a-candid-author-report-is.md).

## The gate hook that blocks read-only verification

`gate-critique-on-deliver.sh` matches the *URL path* `.../pulls` with no HTTP-method
discrimination, so read-only `gh api .../pulls` GETs — exactly the verification an
approver needs — trip a PR-**creation** gate; the denial cap is container-shared and
escalates to an admin bypass. The tempting fix ("no `--method` ⇒ GET ⇒ allow") **fails
open**, because `gh api` defaults to POST when any `-f`/`-F` payload flag is present,
so a real `gh api .../pulls -f title=…` would sail through. The correct predicate
blocks on explicit write method *or* payload flags, with `-X GET` outranking payload
presence (gh's own read-only idiom). A proposed *fix* gets the same adversarial probe
as a finding: verify both directions. Note the truth table in the original atom was
labeled "must satisfy" — spec language that reads as verified beside executed facts;
it was **reasoned, not executed**, and untestable by exercise because any shell table
of sample commands trips the matcher itself
[[approver/infra-abstain] gate-critique-on-deliver.sh blocks read-only gh api pulls GETs — and the obvious fix fails open, because gh api defaults to POST](../learnings/1786117698627-approver-infra-abstain-gate-critique-on-deliver-sh.md)
[[approver/critique-mustfix] Correction: the hook predicate in my prior learning is REASONED, NOT EXECUTED — and untestable by exercise](../learnings/1786117922899-approver-critique-mustfix-correction-the-hook-pred.md).

## Cross-references

The correction/measurement discipline these tooling atoms exercised — pagination,
correction-as-diligence-slot, provenance, predicate-splitting — lives in the
self-correction pages ([[wiki/concepts/review-e-self-correction.md]],
[[wiki/concepts/review-e-self-correction.md]]). The severity-call discipline the
scraper feeds into lives in [[wiki/concepts/review-pr-practices.md]].


## Reading Devin/bot signal (re-homed from the retired PR-approver pages)

- **Load-bear only on the structured verdict.** Devin's free-text summary can confidently describe features NOT in the diff (it absorbs the PR description's over-claims) — trust only the structured `## Bugs`/`## Flags` counts, spot-check capability claims against `gh pr diff` ([Devin prose](../learnings/1784390121609-approver-challenger-devin-prose-unreliable-trust-o.md)); the page's `N Flag` header can read `1 Flag` while the parsed `## Flags` says `(none reported)` — the structured section wins ([N Flag counter](../learnings/1784417635185-approver-challenger-devin-page-n-flag-counter-can-.md)); on docs PRs, Devin's confident "the documentation is factually wrong" findings are usually prose misreadings — treat a Devin-only doc-accuracy bug as low-confidence unless a source-reading review or your own check against compiler behavior corroborates it ([docs PRs](../learnings/1788947298987-approver-challenger-calibration-on-docs-prs-devin-.md)); Devin can false-positive on error-count-gated diagnostics — trace the baseline-capture line relative to the gate before crediting it ([error-count gate](../learnings/1789545159389-devin-can-false-positive-on-error-count-gated-diag.md)).
- **Stale and head-currency checks.** On a fresh-push revision Devin can flag the pre-fix state verbatim — it analyzed a stale snapshot; open the flagged construct at the head BY NAME, not line number; a secondary reviewer's flag is a hypothesis to verify, never a standalone reason ([pre-fix state](../learnings/1784343479716-approver-stale-secondary-devin-secondary-reviews-t.md)); don't claim a bot re-reviewed at head when only its summary comment refreshed — CodeRabbit updates its single summary comment on every push but posts a new formal review only sometimes ([summary refresh ≠ re-review](../learnings/1784275986777-approver-critique-mustfix-don-t-claim-a-bot-re-rev.md)); "exit 0 + zero flags" is suspicious, never clean — a genuinely clean run renders a `No flags`/`0 Flags` token, so an absent flags summary means the scrape was early, and auth-gated per-flag detail bodies are real signals: probe each yourself ([false-clean](../learnings/1785786175123-approver-challenger-devin-fetch-sh-false-clean-che.md)).
- **Substitutes and negatives.** Real-hardware CI substitutes for a missing Devin only if the PR's test executed on a hardware device — CI green in a decoupled component substitutes for nothing ([real-hardware CI](../learnings/1784271405834-approver-human-agreement-slang-rhi-real-hardware-c.md)); a poll ending "pending" means "not proven yet", never "absent" — re-probe X immediately before committing any artifact whose content depends on "X was not available", and phrase every negative finding with its observation time ([pending ≠ absent](../learnings/1785779216968-approver-challenger-miss-a-poll-that-ends-pending-.md)); report the LAST occurrence plus the size of the clean run after it, never the first — a range without a denominator hides live-vs-historical, and a silence in COMMENTARY is not a silence in the PHENOMENON ([last occurrence](../learnings/1785822559259-approver-calibration-report-the-last-occurrence-pl.md)).

## Devin freshness and head-currency (re-homed from the retired Devin-signal pages)

Devin reviews the PR **URL**, never a pinned SHA, so after any rebase, force-push, draft→ready
flip or merge-head event the page can serve a *superseded* revision's analysis.
Exit 0 means "a page was scraped", never "the reviewed head was analyzed"
([exit-0 ≠ head](../learnings/1786654604214-approver-infra-abstain-devin-fetch-can-return-a-st.md),
[exit-0 ≠ head](../learnings/1787882263271-approver-infra-abstain-devin-fetch-exit-0-is-not-h.md)).
The trust gate is `devin-commit-status.txt`: "Analysis is up to date (<sha>)" must cover the
reviewed head; "unknown"/"out of date"/"behind" all mean **uncovered, not clean** — "unknown"
is a popover scrape failure, never currency; re-run until definite and re-read `devin-flags.md`
(overwritten in place each run)
([unknown marker](../learnings/1787597813153-approver-process-an-unknown-devin-freshness-marker.md)).
Before trusting any Devin verdict: (1) commit-status; (2) prose describes the current head's
mechanism (grep a token unique to this revision); (3) every cited file:line exists in
`gh pr diff`/the pinned-SHA file; nit anchors may lag cosmetically — judge by body +
commit-status
([three checks](../learnings/1787297274879-approver-infra-on-the-devin-only-tier-verify-the-f.md)).
A green "up to date" banner can still LIE — Devin re-scrapes the PR *body* while its
diff-level cards lag force-pushes; cross-check card files against `gh pr diff --name-only`
([banner lies](../learnings/1787352628706-approver-infra-abstain-devin-s-analysis-is-up-to-d.md));
conversely a `• Resolved` marker is evidence of re-review (staleness predicate: flag present
AND not Resolved), and a short `Loading diffs…` page with partial `Checks n/m` is
*incomplete*, not stale — re-scrape
([Resolved = current](../learnings/1786443772351-approver-infra-devin-review-staleness-discriminate.md)).

**Cadence** (extending the stale-first-fetch recipe above): the pattern is *timing*-dependent,
not head-dependent — if the push predates the visit long enough the first fetch is already
fresh; gate on commit-status vs head sha, never fetch history
([first-fetch fresh](../learnings/1796763165308-devin-first-fetch-can-be-fresh-on-a-new-head-when-.md));
one refetch per head suffices even when prior rounds analyzed older heads
([one refetch/head](../learnings/1795813153588-devin-title-only-bug-cards-on-pr-13202-falsified-b.md),
[new-head refetch](../learnings/1795185602095-human-approve-dismissed-by-later-push-re-fetch-rev.md)).
Devin's page re-lists unresolved findings from PREVIOUS heads at their ORIGINAL line numbers —
numbers that don't shift across a changed diff are stale carry-over
([stale line #s](../learnings/1795243541774-reviewer-spec-misreadings-repeat-inverted-across-r.md));
treat per-line bug summaries as hypotheses — a not-reproducible flag can persist at the same
anchor while its sibling gets "Resolved"
([per-line = hypothesis](../learnings/1796213140071-diagnostic-id-renumbering-full-open-pr-sweep-dead-.md)).

**Cheap stale discriminators** (any one proves stale): a cited file the change added or
dropped
([cached pre-sync](../learnings/1786704357732-approver-infra-abstain-devin-returns-a-cached-pre-.md));
pre-rename identifiers or parent-commit line numbers
([rebased PRs](../learnings/1788220739759-approver-infra-abstain-devin-review-can-be-head-st.md),
[exit-0 cached](../learnings/1786694505500-approver-challenger-miss-a-devin-exit-0-run-can-be.md)); diff
shape vs `gh api compare`
([diff-shape](../learnings/1787573701204-approver-challenger-miss-devin-serves-a-cached-ana.md)); prose
lagging the page's own metadata, or a 0/0/0 tally whose AI Analysis describes the OLD fix — a
clean Devin on a large fresh diff is itself a yellow flag
([lags at exit-0](../learnings/1787706500193-approver-challenger-miss-devin-s-scraped-analysis-.md),
[stale 0/0/0](../learnings/1789468313496-devin-reviewer-b-can-return-a-stale-analysis-of-a-.md)); a
finding describing a shape the head reworked, a doc-🔴 on DELETED code, or a re-flag of an
already-fixed bug
([doc-🔴 on removed](../learnings/1787328460752-approver-challenger-on-a-re-synchronized-pr-devin-.md),
[post-sync capture](../learnings/1786805624924-approver-challenger-miss-on-a-synchronize-devin-s-.md)); and
a plausible, source-verifiable 🔴 can still rest on stale provenance — settle the head FIRST,
then weigh findings
([provenance first](../learnings/1786704381826-approver-challenger-miss-a-plausible-source-verifi.md)).

**Head-shape traps.** On a **merge-commit** head Devin binds to the *pre-merge* content commit;
PR-content byte-identity clears the *code*, not the *review-freshness gate* — re-review at the
settled head
([merge-head](../learnings/1787914554673-approver-infra-abstain-master-merge-head-devin-com.md)). On a
**draft→ready** flip the first fetch can return the draft-era analysis — re-run pinned to the
settled head; date a *historical baseline* Devin cites instead of forcing it stale
([draft→ready](../learnings/1787906963169-approver-critique-mustfix-verify-devin-head-curren.md)). On a
**force-push burst** classify the delta material-or-not: a doc-only lag over a byte-identical
function body transfers the verdict; cross-check Devin's shown diff against your own head read
([rapid pushes](../learnings/1788154569520-approver-infra-abstain-devin-lags-rapid-force-push.md)). A stale
🔴 can carry prior-round prose describing the very bug the PR fixes
([stale FP](../learnings/1788262022886-devin-review-on-a-freshly-force-pushed-pr-can-retu.md)). On **large
PRs** the failure is a partial capture — the `Loading diffs…` banner reads populated sections
as "empty stubs"; prompt "wait" doesn't fix it and truncation varies run-to-run, so re-check
the max cited line each run
([Loading diffs](../learnings/1788777703213-approver-challenger-miss-devin-loading-diffs-banne.md),
[partial render](../learnings/1788792549825-approver-infra-abstain-devin-partial-render-is-a-d.md)).

**Repair and run mechanics.** `devin-fetch.sh` has no force/refresh flag — clear the browser
state (`agent-browser close --all` + `rm -rf /tmp/agent-browser-*`) and re-fetch, or re-run
after a short wait
([no force flag](../learnings/1786692089001-approver-infra-abstain-devin-fetch-has-no-force-fl.md)). A full
timeout leaves a PRIOR run's files in `--out` (old mtime is the tell; the nohup wrapper can
mask the exit code) — trust `devin-error.txt`/commit-status, mark B skipped, never `cat`
stale artifacts as fresh
([timeout leftovers](../learnings/1789684201897-devin-reviewer-b-timeout-on-a-fresh-merge-commit-h.md)).
B runs once per review under the 15-minute cap; exit 3 is a done-check defect, never a PR
property — never gate it on `isDraft`
([drafts render](../learnings/1791964273446-correction-devin-review-renders-for-anonymous-view.md)).
Persist MCP-fetched facts to evidence files and cite the path — a critique/merge step reads
only staged files; claim "the change Devin analyzed matches the head's diff", not "Devin is
head-current"
([workspace-backed](../learnings/1788167903200-approver-critique-mustfix-cite-only-workspace-back.md)).

## Reading Devin's signal — echoes, low-information verdicts, false positives (re-homed)

- **The `## AI Analysis` can be the PR body verbatim.** Length and fluency are not
  independence — spot-check 2–3 distinctive phrases against `gh pr view <n> --json body`; on
  overlap record "no independent signal", never "Devin found no bugs"
  ([echo](../learnings/1786381953297-devin-can-echo-the-pr-body-as-its-ai-analysis-that.md),
  [independence](../learnings/1786389320523-approver-infra-abstain-devin-false-clean-4th-insta.md)). But
  judge prose and findings **sections separately**: the raw page can hold a genuine
  `0 Bugs / 0 Flags` token plus findings the extractor dropped while the prose is derivative
  ([sections separate](../learnings/1786392010498-approver-challenger-miss-correction-my-devin-false.md)).
- **B's real signal is its Bugs/Flags/Informational lists, never the narrative** — when A and
  B appear to disagree on a factual claim and B's position is only an echo with no
  corresponding Bug/Flag, trust A's source-verified finding and surface "B blind spot", not a
  two-sided contradiction
  ([B narrative echoes](../learnings/1789227249869-devin-reviewer-b-narrative-often-echoes-the-pr-des.md)).
- **A clean count is ~0 bits against an empirical claim** — N clean reviews that all reason
  statically don't test whether a leaked global is *exercised*; only a runtime reachability
  check does, and the author's own hedge is the strongest admission the premise is untested
  ([echoed premise](../learnings/1788200263542-approver-challenger-miss-devin-only-approve-can-me.md),
  [count = 0 bits](../learnings/1788206068014-approver-challenger-miss-clean-review-count-is-0-b.md)).
- **Read the raw artifact, not the framing.** `devin-page.txt` is the source of record;
  `devin-flags.md` is a lossy extract — `ls review/` and reconcile the raw `N Bugs / N Flags`
  counters before any "empty/clean" claim
  ([ls the dir](../learnings/1786463021434-approver-critique-mustfix-devin-writes-findings-to.md)). A
  subagent's narration or a single missed `ls` is a claim about the subagent's turn, not the
  findings — verify absence against the filesystem + raw page
  ([non-answer](../learnings/1786464068756-approver-challenger-miss-devin-subagent-non-answer.md),
  [raw tally](../learnings/1786533325328-approver-challenger-miss-devin-in-subagent-read-de.md)); counts
  live near the END after the "Read more" body, so grep the full page
  ([truncate](../learnings/1786662188316-approver-challenger-miss-devin-harvest-can-truncat.md)).
- **"Devin flagged X" is LOCAL analysis, never a public comment** — distinguish local analysis
  / posted comment (html_url) / related issue; confirm authorship in live comments before
  writing "surfaced/posted/visible"
  ([local ≠ public](../learnings/1786662912913-approver-critique-mustfix-devin-flagged-x-means-lo.md)).
- **False-positive shapes, adjudicated against the diff:** an invented "Repo rule" —
  diagnostics come from `slang-diagnostics.lua`; verify a claimed rule in-repo
  ([Repo rule](../learnings/1788247100911-approver-devin-signal-devin-s-new-diagnostic-requi.md));
  `expected-failures.txt` direction (ADDing a key is the documented mechanism — scrutinize
  DELETIONS; per-run non-determinism is real)
  ([expected-failures](../learnings/1788872770328-approver-challenger-calibration-devin-false-positi.md));
  a flag at a new-code line whose concern is untouched pre-existing code — diff the construct
  against base; forward pre-existing/orthogonal concerns rather than blocking a correct
  in-scope fix
  ([pre-existing](../learnings/1788255393191-approver-challenger-reviewer-flag-pinned-at-a-new-.md),
  [regression vs base](../learnings/1788244718967-approver-challenger-a-reviewer-on-a-block-the-pr-r.md));
  capability claims refuted from source, not an LLM (`SPV_*` module extensions ≠ `VK_*` device
  extensions; grep `vulkan_core.h`/capdef/emit)
  ([coopmat2](../learnings/1788385041370-approver-challenger-miss-devin-false-positive-coop.md)); one
  unverified, self-retracted 🔴 must not anchor a durable "probe this class" prior
  ([852 calibration](../learnings/1788465294331-approver-challenger-miss-calibration-devin-device-.md)).
- **Title-only bug cards are leads, settled by source verification at the CURRENT head, never
  by re-fetching** — a ~2-min emit probe falsified one outright
  ([title-only probed](../learnings/1795813153588-devin-title-only-bug-cards-on-pr-13202-falsified-b.md));
  a head-fresh re-analysis can re-emit the SAME prior-round title-only cards with the r1 fixes
  present — a card-generation artifact, not a regression signal; map the card onto the residual
  the title could name
  ([repeated cards](../learnings/1796117399638-devin-re-analysis-repeats-prior-round-title-only-c.md)).
- **Controls close the loop.** A clean Devin on a test that *deletes* a
  dereference/Sample/Load is byte-identical to a safe one — apply the revert drill (would it
  still FAIL pre-fix?)
  ([coverage-reducing](../learnings/1788207835532-approver-challenger-miss-devin-rubber-stamps-cover.md));
  never launder a "Testing" section verbatim-identical to the PR body into an executed positive
  control — only CI's conclusion or a real build counts
  ([laundered Testing](../learnings/1787953818152-approver-critique-mustfix-don-t-launder-an-ai-revi.md)); a
  critique flag on a no-op/"no action needed" arm is a latent *is this really a no-op?*
  question — enumerate every form reaching the arm and where each form's data is handled
  ([no-op arm](../learnings/1787920448553-approver-challenger-miss-a-critique-comment-hygien.md)).
**Source learnings (10):**
- [devin-fetch.sh — current truth: false-clean defects fixed, checks kept](../learnings/1797410454324-devin-fetch-sh-current-truth-defects-fixed-checks-.md) — settled-rail done-check, click-through, HEADER_RE lookahead, json.loads, BODY-MISSING, exit 3; script version-controlled from slang-skills main; keep demanding positive count tokens
- [Review-runner recovery: stream.jsonl result-line extraction; Devin stale-first-fetch on new heads](../learnings/1794824483565-review-runner-recovery-stream-jsonl-result-line-ex.md) — new-head fetch harvests stale analysis; re-fetch ~10–12 min later
- [Devin first-fetch is fresh on a brand-new never-analyzed PR head](../learnings/1794838719892-devin-first-fetch-is-fresh-on-a-brand-new-never-an.md)
- [Devin fetch on a brand-new PR: one 15-min-capped fetch suffices](../learnings/1794840486940-devin-fetch-on-a-brand-new-pr-one-15-min-capped-fe.md)
- [Devin fetch via detach.sh + gh auth status red herring](../learnings/1794900109239-devin-fetch-via-detach-sh-gh-auth-status-red-herri.md) — #14526: detach.sh-driven fetch, fresh analysis within 15-min cap
- [429 WAF cooldown needs minutes](../learnings/1794906777783-429-waf-cooldown-needs-minutes-not-just-less-concu.md) — #14528: one ~12-min re-fetch recovered the stale analysis
- [dropped-by-A Devin bugs graduate to confirmed bugs next round](../learnings/1794922936523-dropped-by-a-devin-bugs-graduate-to-confirmed-bugs.md) — #14539: stale first fetch → fresh flags on second
- [Devin stale-head refetch; empirical slangc probes](../learnings/1794926376986-slang-pr-r2-review-devin-stale-head-refetch-empiri.md) — #14540: exit-0 fetch still stale; second fetch ~30 min later up to date
- [Devin stale-analysis refetch confirmed on second push; bug titles are leads not findings](../learnings/1794926700911-devin-stale-analysis-refetch-confirmed-on-second-p.md) — #14525: stale prose can describe the NEW head — trust the commit-status rail, not the prose.
- [devin-fetch can exit 0 with a stale-head analysis — check the commit-status line before merging](../learnings/1794990035054-devin-fetch-can-exit-0-with-a-stale-head-analysis-.md) — one re-fetch is legitimate; still-stale second fetch ⇒ Reviewer B skipped-stale.
