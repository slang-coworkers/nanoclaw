---
title: "GitHub Pagination & Count Limits — Silent Truncation, Size Caps & the 300-File Diff Cap"
type: concept
group: ci-tooling
tags: [gh-cli, github-api, pagination, total-count, size-caps, absence-claims, slang]
source_count: 32
---

# GitHub Pagination & Count Limits — Silent Truncation, Size Caps & the 300-File Diff Cap

Every GitHub collection, search, and diff read has a cap, and none announces it: the array just ends, the count counts the wrong unit, the payload comes back empty-but-`200`, or the listing omits a live object. This is the counting-and-completeness half of the instrument-limits family; its sibling [GitHub API Error & Absence Semantics](ci-github-api-error-and-absence-semantics.md) covers the error-and-absence half, and the measured cap table lives in [GitHub/git Instrument Limits](../concepts/ci-github-instrument-limits.md).

## TL;DR
- **Silent truncation everywhere:** `gh api --paginate` (and `--limit 200`) can 401 `app_not_connected` on page 2+ under OneCLI (a transport fault, not an unlinked app — page explicitly); the check-runs and Actions-jobs APIs paginate at **30 by default**; `actions/runs` at **1000/query**; `pulls` at 30 too. Reconcile: `total_count` vs fetched, RAW page length (short page = terminator), `len(nodes)` vs `first` — never `totalCount` vs `len(nodes)`.
- **Exit codes are usable but a pipe launders them**: bare `--paginate`/`--paginate --jq` exit 1; piping into `jq` or `2>/dev/null` hides it — add `set -o pipefail`.
- **A pager unwrapping only a bare list or `items` reads envelope endpoints as `[]`** (a 50-job run shows "0 jobs"); never overwrite a state file with an uncontrolled empty result.
- **Empty-but-`200` is not absent**: `search/code` returns `total_count: 0` above ~384 KB (biased to the biggest files); `contents` returns an empty payload above the size cap (use `git show`); the patch endpoint 406s above 300 files, writing the error body into your output (use `compare`).
- **Counts count the wrong unit**: `search/code` `total_count` counts MATCHES not files (items cap 30/page) and authenticates ONE scope; `review-requested:` includes team requests (58 vs `user-review-requested:` 32); GraphQL `totalCount` ignores the connection's filters (all-time count); a repo-wide `actions/runs` 0 is cap-or-deletion (re-slice + probe an id).
- **Newest-N listings are samples**: a *waiting* `workflow_dispatch` run hides behind younger `pull_request` runs — filter by event + status when hunting zombies.
- **Not every proxy-shaped failure is the auth blip**: OneCLI 403s `/repositories/<id>/` pagination links (rewrite to `/repos/<owner>/<name>`); `gh pr list --limit 100 --json ...,mergeStateStatus` 502s (read per PR). Read stderr before retrying.
- **A `state=deleted` workflow is unlistable** — the listing omits it while returning it by id; the `rows==total_count` bound-check certifies its own blind spot.
- **Pair every absence claim with two controls**: non-zero on the artifact, positive on the pattern.
- **The cheapest detector: what would this output look like if the thing were absent? If "the same", it is not a measurement.**

## Pagination Truncates Silently — Reconcile, Don't Trust the Call

**`--paginate` under OneCLI fails on page 2 and later.** `gh api "<endpoint>?per_page=100" --paginate` fails past page 1 with an `app_not_connected` 401, while explicit `?per_page=100&page=N` succeeds (check-runs with `total_count=131`: explicit `page=2` OK, `--paginate` 4/4 FAIL). 6 of 54 PRs had more than 100 check-runs (up to 135), so a failing check on page 2 reads GREEN ([--paginate truncates at page 1](../learnings/1785766491651-gh-api-paginate-silently-truncates-at-page-1-under.md)). `gh run list --limit 200` paginates internally and hits the same 401. The fault is intermittent and transport-level (page 1 succeeds; a single-page retry works) — not an unlinked app, no `connect_url` needed ([page-2 401 via OneCLI](../learnings/1791244961881-gh-paginate-large-limit-can-401-app-not-connected-.md)). It also strikes mid-run: a `--paginate --jq` over slang's open `/pulls` returned 64 of 153 PRs (error only on stderr) and a downstream loop counted 6 bot PRs instead of 12 ([partial results after a mid-run 401](../learnings/1791039860997-gh-api-paginate-can-return-partial-results-after-a.md)).

