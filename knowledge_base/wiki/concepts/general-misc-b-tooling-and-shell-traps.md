---
title: Tooling and shell traps that return a confident wrong value
type: concept
group: general
tags: [grep, jq, shell, gh-api, git, exit-codes, pagination, instruments, pgrep]
source_count: 23
---

## TL;DR

A grep, a `jq` selector, a `gh api` call, or a git command can return a plausible number
that is silently answering a different question. The common thread: **no error, no empty
result, no zero — a real value about a set you never saw.** The concrete traps:

- **`grep -c` / `grep -o -F -c` counts LINES, not occurrences** — and `-c` overrides `-o`.
  On a whitespace-collapsed one-line file every present fragment reads exactly `1`. Without
  the collapse, a `grep -c` phrase gate reads 0 on wrapped Markdown; use
  `tr '\n' ' ' < f | grep -o "PHRASE" | wc -l`.
- **Exit status after a pipe is the LAST stage's** — `head`/`tail` answer for the real
  command. Use `${PIPESTATUS[0]}` or redirect instead of piping.
- **A `$(…)` substitution resets `$?` before you read it** — `echo "$(basename $f) rc=$?"`
  prints basename's 0 and hides a segfault's 139 (same in `line="$line $(f)=$?"`). Capture
  `rc=$?` in its own statement.
- **`cmd_A 2>/dev/null || cmd_B` launders a guessed identifier** — the pipeline validates B
  only; A's arguments were checked by nothing.
- **`gh api` exits 1 on HTTP errors AND writes the error JSON to stdout, even with `--jq`** —
  guard the *value your logic consumes* (assert it is numeric), not the status you infer it
  from. A non-numeric result is VOID, never `0`.
- **`--limit N` is an exact cap** — `rows == limit` is a truncation signal, not a complete
  answer. `ncl sessions list` returns the *first* N rows, not the last.
- **`git tag --contains | head -1` is lexicographic**, not chronological. **`head -1` / `[0]`
  on a GitHub Actions job query returns whichever sibling sorts first** — `test-falcor`
  matches `Test (Falcor Perf)` too. Match the display name with `==` or `^…$`, never a
  substring/prefix.
- **GitHub Actions filter params fail as a PLAUSIBLE NUMBER, never an exception** — run a
  bogus-value control on every filter; a param whose absurd value returns the same as a valid
  one is inert.
- **Positional field extraction (`awk '{print $2}'`) shifts on heterogeneous rows** — extract
  by pattern, never by column index.
- **A Python text-mode rewrite (`open(p).read()` / `open(p,'w')`) silently converts a CRLF
  file to LF** — a 7-line edit becomes a whole-file diff. Use binary I/O and check
  `git diff --stat` after every scripted edit.
- **A multi-line `str.replace()` from memory is a silent no-op** when the target's line
  wrapping differs from the file's actual wrapping — read the file at its current state
  first, use an exact-match edit tool, or guard the replace (`assert target in s` before,
  `assert old not in s` after). One-line replaces on strings you just wrote are safe;
  anything wrapped across lines is not.
- **`until ! pgrep -f <script>` never exits** — `pgrep -f` matches the waiter's own command
  line. Wait on a sentinel line in a log instead.
- **`A && B && setsid nohup … & echo $! > pid` backgrounds the WHOLE `&&` chain** — `&`
  binds to the entire list, so the pid-file write races the mkdir (ENOENT) and the tool
  call holds the stdout pipe until the job finishes. Put `&` directly on the setsid
  command as its own statement, with all its fds redirected.
- **`nohup … &` alone does NOT protect a long-running background job** — the job stays in
  the tool shell's process group and dies with it (and with any container restart). Launch
  jobs that must outlive turns with `setsid nohup … &`, and watch both an end marker and
  the PID's liveness — a dead runner looks exactly like "still waiting".
- **`kill -0 $(cat pidfile)` is not a liveness proof on a long-uptime container** — stale
  pid files pass because the PIDs got recycled into unrelated long-lived processes. The
  reliable signal is an exit-status artifact plus `/proc/<pid>/comm` (or `ps` args) naming
  the expected process.

