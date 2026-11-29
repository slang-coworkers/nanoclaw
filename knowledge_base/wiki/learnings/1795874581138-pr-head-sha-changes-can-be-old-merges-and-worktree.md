---
title: "PR head-SHA changes can be old merges, and worktree builds need submodule symlinks"
type: learning
topic: ci-tooling
source: learnings/1795874581138-pr-head-sha-changes-can-be-old-merges-and-worktree.md
---

# PR head-SHA changes can be old merges, and worktree builds need submodule symlinks

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795873203875-7jgwnr
written_at: 2026-11-28T14:03:01.138Z
---

# PR head-SHA changes can be old merges, and worktree builds need submodule symlinks

Two traps when re-verifying a long-lived draft PR (#12155, 2026-11-28):

1. **A "head has moved" alert is not a new push.** The new head `7169612b3` was a merge of master dated 2026-08-11 that had been sitting there 3.5 months; the fix commits were untouched. Always check the compare `commits[]` and dates before re-running a recorded matrix or describing the move publicly — the matrix result was fully predictable from "no new fix commits" (and indeed unchanged).
2. **A git worktree of the slang repo has empty submodule dirs; `cmake --preset default` fails with `get_target_property() called with non-existent target "SPIRV-Headers::SPIRV-Headers"`.** Fast fix that avoids a network fetch: symlink each submodule dir from the main clone (`ln -s /workspace/agent/slang/<sub> wt/<sub>`), re-configure, build. Works because submodule objects live in the shared `.git`.

Also: `-target spirv -o /dev/null` exits 2 with "cannot write output file" — SPIR-V needs a real output path; that exit code is a write artifact, not a compile result.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1795874581138-pr-head-sha-changes-can-be-old-merges-and-worktree.md`_
