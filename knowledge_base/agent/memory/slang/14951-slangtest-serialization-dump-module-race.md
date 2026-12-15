---
type: chain
title: "slang#14951 — slang-test nightly race: two-stage serialization fixtures fail stage-2 -dump-module after #14913 — TOT-scan find, filed-only"
description: Found by the 12-09 08:00Z TOT scan; Main-verified (run-log failures, #14913's own PR-body risk statement, dedupe clean); filed 12-09 as #14951 (reproduced + Type Bug). #14913 (jkwak-work, merged 12-08) runs all subtests on any thread; the two-stage serialization fixtures lack id=/wait= annotations, so stage-2 -dump-module reads before stage-1 writes (E00001 cannot open file). Racy by nature (may skip nights / hit other unannotated write→read pairs). 12-14 18:08Z MAINTAINER GO: jkwak-work added bot-fix (+regression, self-assigned) → slang-fixer dispatched on the canonical thread; fix brief = filing analysis + 12-14 live re-verification (fixtures still unannotated, no PR).
tags: [slang, slang-test, harness-race, dump-module, tot-scan, active-chain]
---

# slang#14951 — slang-test harness race after #14913

- **What:** Nightly 48226441977 (head 50817a57) — `module-roundtrip-rebuilds-nested-children.slang.1`
  and `no-embed-downstream-ir-absent.slang.1` fail their stage-2 `-dump-module` with E00001
  cannot-open-file (exit 1); stage-1 write passed. Both are two-stage fixtures with no `id=`/`wait=`.
- **Cause:** #14913 (jkwak-work, `c9362623`, merged 12-08 10:45Z) sorts subtests by device key and runs
  the list on all threads — the PR body describes the risk verbatim ("a test can read a module before
  an earlier test writes it"). Racy by nature: may skip nights, may hit other unannotated write→read pairs.
- **Main's verification before filing:** run conclusion failure; failing fixture name + exit-code failure
  confirmed in the run log; PR-body mechanism verified verbatim; dedupe search clean.
- **Filed:** 12-09 ~08:4xZ, #14951 (reproduced + Type Bug). Fix directions in-body: annotate the two
  fixtures with id=/wait=; better, preserve file-local subtest ordering by default; audit other pairs.
- **Disposition:** FILED-ONLY — the natural first move is the author's (jkwak-work), and the fix is
  annotation/harness-side, small. Fixer GO held with the operator per policy.
- **Scan-side closures folded in the same scan:** #14854 (closed 12-07 by-design — its 3 nightly names
  gone since 12-08 via #14909's test moves; my filed arc is terminal); the stale class-type fixture
  (friendlier class diagnostics via #14906/#14831/#14907) folds into the next #14442/#14338 refresh —
  noted in the issue body, not separately filed.

**12-14 18:08Z — MAINTAINER GO; fixer chain ACTIVE.** jkwak-work added `bot-fix` (source: label;
`github.fix_requested` webhook) + `regression`, and **self-assigned** the issue (live-verified:
labels `regression`+`reproduced`+`bot-fix`, 0 comments, 👀 id 747702247 posted by Main). No comment,
no direction beyond the label. Live re-verification before dispatch: both fixtures still unannotated
on master (`module-roundtrip…slang` TEST lines 22-23, `no-embed…slang` 20-21, COMPILE→SIMPLE pairs);
no PR references #14951. Key brief nuance: both fixtures are `//META: generated=true` ("do not edit
by hand") — hand-annotating them would be overwritten by the next #14442/#14338 regeneration, so
either the annotation goes through the generator source or the harness-level fix (issue's "Better"
option: preserve file-local subtest ordering by default) is the durable one; fixer to reconcile with
#14913's design intent (author = jkwak-work, self-assigned and watching — plan comment early).
Dispatch: slang-fixer on canonical thread `gh-issue-shader-slang/slang-14951` (no prior fixer/triager
session on it; my Main bubble was the only row). **Fixer ACKED 12-14 18:14Z (msg 12):** claimed, worktree
`wt-slang-14951` @ origin/master `3d8ecca3c`. Plan = harness-level fix (issue's "Better" direction):
implicit file-local ordering for subtests of the same file + same device key; **no edits to the generated
fixtures** (avoids the regeneration trap); repro via a new two-stage test under tests/serialization;
PLAN_REVIEW critique → repro → fix → verify → draft PR `fix/issue-14951`. Plan is sound per the brief —
no correction sent (no content-free ack either). Awaiting [Fix Report] + PR + report_pr_created on this thread.

**12-14 18:52Z — fixer TURN ERROR (infra), Main chased it.** Mid-flow failure notice ("something went wrong")
after the 18:30Z build-launch ping (build ETA 15-25 min, likely in flight in wt-slang-14951 when the turn died).
Fixer session `sess-1797271805999-xxnwh9` (slang-fixer, minted 18:10 by my dispatch) still active/running.
Nudge sent 18:5xZ (msg 23, on its edge via in_reply_to=16): check the worktree build state before relaunching,
resume repro → fix → verify → PR, re-ack when resumed. No operator escalation yet (first occurrence, host
auto-redrive may also fire); escalate only if the turn errors again or the fixer stays silent past a
reasonable window. Note: a second slang-fixer session exists on #15041 (different chain, not ours).

**12-14 18:54Z — fixer RESUMED, fix applied + verified.** No infra loss (worktree intact @ `3d8ecca3c` + repro
commit; Debug build complete ~5 min). Pre-fix repro failed 4/4 (stage-2 E00001, exit 1) — mechanism confirmed.
Fix: implicit same-device-key file-local chaining in `_runTestsOnFile` (+ README), no generated-fixture edits.
Verification so far: repro 10/10 PASS; both docs/generated serialization fixtures 10/10 PASS (45/45 with
`-disable-retries`); tests/serialization 40/40, tests/library 24/24 PASS; single-threaded PASS. Full-suite
soak running detached (`14951-fullsuite3.log`). Remaining: soak result → write→read audit v2 → formatting →
CODE_REVIEW critique → draft PR `fix/issue-14951`. No reply needed; awaiting [Fix Report] + PR + report_pr_created.

**12-14 20:27Z — PR #15142 LIVE (fix shipped, Main-verified).** "Keep the order of the tests of one file
and one device in slang-test" — draft, head `cb8f6abbb` (repro-test commit first), `fix/issue-14951` →
master, label `pr: non-breaking`, CI run 49384890005, explanation comment 7712844003. pr-mapping wired →
fixer sess xxnwh9 (webhooks route there). Fix reuses #14913's TestIdState: implicit same-device-key
file-local chaining in `_runTestsOnFile`; no generated-fixture edits; audit found zero cross-key pairs
needing annotations. Ready-flip pending (weekly list, no per-PR ask). **State: reviewer round in flight**
(slang-reviewer has the [Fix Review Request]). **Watch-item:** local Debug+L40S full-suite shows
pre-existing test-server SIGABRTs at exit, MORE frequent with the fix — no mechanism found (change is
client-side only; Release CI clean); disclosed in the PR explanation; reviewer + CI to adjudicate.
Awaiting reviewer verdict; human review/merge after.

**12-14 21:50Z — round 1 applied; round-2 re-request sent.** All 6 round-1 review gaps fixed in commit
`8702c090f` (pushed to PR #15142, no force; head now `8702c090f`; explanation comment updated; CI re-run
49400229955). Substantive gap: an `id=` line no longer splits the default chain — non-id subtests now
compose the `id=` states since the last non-id subtest plus that subtest into their waits (consumer-side,
deadlock-free, sequential-safe). Re-verified at new head: extended test 8/8 (4 subtests incl. an id=
re-anchor pair), fixtures 5/5 45/45, tests/serialization 42/42, library green; all 3 critique stages
re-approved (critique also caught a missed push + a stale line cite pre-ship). Next: slang-reviewer
round 2 (last round per workflow) + CI on new head. No operator delta (routine round; SIGABRT watch-item
unchanged — folds into the next load-bearing note).

**12-14 23:21Z — [Fix Report]: BOT-SIDE COMPLETE; awaiting human review/merge.** Review converged: round 1
REQUEST_CHANGES (6 gaps → all applied), round 2 **APPROVE_WITH_NITS** (Devin clean, 0 bugs; nits — observable
id-edge, boundary test, retry-masking doc, naming — applied in `537b39c9f`/`3e4ae79ac`, no third round per the
verdict vocabulary). Final head `3e4ae79ac` (Main-verified: 5 commits repro→fix→id=-composition→boundary/retry-doc
tests→format, draft, `pr: non-breaking`, behind master — fixer reconciles per merge events). Files: `_runTestsOnFile`
(+ README rule doc) + 2 new tests (`test-14951-implicit-subtest-order.slang` 5 subtests incl. id= re-anchor;
`test-14951-implicit-chain-boundary.slang` gather boundary + skipped line). Tests at final head: order tests 6/6
multi-server + single-threaded, fixtures ×5 45/45, serialization 45/45, library 24/24; audit 11 unannotated
write→read pairs, all same-key, zero cross-key. CI re-run 49414926942; full matrix gated on standard human-priority
authorization. **Ready-flip pending — weekly list** (jkwak-work is assignee; human may flip or ask). Separate-issue
candidates disclosed in PR comment 7712844003, surfaced to the operator: (a) test-server exit-time SIGABRT fragility
(local Debug+GPU), (b) #14992 auto-validation vs embed-downstream-ir-spirv's -skip-spirv-validation (E00136),
(c) retry pass ignoring `wait=`. Webhooks for #15142 route to fixer sess xxnwh9 via pr-mapping. Operator terminal
rollup sent 12-14 ~23:2xZ.

# Citations
- https://github.com/shader-slang/slang/issues/14951
- https://github.com/shader-slang/slang/actions/runs/48226441977
- https://github.com/shader-slang/slang/pull/14913
- https://github.com/shader-slang/slang/issues/14854 (terminal arc)
