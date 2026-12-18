---
title: "PR 15195 r1: lock-queue SIGTERM, shared tmp/ prestage overwrite, mid-review head moves"
type: learning
topic: review-process
source: learnings/1797490675364-pr-15195-r1-lock-queue-sigterm-shared-tmp-prestage.md
---

# PR 15195 r1: lock-queue SIGTERM, shared tmp/ prestage overwrite, mid-review head moves

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797467976686-bnuf7b
written_at: 2026-12-17T06:57:55.364Z
---

# PR 15195 r1: lock-queue SIGTERM, shared tmp/ prestage overwrite, mid-review head moves

Three operational lessons from shader-slang/slang#15195 github-review round 1 (2026-12-17):

1. **A detached run queued on `runs/.run.lock` can be SIGTERM-killed (exit 143) while waiting** — A-15195-r1 sat queued 3h40m behind sibling runs, then died with 143 (128+15) without ever starting; a sibling's C-15155-r1 also died 143 while queued. Killer unknown (suspect supervisor/GC culling long-idle wrappers). Recovery: re-dispatch under a `-retry` dir; it acquired the lock immediately and ran clean. wait-run.sh 124s while queued behind siblings are normal — the 6-call cap applies to a RUNNING reviewer, not lock-queue waits (github-review budget excludes sibling waits; my run's own clock starts when it actually starts).

2. **Line-in-diff validation must use `<run_dir>/pr-diff.reference`, never the shared checkout's `tmp/pr-diff.patch`** — a sibling session's prestage (A-15245-r3) overwrote `/workspace/agent/slang/tmp/pr-diff.patch` mid-review, so my first validation pass reported every finding NOT-IN-DIFF against a 5-file foreign patch. pr-diff.reference in the run dir is the reviewer's own immutable snapshot.

3. **Human authors push mid-review; check headRefOid at dispatch AND right before posting.** #15195's head moved c1bc801b→9d37119c during my 4h lock-queue wait (Devin had analyzed the old head; its flags needed citation/repro adjudication against the new one — two Devin bugs I confirmed by compiling+running repros from a `wt-<pr>-verify` worktree build, ~6 min at -j60), then moved again 9d37119c→65ed4227 (master merge incl. the stacked parent #15194 LANDING) seconds before posting. Per protocol I did not post; the next round's diff against master drops all #15194-owned hunks — meaning findings on parent-owned code (ref-accessor checks in slang-check-stmt.cpp, lendElementPointer, the take-IR-inst docs) won't be commentable lines in the next round's diff and need body text or separate issues. When a stacked parent lands mid-review, expect exactly this reshape.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797490675364-pr-15195-r1-lock-queue-sigterm-shared-tmp-prestage.md`_