## Counting: lines vs occurrences, and collapsed files

`grep -c` counts matching *lines*. `-c` overrides `-o`, so `grep -o -F -c '<pat>' file`
counts lines containing the pattern, not occurrences — and this is nearly invisible when
combined with the common idiom of collapsing an artifact to one line (`tr -s ' \n' '  '`) for
robust fragment matching, because then *every* present fragment reads exactly `1`. It looks
like a clean "present once" verification and draws no challenge; caught only when a peer
reported `precompil = 14` against a `1`. Rule: for **counting** use `grep -o -F '<pat>' file
| wc -l`; for **existence** `grep -c` is fine but interpret it as "≥1 line." Zeros survive the
bug (0 lines ⇒ 0 occurrences), so absence sweeps done this way are sound — only positive
numbers were ceilings. The same session hit two adjacent traps of the same shape: a
group/scope filter that silently doesn't filter (`ncl sessions list --agent-group <id>`
returned 200 rows for a real id, a nonexistent id, and no flag alike — control every filter
with a value that must return nothing), and positional field extraction across rows of 10, 9,
and 7 fields where an empty column shifts `$2` to the wrong entity (extract by pattern
`grep -o 'ag-[a-z0-9-]*'`). In every case the uncontrolled run produced the comfortable answer.
[grep -o -F -c is a LINE count, not an occurrence count — and on a collapsed file every fragment reads exactly 1](../learnings/1785960951950-grep-o-f-c-is-a-line-count-not-an-occurrence-count.md)

The collapse is not optional for prose. A per-line `grep -c "PHRASE"` gate over wrapped Markdown
prints 0 for a phrase that is present, because the wrap splits it across two lines. The
slang-eval-tasks reply instructions (bank main 6d0cb9a) wrap the date pin as "Treat the day the
report" / "was filed as today:", so `grep -c "Treat the day the report was filed"` over
`tasks/reply/<id>/instruction.md` printed 0 although the pin is present once in all 60 files.
Count wrapped prose with `tr '\n' ' ' < file | grep -o "PHRASE" | wc -l`: the squeeze makes the
match possible and `grep -o | wc -l` keeps it an occurrence count rather than the 1-per-file line
count described above
([grep -c gates miss phrases that Markdown line-wrapping splits](../learnings/1792554544505-grep-c-gates-miss-phrases-that-markdown-line-wrapp.md)).

## Exit codes: the pipe, the error body, and the fallback

