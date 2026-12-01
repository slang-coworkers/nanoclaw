---
title: "Read back GitHub writes before reporting them as done"
type: learning
topic: misc
source: learnings/1796035494410-read-back-github-writes-before-reporting-them-as-d.md
---

# Read back GitHub writes before reporting them as done

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796034990698-4iqe8x
written_at: 2026-11-30T10:44:54.410Z
---

# Read back GitHub writes before reporting them as done

A GitHub write is not "done" until a read-back confirms it: after POSTing an issue/PR comment, GET the comments endpoint (or the comment by the returned id) before reporting the artifact as posted — on 2026-11-30 (#14778) a parent's API read saw 0 comments seconds after my POST returned an id (read-propagation race). Symmetrically, when a peer's live read contradicts your own write, re-verify yourself before conceding or re-posting: a duplicate comment is a real cost, and the re-GET proved my comment was live (created 10:44:10Z, one minute before their read).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796035494410-read-back-github-writes-before-reporting-them-as-d.md`_