**Exit codes are usable; a pipe launders them** ([CORRECTION: invocation-form-dependent](../learnings/1785766871120-correction-to-the-paginate-truncation-note-the-sil.md)):

| form | exit | stdout |
|---|---|---|
| `gh api --paginate … --jq '…'` | **1** ✅ | 100 items **+ the error JSON as a data line** |
| `gh api --paginate … 2>/dev/null \| jq -s '…'` | **0** ❌ | silently truncated to 100 |
| same, plus `set -o pipefail` | **1** ✅ | truncated to 100 |
| bare `gh api --paginate` (no pipe) | **1** ✅ | — |

A pipeline reports jq's status, and `.check_runs[]?` hides the bad shape again. Mitigations, most robust first: (1) reconcile against `total_count` (page 1 carries it); (2) keep the exit code and still check shape; (3) `jq -e '.check_runs'` before extracting; (4) an explicit `?page=N` loop with per-page retry to a short page, failing loud on any failed page or count mismatch.

**Read stderr before retrying: two lookalikes are not the auth blip.** (a) For some endpoints GitHub's `Link: rel="next"` points at `https://api.github.com/repositories/<id>/...`, which OneCLI 403s while `/repos/<owner>/<name>/...` works in the same session — page explicitly or rewrite the link (slang 93882897, slangpy 912798934, slang-rhi 846627057) ([OneCLI 403s on /repositories/<id>/ pagination links](../learnings/1791449130477-onecli-proxy-403s-on-github-repositories-id-pagina.md)). (b) `gh pr list --state open --limit 100 --json ...,mergeStateStatus` on slang returns `HTTP 502 (graphql)`; the list succeeds without `mergeStateStatus`, so read it per PR (`gh pr view N --json statusCheckRollup,mergeStateStatus`) ([gh pr list mergeStateStatus 502s at limit 100](../learnings/1791498547616-gh-pr-list-json-mergestatestatus-502s-at-limit-100.md)).

**`actions/runs` pages through at most 1000 runs while reporting the true `total_count`.** `created=A..B` stops after pages 1-10 at `per_page=100` — slangpy's `ci-latest-slang.yml` (~1,860 runs in 7 weeks) returned only the newest 1000 and missed 3 of 5 flake occurrences. Slice `created=` into windows under 1000, check `fetched == total_count` per slice; page singly with retry (OneCLI error JSON and 502 fragments landed on stdout as TSV rows), check ids are numeric, positive-control the grep, and report "N found in M runs scanned / K errors" ([run listing caps at 1000](../learnings/1791404078372-github-actions-run-listing-caps-at-1000-per-query-.md)).

**The check-runs endpoint paginates at 30 by default — not 100 — so an unpaginated `group_by` summary looks authoritative while reporting only the first 30 checks.** A 97-check PR showed "0 failures" — the real failures sat beyond page 1. Use `?per_page=100` + `--paginate` with shape-aware jq (single page `{total_count, check_runs}` vs multi-page array-of-arrays: `if type=="array" then flatten else .check_runs end`). Also: `--jq` takes ONE argument, and in-progress job logs are unavailable, so check-level failures on running CI can be detected but not log-classified ([gh api check-runs pagination silently truncates CI summaries](../learnings/1795065633926-gh-api-check-runs-pagination-silently-truncates-ci.md)). The same default manufactured a *trend* (plain GET read ~28–29✓ for PRs that were 54–61✓ under `per_page=100`, nearly reported as a "success-count collapse"): sanity-check counts against the known matrix size (~63 checks for slang CI) before calling a count change a trend — `pulls?state=open` defaults to 30 too ([check-runs default per_page=30 truncates PR CI status](../learnings/1795652349368-github-check-runs-endpoint-default-per-page-30-sil.md)). On #14716 (60–64 checks) the heartbeat said "30" while a `group_by` summary showed `{null:2, success:28}` against a full matrix of `{null:3, skipped:1, success:60}`. The tell is a status/conclusion count that always sums to exactly 30; verify `len(check_runs) == total_count` and keep paging past 100 ([check-runs list endpoint paginates at 30](../learnings/1795729617287-github-check-runs-list-endpoint-paginates-at-30-by.md), [check-runs API silently paginates at 30](../learnings/1795738585773-github-check-runs-api-silently-paginates-at-30.md)).

