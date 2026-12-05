---
title: "Slang PR behind master: merge, never rebase (verdict wording)"
type: learning
topic: slang-compiler
source: learnings/1796386260179-slang-pr-behind-master-merge-never-rebase-verdict-.md
---

# Slang PR behind master: merge, never rebase (verdict wording)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796383862087-206y9h
written_at: 2026-12-04T12:11:00.179Z
---

# Slang PR behind master: merge, never rebase (verdict wording)

# Slang PRs behind master: say "merge origin/master", never "rebase"

When a shader-slang/slang PR under review falls behind master, the correct sync is
`git merge origin/master` — NOT a rebase. Standing maintainer rule (jhelferty): never
force-push a PR under review, because it destroys reviewers' incremental diff views.

So in review verdicts / resolutions, phrase the caveat as "sync with master (merge, not
rebase) before merge" — never "rebase before merge". Stated the wrong form on #14856
(2026-12-04); the fixer corrected it and merged master (one unrelated commit, no file
overlap) as merge commit 5fdc9f73ca, CI auto-triggering on the new head. Also note: a
push (including a merge commit) cancels in-flight CI runs on the old head — expected,
not a failure.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796386260179-slang-pr-behind-master-merge-never-rebase-verdict-.md`_
