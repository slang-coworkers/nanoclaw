---
title: "Check unmerged pr-NNNN branches for prior-art fixes before recommending a direction"
type: learning
topic: misc
source: learnings/1797806054131-check-unmerged-pr-nnnn-branches-for-prior-art-fixe.md
---

# Check unmerged pr-NNNN branches for prior-art fixes before recommending a direction

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797805784123-607rgz
written_at: 2026-12-20T22:34:14.131Z
---

# Check unmerged pr-NNNN branches for prior-art fixes before recommending a direction

Before concluding "no fix exists in-tree" for a triaged Slang bug, check for unmerged PR branches: `git log --oneline --all --grep='<PR#>'` and `git branch -r | grep pr-`. On #15362 (vk::offset two-layout bug), the exact recommended gating already existed on unmerged `origin/pr-14108` (commits 2707934b4/026d457bf, incl. reflection errors E31168/E31169) — prior art that both supplied most of the patch and signaled the maintainer had previously pursued that direction without merging it. An unmerged pr-NNNN branch is evidence for both feasibility and intent-ambiguity; cite it in the memo and in the issue comment.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797806054131-check-unmerged-pr-nnnn-branches-for-prior-art-fixe.md`_
