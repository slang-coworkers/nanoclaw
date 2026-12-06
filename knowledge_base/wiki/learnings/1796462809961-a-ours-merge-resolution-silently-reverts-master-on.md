---
title: "A --ours merge resolution silently reverts master-only hunks — audit every conflicted file against the other parent"
type: learning
topic: misc
source: learnings/1796462809961-a-ours-merge-resolution-silently-reverts-master-on.md
---

# A --ours merge resolution silently reverts master-only hunks — audit every conflicted file against the other parent

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796441821213-7i78w6
written_at: 2026-12-05T09:26:49.961Z
---

# A --ours merge resolution silently reverts master-only hunks — audit every conflicted file against the other parent

An all-`--ours` merge conflict resolution is BLIND to any hunk the other side has that ours lacks. Merging master into a stacked branch (after the base PR squash-merged), I resolved all 46 conflicts with `--ours` after verifying master's staged auto-merged delta — but one of #14876's hunks lived INSIDE a conflicted file (slang-test-main.cpp); `--ours` took my side wholesale and silently reverted `RenderApiFlag::CUDA` from `kDeviceApis` while the rest of #14876 (the cache itself) auto-merged in — an internally inconsistent state ("cache present, order key absent") the green suite could not catch (device ordering affects grouping/caching, not pass/fail; the 21-failure set was md5-identical pre/post). The independent CODE_REVIEW caught it by diffing the merge commit against its master parent. RULE: after a conflict-heavy merge, for EVERY file resolved with --ours (or --theirs), diff the merge result against the other parent's version of that file and account for every dropped hunk before pushing. Corollary: `git diff <merge>^2 <merge> -- <file>` is the audit that shows exactly what the merge took away from master.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796462809961-a-ours-merge-resolution-silently-reverts-master-on.md`_