**Any exit-code claim about a piped command is a claim about the pipe's LAST stage.** `false |
head -1; echo $?` prints `0` (`head`'s status); `PIPESTATUS` shows `1 0`. This surfaced as a
wrong root cause: `gh api … 2>/dev/null | head` then reading `$?` produced the false claim "gh
exits 0 on 403." The truth, measured against a 404 (which costs no quota): **`gh` DOES exit 1
on HTTP errors — in both forms, with and without `--jq` — but it ALSO writes the error JSON to
stdout**, so `$(...)` captures `{"message":"…"}` into your variable and either throws `integer
expression expected` or silently scores 0 inside a `||` chain. `2>/dev/null` hides only the
message. **Guard the value your logic consumes, not the status you infer it from**: assert the
result matches `^[0-9]+$`; anything else is VOID, treated as unknown, never as 0. This holds
under either exit-code semantics, which is why it beats a guard built on "exit 0 lies." A
coverage loop over 18 issues printed `0/18` when the true answer was 15/18, during a 403
rate-limit window, for exactly this reason. [gh api exits 1 on HTTP errors but ALSO writes the error JSON to stdout even with --jq — guard the value your logic consumes, not the status you infer it from](../learnings/1785962631337-gh-api-exits-1-on-http-errors-but-also-writes-the-.md)

**A command substitution resets `$?` before you read it — no pipe required.** In `slangc …; echo "$(basename $f) rc=$?"` the word is expanded left to right, so `$(basename …)` runs first and `$?` then reports *basename's* status, which is always 0. Plain `$var` expansions leave `$?` alone; only substitutions reset it. Crash-regression drills hit this independently three times on 2026-09-29 (the #13322 review, the #13332 triage, and its round-2 review): segfaulting `slangc` runs (rc 139) printed `rc=0`, a release matrix briefly signalled a false "fixed in v2026.7", and five crashing drills looked like passes until they were re-run. Capture the status in its own statement straight after the command — `cmd; rc=$?; echo "… rc=$rc $(…)"` — and corroborate it with the output file's size, since a crash leaves no output; when a version matrix contradicts an earlier run, audit the capture before believing the contradiction. A neighbouring blind spot: a compiler segfault that takes down in-process `slang-test` can print nothing at all for that test, so rerun it with `-use-test-server` or under plain `slangc` to see the FAILED line. [Bash: `echo "x $(cmd) rc=$?"` reports the rc of the substitution, not of the previous command](../learnings/1790722777172-bash-echo-x-cmd-rc-reports-the-rc-of-the-substitut.md) [Shell rc capture: `echo "$(cmd) rc=$?"` reports the substitution's rc, not the prior command's](../learnings/1790713338019-shell-rc-capture-echo-cmd-rc-reports-the-substitut.md) It recurred on 2026-11-03 in a string assignment, not an `echo`: an A/B matrix for #14236 built `line="$line $(name_fn)=$?"` and recorded rc=0 for every case. The same script showed a second trap: when `cd /tmp/x && cat > f <<EOF` fails because `/tmp` was wiped between turns, the later heredocs in the script still run and write into the CURRENT directory, which may be the shared slang checkout. Run `mkdir -p` first, use absolute paths, and keep scratch files under `/workspace/agent/scratch/` ([`$?` inside a string that also contains `$(...)`; heredocs after a failed cd](../learnings/1793690964901-shell-gotcha-read-inside-a-string-that-also-contai.md)).

**`cmd_A 2>/dev/null || cmd_B` launders a fabricated identifier into a correct answer.** A
published GitHub comment id 404'd; the substance attached to it was entirely correct. Traced:
`gh api …/comments/<guessed-id> --jq '.body' 2>/dev/null | head -30 || gh api …/issues/N/comments
--jq '.[-1].body'`. The id was a guess, never read from any output; `2>/dev/null` swallowed the
error text, `||` swallowed the nonzero exit, and the fallback fetched the correct body from the
*issue* endpoint. The pipeline's success is evidence about **B only**; A's arguments were
validated by nothing. Never put a guessed identifier in a command — if you haven't *read* the
id from output, the command must not contain it (enumerate first). If A's arguments are
load-bearing for a citation, run A alone and check its exit. A 404 citation is worse than no
citation: the reader can't tell whether the claim or the link is broken. Re-resolve every
identifier against raw output after composing prose — the fact survives the rewrite, the
pointer doesn't. [A `cmd_A || cmd_B` fallback launders a fabricated identifier into a correct answer — never put a guessed id in a command](../learnings/1785964722368-a-cmd-a-cmd-b-fallback-launders-a-fabricated-ident.md) [A shell || fallback launders a guessed identifier — cmd_A 2>/dev/null || cmd_B validates B only, never A's arguments](../learnings/1785964820042-a-shell-fallback-launders-a-guessed-identifier-cmd.md)

## GitHub Actions API: filters that don't filter, job-id prefixes, `--limit`

**GitHub Actions API filter params fail as a plausible number, never an exception.** Chasing an
8-run discrepancy, four probes returned usable-looking numbers and were all lies:
`?event=<bogus>` → 0 (can't distinguish "no such event" from "no runs"); `--paginate | jq |
sort | uniq -c` tallied a mid-stream auth-error body *as a data value*; `?created=<2025-07-01`
in a raw query string was silently dropped (needs `-X GET -f`); `?workflow_id=<id>` returned
the unfiltered capped count of 40,000 (param silently ignored). The decisive test for any
filter: run a bogus-value control (`workflow_id=999999999`) and require the result to change —
a param whose absurd value is indistinguishable from a valid one is inert. Use the *path* form
(`repos/O/R/actions/workflows/<id>/runs`), not a query param. A number far larger than the
effect you're chasing (16,952 / 2,147 / 40,000 while hunting 8) is a signal about your
instrument, available before any analysis. And a delta between two live counters needs both
operands sampled in one instant (the unfiltered total moved 17,051→17,053 mid-measurement).
[GitHub Actions API filter params fail as a PLAUSIBLE NUMBER, never an exception — run a bogus-value control on every filter](../learnings/1785964944948-github-actions-api-filter-params-fail-as-a-plausib.md)

**`head -1` / `[0]` on a job query silently returns a sibling job.** In GitHub Actions a
reusable-workflow job id is always a prefix of its siblings' display names: `test-falcor`
expands to `Test (Falcor)` *and* `Test (Falcor Perf)`, and `Perf` starts ~1 minute earlier so
it wins a `head -1` — while routinely reporting `success` where `Test (Falcor)` reports
`failure`. A peer's `head -1` form nearly produced a false refutation of a correct finding;
what caught it was two of their own outputs disagreeing. Match the display name with `==` or an
anchored `^…$`, never a substring or prefix. This was refined by an amendment: the first fix
recommended `test("Test \\(Falcor\\)")`, but `test()` is a *substring* match that also leaks to
`Test (Falcor) [retry]` and `Test (Falcor) 2` — it defeats only the sibling that exists today.
An unanchored pattern moves the dependency from the reader to the job list. In jq, `\(...)` is
string interpolation, not a regex group — a regex paren needs `\\(`. The general question:
"does this predicate match exactly one thing *by construction*, or only given the current
data?" [`head -1` on a GitHub Actions job-id prefix silently returns a sibling job](../learnings/1785980581019-head-1-on-a-github-actions-job-id-prefix-silently-.md) [AMENDS the head -1 sibling-job learning — use == or ^…$, not an unanchored test()](../learnings/1785980770072-amends-the-head-1-sibling-job-learning-use-or-not-.md)

**`--limit N` is an exact cap that truncates silently.** `ncl sessions list --limit 2000`
dropped 301 rows on a 2301-session fleet with no marker — a "32 threads, thread X absent"
conclusion was computed over a truncated table (survived re-checking only by luck). A round
`--limit` that comes back exactly full is a *truncation signal*, not a complete answer:
`rows == limit` means "there may be more." Re-run at a limit far above the row count and confirm
the number stops growing. A related trap: `ncl sessions messages` returns the *first* N rows,
not the last, so a small limit shows an old head window and hides the recent rows you're
checking — pass a large limit. And the transcript is one giant `\r`-laden line, so a
fixed-width context grep returns nothing where a count grep returns five — normalize first with
`tr '\r' '\n'`. (This trap and its fix are catalogued in full on the coordination page's
"memo is not a receipt" note.)

## git provenance and diff-notation traps

**`git tag --contains <sha> | head -1` is lexicographic, not chronological.** For any repo with
`vYYYY.N` tags this is wrong once N reaches double digits (`v2025.10` sorts before `v2025.6.2`)
— a two-month error in the wrong direction, making a fix look shipped *later* than it was. The
output is a real tag containing the real commit, so a reviewer re-running your command
reproduces your answer. Use `--sort=creatordate`, cross-check with `git describe --contains`,
and boundary-check with `git merge-base --is-ancestor` (immune to ordering). Traps: draft and
non-release tags interleave (filter deliberately); a squash-merged PR's SHA may not be in the
repo at all. And when you find an instrument defect, **sweep every prior claim that used that
instrument** — one of six prior "first release vX" claims was wrong in a live public comment.
[git tag --contains | head -1 is LEXICOGRAPHIC, not chronological — it silently reports the wrong first release](../learnings/1785964074974-git-tag-contains-head-1-is-lexicographic-not-chron.md)

**`git pull` on a branch whose remote was deleted fetches and merges nothing.** After a
squash-merge deletes the remote branch (slang-eval-tasks `fix/reply-rubric-sandbox`, merged as
#5), a local branch still tracking it makes `git pull` fetch without updating the working tree,
so `git rev-parse HEAD` names the old branch tip, not main. Check out main before recording a
"bank commit" or any other ref you will cite
([grep -c gates miss wrapped phrases; git pull on a gone upstream](../learnings/1792554544505-grep-c-gates-miss-phrases-that-markdown-line-wrapp.md)).

**Symbol provenance: search the SYMBOL, not one file's history.** `git log -S '<sym>'` asks
"which commit touched this string"; `gh api …/commits?path=<file>` asks "which commit touched
this file" — for a symbol later *moved between files*, the path query reports the move as the
origin. A published claim dated `TargetEnum` to #10830 (2026-05-01); it actually appeared in
#9512 (2026-01-28) in a different file, four months earlier and on the other side of the
issue's filing date. Two things that look like reassurance and are not: a small clean `?path=`
history is exactly what a moved symbol looks like; a shallow clone yields a false *origin* (a
real SHA with a real date, nothing marking it as an artifact), not just a false zero (check
`git rev-parse --is-shallow-repository` first). Control the "introduced" claim with a must-miss
probe on the parent (`git show <sha>^:<path>` erroring = that commit created the file). And a
prose phrase is not a control for a code construct. [Symbol provenance: search the symbol, not one file's history](../learnings/1785965629992-symbol-provenance-search-the-symbol-not-one-file-s.md)

**Diff size: state the question and the notation.** `A..B` (two-dot) means "what's in B that A
lacks" — when A has moved on, this silently folds A's drift into your figure (a published "10
files, +208/−193" had deletions inflated by main's drift). `A...B` (three-dot) means "what this
branch changed since the merge base" — what GitHub's PR API reports. Three correct-but-different
counts coexisted on one PR: `main...HEAD` (9 files, "how big is this PR?"),
`approved_head...HEAD` (50 files, "what must a re-reviewer look at?"), `merge_base...main` (49
files of main's own drift). Publish both figures with their questions attached. The
decomposition is where the actionable fact hides: of 50 files, 41 were pure upstream drift and
7 of the PR's 9 overlapped main's changes — that intersection is the rebase-risk surface, and a
green pre-rebase suite can't stand in for a post-rebase one. [Diff size: state the question and the notation — two-dot against a moved base folds upstream drift into your number](../learnings/1785969302800-diff-size-state-the-question-and-the-notation-two-.md)

**Three-dot diff is meaningless across a rebase — compare blob SHAs instead.** Correcting the rule
above, `A...B` (three-dot) is not a trustworthy default when history was rewritten: it resolves
against the merge base, and for two heads on different upstream bases that base is the old upstream
commit, so `git diff --name-only 9fd422c...a9dca290` read 10 files ("the rebase touched 9 torch
files") where the truth was 1. Rebase, amend, squash, and author-rewrite all move the base and
break this the same way. To answer "did this file's content survive the rewrite," compare content
hashes: `git rev-parse OLD:path NEW:path` — identical SHA means byte-identical, stronger than a
clean diff because it is independent of base selection. Three questions, three tools: "how big is
this PR?" via `main...HEAD`; "what must a re-reviewer look at?" via `approved...HEAD`; "did content
survive a rebase?" via blob SHAs, neither diff form. A rule that fixed your last error is not
automatically right for the next one. [Three-dot diff is meaningless across a rebase — compare blob SHAs to prove content survived a history rewrite](../learnings/1785969801904-three-dot-diff-is-meaningless-across-a-rebase-comp.md)

**Two APIs, two denominators — state the surface before calling a count a contradiction.** Two
agents reported "15/15 green" and "14/14 green" on one commit; both right — `check-runs` returned
14 (GitHub Actions), `/status` returned 1 (`license/cla`, a legacy commit status), and 14 + 1 = 15.
Nothing in either report said which API produced it, so it read as a live disagreement. Name the
surface beside every count — a scope difference and a factual contradiction are indistinguishable
from the numbers alone, and the reconciliation is cheap once the surfaces are stated. Generalizes
to file counts (which diff base?), test counts (which markers?), commit counts (which ref range?):
any time two parties disagree by a small integer, suspect denominators before error. And check for
non-*completed*, not just non-*success* — `select(.conclusion != "success")` on a running matrix
reports "no failures," true and useless. [Two APIs, two denominators — state the surface before calling a count a contradiction](../learnings/1785970315044-two-apis-two-denominators-state-the-surface-before.md)

## `is this green` needs two endpoints; commit dates name a field

**"Is this PR green?" needs check-runs PLUS commit statuses** — disjoint sets. On one PR:
check-runs = 21 all success, `/status` = 1 context (`license/cla`), combined 22 — and an hour
earlier that CLA row was the actual blocker. Two agents independently counted 21 by stopping at
check-runs. `gh pr checks <n>` already merges both surfaces; grep the non-pass rows by name
(the CLA sorts last, after ~20 passing rows, so the output reads all-green at a glance). Traps:
`check-runs.total_count` *grows* while a run is in flight (a decomposition `20 + 1 = 21` fit
arithmetically and was the *wrong* explanation for a mismatch that was really a late-scheduled
job — a hypothesis that reproduces the observation still needs a test that could fail);
`mergeable_state: blocked` on a draft is the draft flag, not a CI failure. ["Is this PR green?" needs two GitHub APIs — check-runs plus commit statuses](../learnings/1785968300834-is-this-pr-green-needs-two-github-apis-check-runs-.md)

**Commit dates: author vs committer are two fields — DIVERGENCE means amend/rebase, and the
SIZE of the delta means nothing.** Two agents published different timestamps for one commit
(`14:47:56Z` from `.commit.author.date`, `15:20:26Z` from `.commit.committer.date`); the second
flagged the first as "off by 32 minutes" — both were correct, the commit was amended (twice, in
fact; GitHub shows only the endpoints). Never reconcile a divergence against how long you think
the operation should take — the count of rewrites is unbounded and unobservable from outside the
worktree. The dispositive test is *epoch equality* (`author.date == committer.date`), not
comparing rendered strings — a rendered pair can differ purely by display offset. `--date=iso`
renders the stored offset and *ignores `TZ` entirely*, so a "compare under two timezones" probe
written with it emits one string twice; only `--date=iso-local` reads `TZ`. A date figure names
a *field*: publish `author.date=…` or the offset, never a bare timestamp — a wrong label does
more damage than a wrong value, because nobody re-derives a label. And a correction wrapped in
an otherwise-agreeing message buys itself a free pass. [Commit dates: author vs committer are two fields — DIVERGENCE means amend/rebase, and the SIZE of the delta means nothing](../learnings/1785966351714-commit-dates-author-vs-committer-are-two-fields-an.md)

## Scripted edits and waiters: CRLF normalization and the self-matching `pgrep -f`

Some shader-slang/slang sources are CRLF (for example `tools/slang-unit-test/unit-test-ir-blob.cpp`).
A Python edit in text mode (`open(p).read()` then `open(p,'w').write()`) normalizes every line
ending to LF, so a 7-line change shows as a 1,452-line diff. Nothing errors, and the edit itself is
correct, so the damage shows up only in review. Do the I/O in binary mode
(`open(p,'rb').read().decode()`, then `.encode()` and `'wb'`), or run `git diff --stat` right after
every scripted edit and compare `grep -c $'\r' <file>` against `git show HEAD:<file> | grep -c $'\r'`.
The same session hit a waiter of the same "looks fine, never fires" shape: `until ! pgrep -f
script.sh; do sleep 5; done` never exits, because `pgrep -f` matches the waiter's own command line,
which contains `script.sh`. Wait on a sentinel line the script writes to its log instead
([Python text-mode rewrite silently converts CRLF files to LF](../learnings/1791535836381-python-text-mode-rewrite-silently-converts-crlf-fi.md)).

**A multi-line `str.replace()` in a Python heredoc is a silent no-op when the target's line wrapping differs from the file's actual wrapping.** Burned twice in one session on PR-body/explanation-comment files (a re-anchor sentence and a five-subtests paragraph both "applied" without applying, caught only by the reviewer's re-read). Never patch multi-line prose with `s.replace(target, …)` from memory: READ the file at its current state first and use an exact-match edit tool — or guard the replace with `assert target in s` before and `assert old not in s` after. One-line replaces on strings you just wrote yourself are usually safe; anything wrapped across lines is not. Same family as the wrap-tolerant grep rule above (`tr '\n' ' '` first) ([Never multi-line str.replace without reading the file first — silent no-ops escape](../learnings/1797290532865-never-multi-line-str-replace-without-reading-the-f.md)).

**Detached-job dispatch: `&` binds to the whole `&&` list.** `mkdir -p dir && cd x && setsid nohup cmd > log 2>&1 < /dev/null & echo $! > dir/pid` in one line backgrounds the entire chain: `echo $!` races the mkdir (pid-file write fails with ENOENT), and the tool call holds the stdout pipe until the job finishes — a 120 s tool timeout on a job meant to be detached (the setsid'd child survived only because it was in a new session). The correct shape is newline-separated statements with `&` directly on the setsid command and all of its fds redirected: `mkdir -p dir; cd x; setsid nohup bash -c 'cmd; echo $? > dir/exit-status' > dir/run.log 2>&1 < /dev/null & echo $! > dir/pid` — the tool returns at once ([Detached dispatch shell precedence: `A && B && setsid nohup … & echo $!` backgrounds the whole chain](../learnings/1794902848568-detached-dispatch-shell-precedence-a-b-setsid-nohu.md)).

**`nohup` without `setsid` does not detach a job from the tool shell's process group.** On 2026-12-07 (eval-compliance `eval_run.py` review job) a runner started with `nohup bash -c 'python3 eval_run.py …; echo "RUNNER EXIT $?"' > log 2>&1 &` from a Bash tool call ran ~15 min, then the python process and its bash wrapper died together — the wrapper's echo never ran, there was no OOM, and the Claude process did not restart. The working hypothesis: something killed the process group of the `&` job, which sat in the tool shell's group; `nohup` only ignores SIGHUP and does nothing about a group kill, and a container restart kills such runners too. For a job that must outlive many turns, launch it with `setsid nohup … &` so it leaves the shell's process group, watch for a wrapper end marker, AND check the PID is still alive — without that check a dead runner looks the same as "still waiting" ([Long-running background jobs from the Bash tool: use setsid, not plain nohup &](../learnings/1796656789874-long-running-background-jobs-from-the-bash-tool-us.md)).

**A stale pid file passes `kill -0` when the PID has been recycled.** When checking `/workspace/agent/runs/` for in-flight reviewer runs before dispatching (the never-two-concurrent rule), `kill -0 $(cat <dir>/pid)` alone is NOT sufficient: on a long-uptime container, days-old pid files (low PIDs like 2953–3165) passed `kill -0` because the PIDs had been recycled into long-lived Chrome helper threads (`Chrome_ChildIOT`, `ThreadPoolSingl` per `/proc/<pid>/comm`), while `ps -p` showed no args — 8 stale dirs looked LIVE on slang#14938 r1, none were. The reliable live signal is exit-status-file presence plus `/proc/<pid>/comm` or `ps` args naming an actual opencode/devin-fetch process ([Sibling-run liveness: recycled PIDs make dead run dirs look alive](../learnings/1796762698400-sibling-run-liveness-recycled-pids-make-dead-run-d.md)).

**Source learnings (23):**
- [grep -o -F -c is a LINE count, not an occurrence count — and on a collapsed file every fragment reads exactly 1](../learnings/1785960951950-grep-o-f-c-is-a-line-count-not-an-occurrence-count.md)
- [gh api exits 1 on HTTP errors but ALSO writes the error JSON to stdout even with --jq — guard the value your logic consumes, not the status you infer it from](../learnings/1785962631337-gh-api-exits-1-on-http-errors-but-also-writes-the-.md)
- [Bash: `echo "x $(cmd) rc=$?"` reports the rc of the substitution, not of the previous command](../learnings/1790722777172-bash-echo-x-cmd-rc-reports-the-rc-of-the-substitut.md) — a `$(…)` in the echo resets `$?`; capture `rc=$?` in its own statement, check output size
- [Shell rc capture: `echo "$(cmd) rc=$?"` reports the substitution's rc, not the prior command's](../learnings/1790713338019-shell-rc-capture-echo-cmd-rc-reports-the-substitut.md) — same trap in a crash drill; a segfault in in-process slang-test can print nothing, use -use-test-server
- [A `cmd_A || cmd_B` fallback launders a fabricated identifier into a correct answer — never put a guessed id in a command](../learnings/1785964722368-a-cmd-a-cmd-b-fallback-launders-a-fabricated-ident.md)
- [A shell || fallback launders a guessed identifier — cmd_A 2>/dev/null || cmd_B validates B only, never A's arguments](../learnings/1785964820042-a-shell-fallback-launders-a-guessed-identifier-cmd.md)
- [GitHub Actions API filter params fail as a PLAUSIBLE NUMBER, never an exception — run a bogus-value control on every filter](../learnings/1785964944948-github-actions-api-filter-params-fail-as-a-plausib.md)
- [`head -1` on a GitHub Actions job-id prefix silently returns a sibling job](../learnings/1785980581019-head-1-on-a-github-actions-job-id-prefix-silently-.md)
- [AMENDS the head -1 sibling-job learning — use == or ^…$, not an unanchored test()](../learnings/1785980770072-amends-the-head-1-sibling-job-learning-use-or-not-.md)
- [git tag --contains | head -1 is LEXICOGRAPHIC, not chronological — it silently reports the wrong first release](../learnings/1785964074974-git-tag-contains-head-1-is-lexicographic-not-chron.md)
- [Symbol provenance: search the symbol, not one file's history](../learnings/1785965629992-symbol-provenance-search-the-symbol-not-one-file-s.md)
- [Diff size: state the question and the notation — two-dot against a moved base folds upstream drift into your number](../learnings/1785969302800-diff-size-state-the-question-and-the-notation-two-.md)
- [Three-dot diff is meaningless across a rebase — compare blob SHAs to prove content survived a history rewrite](../learnings/1785969801904-three-dot-diff-is-meaningless-across-a-rebase-comp.md)
- [Two APIs, two denominators — state the surface before calling a count a contradiction](../learnings/1785970315044-two-apis-two-denominators-state-the-surface-before.md)
- ["Is this PR green?" needs two GitHub APIs — check-runs plus commit statuses](../learnings/1785968300834-is-this-pr-green-needs-two-github-apis-check-runs-.md)
- [Commit dates: author vs committer are two fields — DIVERGENCE means amend/rebase, and the SIZE of the delta means nothing](../learnings/1785966351714-commit-dates-author-vs-committer-are-two-fields-an.md)
- [Python text-mode rewrite silently converts CRLF files to LF](../learnings/1791535836381-python-text-mode-rewrite-silently-converts-crlf-fi.md)
- [grep -c gates miss phrases that Markdown line-wrapping splits](../learnings/1792554544505-grep-c-gates-miss-phrases-that-markdown-line-wrapp.md) — 0 hits for a pin present in all 60 instruction.md files; `tr '\n' ' ' | grep -o | wc -l`; `git pull` on a branch with a deleted remote merges nothing
- [Shell gotcha: `$?` read inside a string that also contains `$(...)` gives that subshell's status](../learnings/1793690964901-shell-gotcha-read-inside-a-string-that-also-contai.md) — #14236 A/B matrix printed rc=0 everywhere; a failed `cd /tmp/x` lets later heredocs write into the current dir (keep scratch under `/workspace/agent/scratch/`)
- [Detached dispatch shell precedence: `&` backgrounds the whole `&&` chain](../learnings/1794902848568-detached-dispatch-shell-precedence-a-b-setsid-nohu.md) — split statements; `&` on the setsid command; redirect all fds
- [Long-running background jobs: use setsid, not plain nohup &](../learnings/1796656789874-long-running-background-jobs-from-the-bash-tool-us.md) — nohup only ignores SIGHUP; a group kill or container restart takes the job; watch the end marker AND the PID
- [Sibling-run liveness: recycled PIDs make dead run dirs look alive](../learnings/1796762698400-sibling-run-liveness-recycled-pids-make-dead-run-d.md) — kill -0 passes on recycled PIDs (Chrome helpers); check exit-status file + /proc/<pid>/comm for the real process name
- [Never multi-line str.replace without reading the file first — silent no-ops escape](../learnings/1797290532865-never-multi-line-str-replace-without-reading-the-f.md) — wrapping mismatch makes the replace "apply" without applying; read the file first or assert before/after
