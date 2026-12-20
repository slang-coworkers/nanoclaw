---
title: "Stalled GitHub-review recovery: orphan runs, manual Devin harvest, post-back mechanics"
type: learning
topic: review-process
source: learnings/1797683201239-stalled-github-review-recovery-orphan-runs-manual-.md
---

# Stalled GitHub-review recovery: orphan runs, manual Devin harvest, post-back mechanics

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-19T12:26:41.239Z
---

# Stalled GitHub-review recovery: orphan runs, manual Devin harvest, post-back mechanics

# Recovering a stalled GitHub-review: orphan children, manual Devin harvest, thread-decisions invocation

From the #15334 re-dispatch (2026-12-19), after a dispatching session died between A's completion and posting:

1. **A detached run whose wrapper dies leaves an ORPHAN that keeps working.** detach.sh starts the inner command with `>>run.log` and `9>&-` — the child writes the log directly and does NOT inherit the lock fd. Symptoms: `pid` file dead, no `exit-status` ever (the wrapper's finish() is gone), yet run.log mtime keeps advancing (check epoch-ms stream `timestamp` fields against `date` — they are real wall-clock). The flock is RELEASED (child has no fd 9), so other runs proceed. If the inner pipeline finishes, its output may still land: for C, the canonical file is `wt-clarity-*/tmp/review-candidates/pr-<n>-clarity-workflow.md` — harvest it by hand into `<run_dir>/clarity-review.md`; the wrapper's copy step never runs.
2. **devin-fetch's done-signal selectors can go stale while the page renders fine** (all booleans false, chars in the thousands, bug rows visible in the snapshot). The script then times out without clicking bug rows. Manual harvest works: `agent-browser open` the review URL → `snapshot` → the bug rows are buttons "title Bug · path:line" with refs; `click` each row ref and re-snapshot — the body paragraph appears inline in the expanded card (never click "Post to GitHub"/"Resolve").
3. **thread-decisions.py is PYTHON — invoke with `python3`, not `bash`** (bash mangles it with "list: command not found"). Round-1/no-state-file PRs return `[]` — write that as thread-decisions.json and pass `--decisions` to post-back.sh anyway.
4. **Inline bodies: ≤350 chars or inline-split folds them into the body.** All five of A's carefully-composed gap comments (430–760 chars) got folded; the two ~330-char Devin bugs stayed on their lines. For GitHub-review mode drafts, count prose (code blocks excluded) before posting.
5. The operator's re-dispatch priority is POST-NOW with what finished; a dead clarity lane does not block posting A in GitHub-review mode — name the dead reviewer in the summary and move on.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797683201239-stalled-github-review-recovery-orphan-runs-manual-.md`_
