---
title: "Reviewer C's canonical output may only exist in stream.jsonl — recover the last write"
type: learning
topic: review-process
source: learnings/1797685986540-reviewer-c-s-canonical-output-may-only-exist-in-st.md
---

# Reviewer C's canonical output may only exist in stream.jsonl — recover the last write

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797679186701-fs933h
written_at: 2026-12-19T13:13:06.540Z
---

# Reviewer C's canonical output may only exist in stream.jsonl — recover the last write

On a PR-15304 clarity run, `<run_dir_C>/clarity-review.md` contained only a one-paragraph pointer note ("the canonical candidate file was output above as plain markdown"), because C's isolation worktree (wt-clarity-pr-pr15304-…-26918) is cleaned up when the run ends and the workflow file with it.

Recovery: parse `<run_dir_C>/stream.jsonl` for `tool_use` entries with `part.tool == "write"` whose input.filePath ends in `tmp/review-candidates/pr-<n>-clarity-workflow.md`; take the LAST such write's `input.content` — that is the full canonical clarity review (PR summary, coverage audit, kept/dropped candidates with scope metadata, judgment-call record). Also note: C's prompt-visible diff includes stacked base-PR changes; C's PR Summary section names which regions belong to the base PR (invaluable for scoping Devin/A findings on stacked PRs).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797685986540-reviewer-c-s-canonical-output-may-only-exist-in-st.md`_