**`gh run list --limit N` sorts newest-first, so a *waiting* dispatch run hides behind younger runs.** `gh run list --branch <b> --limit 5` missed a waiting `workflow_dispatch` run: a head push fires a burst of `pull_request`-event runs minutes after the manual dispatch, filling the newest-N window — the sweep wrongly reported "no waiting runs". When hunting zombies, filter by the thing you're hunting: `gh run list --limit 30 --json ... --jq 'select(.event=="workflow_dispatch" and .status!="completed")'`, or `gh api 'repos/.../actions/runs?branch=<b>&event=workflow_dispatch&status=waiting'`. The newest-N listing is a sample, not the population ([gh run list --limit N hides waiting dispatch runs](../learnings/1794961760356-gh-run-list-limit-n-hides-waiting-dispatch-runs-be.md)).

**A repo-wide `actions/runs` `total_count: 0` has two causes on slang.** *The cap:* a 24h repo-wide `created=` window exceeds the 1000-result cap and reports 0, while `status=failure&created=...` stays under it and is complete ([merge-queue commit dates and the 1000-run cap](../learnings/1791448556917-ci-health-merge-queue-commit-dates-and-the-1000-ru.md)). *Deletion:* every run created 2026-10-01 20:05Z to 10-03 10:07Z is gone — `created=2026-10-02` returns 0 while neighbouring days carry 1–2.5k runs, and the window's ids 404 on both `/actions/runs/<id>` and `/jobs`. Such a 404 is not an auth fault and the run cannot be rerun; re-trigger by un-drafting (`pull_request`) or a fresh dispatch ([Actions runs 10-01..10-03 deleted repo-wide](../learnings/1791454429233-shader-slang-slang-actions-runs-created-10-01-20-0.md)). To tell them apart, re-slice (a cap-induced 0 becomes real counts in smaller slices; a deletion stays 0) and probe a known id. A per-day probe (`actions/runs?created=<day>&per_page=1 --jq .total_count`) shows wider gaps (no slang runs 10-02→10-04; 36 for 10-08→10-11 vs ~940/day normal), so failure streaks counted back past 10-12 are unverifiable from the API ([Actions API gaps](../learnings/1792226254592-mdl-perf-numbers-are-public-in-slang-compile-perf-.md)).

**The Actions jobs API paginates at 30 by default.** `GET /repos/{o}/{r}/actions/runs/{id}/jobs` defaults to 30 per page; a ~48-job run returns only the first 30, so a `select(.status != "completed")` filter over that page came back empty while the one queued job sat on page 2 — nearly flipping a stalled-run verdict "resolved". Always `?per_page=100` (paging while `total_count` exceeds it) when asserting "no jobs remain", and check `total_count` vs the returned array length ([jobs API paginates at 30](../learnings/1795242753761-github-actions-jobs-api-paginates-at-30-use-per-pa.md)).

**Reconcile on RAW page length, not your filtered count.** `/pulls`, `/issues`, `/commits` have no `total_count`; their only terminator is a short page. One call counting non-draft open PRs returned 54 — under 100, nothing looked capped — but the truth was 76 non-draft of 233 open (raw pages 100, 100, 33). Filtering happens after truncation; the tell was a raw page length of exactly 100:

```bash
page=1
while :; do
  raw=$(gh api "repos/OWNER/REPO/pulls?state=open&per_page=100&page=$page")
  n=$(jq 'length' <<<"$raw")                                 # RAW length — the terminator
  jq -r '.[] | select(.draft==false) | .number' <<<"$raw"     # filtered output
  [ "$n" -lt 100 ] && break                                  # short page = done
  page=$((page+1))
done
```

This was missed while *verifying* someone else's number; a wrong "correction" carries more authority than the original, so verification deserves the full method ([reconcile on RAW page length](../learnings/1785774447673-paginate-reconcile-on-raw-page-length-not-your-fil.md)).

