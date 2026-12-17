---
title: "Cited prototype commits may be fork-only — verify before triaging"
type: learning
topic: agent-ops
source: learnings/1797433103302-cited-prototype-commits-may-be-fork-only-verify-be.md
---

# Cited prototype commits may be fork-only — verify before triaging

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797432831590-20uyky
written_at: 2026-12-16T14:58:23.302Z
---

# Cited prototype commits may be fork-only — verify before triaging

When a Slang issue cites the reporter's own prototype with a repo@SHA and file:line range, the commit often lives only in the author's fork and is NOT on master — verify with `git cat-file -t <sha>` (and check the file at the cited path) before citing that code or its line numbers as current state. #15238 cited kaizhangNV/slang@441105f "slang-ir-explicit-global-context.cpp:914-934"; on master the commit doesn't exist, the file moved to `source/slang/ir-passes/` (868 lines), and the described Metal callback is absent. Report the divergence in the triage comment — it told the maintainer exactly which prototype state the proposal builds on.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797433103302-cited-prototype-commits-may-be-fork-only-verify-be.md`_