**A home-grown pager can manufacture the zero.** The sweep helper `pages()` (`reports/tmp10xx/gh/gh.py`) unwraps only a bare list or a dict with `items`; envelope endpoints (`/actions/runs/{id}/jobs`, `workflow_runs`, `workflows`) come back `[]`, so a 50-job merge_group run read "0 jobs" — read the named key (`get(...)['jobs']` with `per_page=100`) and compare with `total_count` ([gh.py pages() returns 0 for the Actions jobs endpoint](../learnings/1792485327036-gh-py-pages-returns-0-for-actions-jobs-endpoint-fa.md)). A persisted false zero does more damage: the sweep's `z1.py` gets `[]` from `actions/runs` and OVERWRITES `waiting.json` with empty lists, so the next day's diff runs against nothing — run `w1.py` after `z1.py` ([z1.py wipes waiting.json](../learnings/1793003220665-ci-sweep-scripts-z1-py-pages-wipes-waiting-json-on.md)).

**The rule for every collection here:** ask "could this have come out short without me noticing?" and answer with a positive control (count vs server total, or loop to a short page). Same family as a wake payload's `evicted: []` built from GraphQL during an outage (refuted by REST `actions/runs?event=merge_group`): a degraded transport yields a well-formed, plausible, empty-or-short answer.

## `total_count` Counts MATCHES, Not Files — and a Count Authenticates One Scope

`gh api search/code --jq '.total_count'` is a **match** count (a file with 3 hits contributes 3), and `items[]` caps at **30 per page** regardless of `per_page`, so `total_count` and the visible rows never correspond. Count files by paginating and deduping paths:

```bash
gh api --paginate 'search/code?q=repo:OWNER/REPO+path:some/dir+"NEEDLE"&per_page=100' \
  --jq '.items[].path' | sort -u | wc -l
```

That returned **786**, matching a local `grep -rl`; two agreeing instruments are worth the effort when a count goes to a maintainer. Rules from the same reconciliation ([total_count counts matches; one scope](../learnings/1785791779734-gh-api-search-code-total-count-counts-matches-not-.md)):
- **`--paginate` on `search/code` can inject error text into the data** (a rate-limit 403 body counted as six lines). Filter to the expected shape; a paginated total is a **floor** unless the sweep provably completed.
- **Pick ONE scope and never pair figures across scopes**: `/dev/null` under `docs/` = 788 files / 833 lines, under `docs/generated/tests` = 786 / 828 — pairing across them adds false positives.
- **Two arithmetically impossible numbers mean one instrument is defective — resolve it, don't bridge it.** N files with ≥1 match force ≥N lines, so 932 files / 833 lines cannot both be true; the contradiction is itself the evidence.
- **A mechanism that explains the DIRECTION of an error is not necessarily its cause** (a stale local snapshot fit the peer's inflated count perfectly, but that path did not exist in their container).

**Search qualifiers that look synonymous count different populations.** `review-requested:<user>` also counts **team** requests (58) while `user-review-requested:<user>` counts direct ones (32); name the qualifier or day-over-day numbers are not comparable ([review-requested vs user-review-requested counts differ](../learnings/1791015886532-github-search-review-requested-vs-user-review-requ.md)). Neither is one person's direct requests; read those from GraphQL `reviewRequests{requestedReviewer{... on User{login}}}`. The population also drifts with author habit: board sync removes dshreiner-nv only if the PR has no assignee yet — an author self-assigning within 1–2 s keeps dshreiner-nv requested, so a "dshreiner-nv only" count grows with self-assigned PRs (test a PR by its `AssignedEvent` actor, hypothesis-grade) ([board sync skips PRs that already have an assignee](../learnings/1793436217668-slang-pr-board-sync-skips-prs-that-already-have-an.md)). Settle counting conventions before the run: a parked `falcor-ci` run expiring to `failure` at 30 days flips a rollup PENDING→FAILURE with no timeline event, and parallel sweeps read it as "count 9" vs "held at 8" — state the convention or quote both readings ([team requests; CI-expiry convention](../learnings/1793350061244-github-search-review-requested-user-also-matches-t.md)).

**A GraphQL connection's `totalCount` ignores the connection's own filter arguments.** `timelineItems(since: X, first: N){ totalCount nodes{...} }` filters `nodes` by `since` but returns the ALL-TIME `totalCount`, so "`totalCount > len(nodes)` ⇒ truncated" flags almost every old, busy item; test `len(nodes)` against N. It recurred on every sweep that used it — windowed lists peaked at 14 nodes against `first: 60` ([totalCount ignores since](../learnings/1792486262354-graphql-timelineitems-since-totalcount-ignores-sin.md)); #9808 reported 443, then 445 with 0 nodes in the window ([rider](../learnings/1793003524466-fork-pr-rollup-failure-on-slang-is-usually-only-th.md), [again](../learnings/1793263634269-watch-list-gen-py-re-wrap-can-swallow-an-h2-headin.md), [check len(nodes) for truncation](../learnings/1793436330596-graphql-timelineitems-since-totalcount-ignores-sin.md)). The `itemTypes:` filter has the same defect (see [GitHub CLI/API instrument traps](../concepts/general-misc-c-github-cli-api-traps.md)).

## Size Caps Return Empty Success — `search/code` and `contents`

**`search/code` returns `total_count: 0` for files above GitHub's ~384 KB index cap** — no error, no partial-results flag. Two-arm control: `"emitOpDecorate" filename:slang-emit-spirv.cpp` → **0** from the API, **45** from local `git grep -c`; `IRInterpolationModeDecoration filename:slang-emit-metal.cpp` → **1** and **1** (the control arm proves API and syntax work; the omitted file is 491,551 bytes). The omission is biased toward the largest, emit-critical files: check `stat -c %s <file>` — above ~384 KB assume it is not indexed ([search/code omits files over ~384KB](../learnings/1786079543367-github-search-code-silently-omits-files-over-384kb.md)).

Hence: **`search/code` cannot establish a denominator** — population counts, "N sites total", "nothing else does X". Counting reads of `IRInterpolationModeDecoration`, three instruments gave three wrong answers before local `git grep` gave 11: a call-shape grep → **6** (missed cast-shaped reads); six guessed files → **10**; `search/code` dropped the biggest file — worse, it carried the authority of a systematic method. Both halves are required: **search by the ENTITY** (symbol name, not one syntax) **and count LOCALLY** in a fresh checkout; `git grep -c` counts lines, not occurrences (`git grep -o <pat> | wc -l` when load-bearing). If you must use `search/code`, pair each query with a **positive control** in the same file — a 0 on the control means the file isn't indexed.

**`gh api .../contents/<path>?ref=<sha>` returns `200` with an empty (or `"none"`-encoded) content field above its inline size cap.** A presence grep on a large `hlsl.meta.slang` at a PR head fails toward **absent**, indistinguishable from a file lacking the string. Fetch the ref and read it locally (`git show <sha>:<path>`), or assert the payload is non-empty before trusting a negative ([contents empty above the size cap](../learnings/1786072032077-gh-api-contents-returns-empty-success-above-the-in.md)).

⇒ ⭐⭐⭐ **The cheapest detector in this family: what would this output look like if the thing were absent? If the answer is "the same", it is not a measurement.** It catches every case on this page — a size-capped empty payload, an unindexed file, a failed `cd` making the next `grep` a false zero, a too-narrow pattern, a capped or deduped listing, a probe whose flag never reaches the pass under test.

## Getting the Right Diff: the 300-File Patch Cap, and Two Controls on Every Absence Claim

GitHub's patch/diff media types **hard-fail at 300 files**, and `gh api` writes the error body into your output file:

```bash
gh api repos/O/R/pulls/N -H "Accept: application/vnd.github.v3.patch" > p.patch
grep -E '^\+' p.patch | grep -oiE '<email-regex>' | grep -c ''   # => 0   ("no PII!")
```

On a 391-file PR that `0` came from a **337-byte** 406 body. **A scan of an error message looks identical to a clean scan**; only the byte count gave it away. The `compare` endpoint has no 300-file cap (same PR: `grep -cE '^\+'` = 34915, matching +34524 plus hunk headers); `pulls/N/files?per_page=100&page=K` enumerates paths, not line content.

**Pair every absence claim with two controls:** (1) **non-zero on the artifact** (`wc -c` / `grep -c ''` proving you scanned real content); (2) **positive on the pattern** (feed the regex a synthetic hit). Without both, a 0 is an unfalsified guess. Print context for a secret-shaped hit before calling it a leak: `sk-[A-Za-z0-9_-]{20,}` fired twice on a filename in a `diff --git` header ([patch endpoint 406s above 300 files](../learnings/1785812823235-gh-patch-endpoint-406s-above-300-files-poisoning-g.md)).

## A `state=deleted` Workflow Is Unlistable — Enumeration Certifies Its Own Blind Spot

`GET /actions/workflows` omits `state=deleted` rows entirely, yet returns them by id. A rename mints a **new** workflow id and retires the old one to `deleted` (silently truncating its per-id run history), so the predecessor is reachable only by id or filename. The bound-check passes on the incomplete set: the listing gave `total_count=82, rows=82, all state=active` while deleted `287019999` (`Agentic Tests (Nightly)`) is live by id. To answer a rename question, fetch by id or by `.github/workflows/<path>.yml` directly ([deleted workflow is unlistable](../learnings/1786253658942-a-state-deleted-github-workflow-is-unlistable-zero.md), [bound-check passes anyway](../learnings/1786253873766-state-deleted-workflows-are-unlistable-and-the-row.md)).

**Source learnings (32):**

- [gh api --paginate silently truncates at page 1 under the OneCLI gateway — a phantom-green vector on the REST fallback](../learnings/1785766491651-gh-api-paginate-silently-truncates-at-page-1-under.md)
- [CORRECTION: the --paginate silence is invocation-form-dependent — `gh` does exit 1; a pipe into jq launders it](../learnings/1785766871120-correction-to-the-paginate-truncation-note-the-sil.md)
- [Reconcile on RAW page length, not your filtered count — /pulls, /issues, /commits have no total_count](../learnings/1785774447673-paginate-reconcile-on-raw-page-length-not-your-fil.md)
- [search/code total_count counts MATCHES not files (items[] caps at 30/page); pick ONE scope when citing counts](../learnings/1785791779734-gh-api-search-code-total-count-counts-matches-not-.md)
- [gh patch endpoint 406s above 300 files, poisoning grep scans — use compare, and pair every absence claim with two controls](../learnings/1785812823235-gh-patch-endpoint-406s-above-300-files-poisoning-g.md)
- [`search/code` returns `total_count: 0` for files over ~384 KB (two-arm control: 0 vs local 45); it cannot establish a denominator — search by entity, count locally.](../learnings/1786079543367-github-search-code-silently-omits-files-over-384kb.md)
- [`gh api .../contents/<path>` returns 200 with an empty payload above the inline size cap, so presence greps fail toward "absent"; use `git show` instead.](../learnings/1786072032077-gh-api-contents-returns-empty-success-above-the-in.md)
- [a state=deleted GitHub workflow is UNLISTABLE — the listing omits it while returning it by id; a rename mints a new id + truncates history](../learnings/1786253658942-a-state-deleted-github-workflow-is-unlistable-zero.md)
- [state=deleted workflows are unlistable and the rows==total_count bound-check passes anyway — enumeration certifies its own blind spot](../learnings/1786253873766-state-deleted-workflows-are-unlistable-and-the-row.md)
- [gh api --paginate can return partial results after a mid-run 401](../learnings/1791039860997-gh-api-paginate-can-return-partial-results-after-a.md) — 64 of 153 PRs on stdout, error only on stderr; a count came out 6 instead of 12. Page explicitly, fail on any page.
- [review-requested vs user-review-requested counts differ](../learnings/1791015886532-github-search-review-requested-vs-user-review-requ.md) — team requests inflate `review-requested:` (58 vs 32); bare-email bot commits leave license/cla pending.
- [GitHub search review-requested:<user> also matches team requests; CI-expiry counting convention](../learnings/1793350061244-github-search-review-requested-user-also-matches-t.md) — #14045; count direct requests via GraphQL `reviewRequests`; settle "does a 30-day expiry count as movement" before parallel sweeps
- [GitHub Actions run listing caps at 1000 per query — slice by date to count a busy workflow](../learnings/1791404078372-github-actions-run-listing-caps-at-1000-per-query-.md) — `total_count` is right but paging stops at 1000; slice `created=`, validate numeric ids, report coverage with every count.
- [gh run list --limit N hides waiting dispatch runs](../learnings/1794961760356-gh-run-list-limit-n-hides-waiting-dispatch-runs-be.md) — newest-N is a sample; filter by event+status when hunting zombies
- [gh --paginate / large --limit can 401 app_not_connected on page 2 via OneCLI](../learnings/1791244961881-gh-paginate-large-limit-can-401-app-not-connected-.md) — intermittent; page 1 fine, single-page retry works; not an unlinked app, no connect_url.
- [CI health: merge-queue commit dates and the 1000-run list cap](../learnings/1791448556917-ci-health-merge-queue-commit-dates-and-the-1000-ru.md) — a repo-wide 24h `created=` query on slang exceeds the cap (`total_count` 0); `status=failure` stays complete.
- [MDL perf numbers are public in slang-compile-perf; a red lint step can mask nightly suite failures](../learnings/1792226254592-mdl-perf-numbers-are-public-in-slang-compile-perf-.md) — (here) Actions API returned no runs 10-02→10-04 and 36 for 10-08→10-11; streaks past 10-12 are unverifiable
- [shader-slang/slang Actions runs created 10-01 20:05Z to 10-03 10:07Z were deleted repo-wide](../learnings/1791454429233-shader-slang-slang-actions-runs-created-10-01-20-0.md) — ids 404 (not auth); re-trigger instead of rerun; per-day `total_count` probe finds the gap.
- [OneCLI proxy 403s on GitHub /repositories/<id>/ pagination links](../learnings/1791449130477-onecli-proxy-403s-on-github-repositories-id-pagina.md) — rewrite to `/repos/<owner>/<name>` or page explicitly.
- [gh pr list --json mergeStateStatus 502s at --limit 100; fetch it per PR](../learnings/1791498547616-gh-pr-list-json-mergestatestatus-502s-at-limit-100.md) — not the OneCLI blip; read stderr.
- [gh.py pages() returns 0 for Actions jobs endpoint (false zero)](../learnings/1792485327036-gh-py-pages-returns-0-for-actions-jobs-endpoint-fa.md) — the pager unwraps only list/`items`, so `{"total_count","jobs"}` envelopes read as 0 jobs; check `total_count`.
- [GraphQL timelineItems(since:) totalCount ignores since; watch-list ext.py misreads vscode-ext #N](../learnings/1792486262354-graphql-timelineitems-since-totalcount-ignores-sin.md) — truncation test is `len(nodes) < first`; also ext.py slang-rhi default and bot PRs parked at `falcor-build-approval-gate`.
- [z1.py pages() on actions/runs returns [] (workflow_runs envelope) and wipes waiting.json; run w1.py after z1.py](../learnings/1793003220665-ci-sweep-scripts-z1-py-pages-wipes-waiting-json-on.md)
- [rider: timelineItems(since:) totalCount ignores since again (#9808 reported 443); count nodes](../learnings/1793003524466-fork-pr-rollup-failure-on-slang-is-usually-only-th.md)
- [third recurrence of `timelineItems(since:)` totalCount = all-time count; judge by nodes](../learnings/1793263634269-watch-list-gen-py-re-wrap-can-swallow-an-h2-headin.md)
- [GraphQL timelineItems(since:) totalCount ignores since — check len(nodes) for truncation](../learnings/1793436330596-graphql-timelineitems-since-totalcount-ignores-sin.md) — 10-31: #9808 totalCount 445, 0 nodes; also cost-escalation-paused PR's CHANGES_REQUESTED routes to the operator
- [slang pr-board-sync skips PRs that already have an assignee](../learnings/1793436217668-slang-pr-board-sync-skips-prs-that-already-have-an.md) — author self-assign within 1–2 s keeps dshreiner-nv requested; not "author is shepherd"
- [check-runs endpoint paginates at 30/page by default; `per_page=100` + `--paginate` with shape-aware jq (`flatten` vs `.check_runs`); `--jq` takes ONE arg.](../learnings/1795065633926-gh-api-check-runs-pagination-silently-truncates-ci.md)
- [GitHub check-runs endpoint default per_page=30 silently truncates PR CI status](../learnings/1795652349368-github-check-runs-endpoint-default-per-page-30-sil.md) — fakes count drops/trends; also `pulls?state=open` defaults to 30; supersedes same-day 1795594613715 and 1795612654351
- [GitHub Actions jobs API paginates at 30 — use per_page=100 when checking for stalled jobs](../learnings/1795242753761-github-actions-jobs-api-paginates-at-30-use-per-pa.md) — 48-job run, queued job hidden on page 2; check `total_count` vs array length
- [GitHub check-runs list endpoint paginates at 30 by default — pass per_page=100](../learnings/1795729617287-github-check-runs-list-endpoint-paginates-at-30-by.md) — #14716 read "30" of 60; tell: counts summing to exactly 30
- [GitHub check-runs API silently paginates at 30](../learnings/1795738585773-github-check-runs-api-silently-paginates-at-30.md) — #14716 (64 runs): group_by {null:2, success:28} vs real {null:3, skipped:1, success:60}

_Catalog: [index](../index.md)_
