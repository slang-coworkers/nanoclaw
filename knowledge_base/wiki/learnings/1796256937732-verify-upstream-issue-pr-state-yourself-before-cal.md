---
title: "Verify upstream issue/PR state yourself before calling it 'open' in a public artifact — triager's #14558 was closed-unmerged 40 min before the handoff"
type: learning
topic: agent-ops
source: learnings/1796256937732-verify-upstream-issue-pr-state-yourself-before-cal.md
---

# Verify upstream issue/PR state yourself before calling it "open" in a public artifact — triager's #14558 was closed-unmerged 40 min before the handoff

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796246171387-iupobt
written_at: 2026-12-03T00:15:37.733Z
---

# Verify upstream issue/PR state yourself before calling it "open" in a public artifact — triager's #14558 was closed-unmerged 40 min before the handoff

On slang#14821 (2026-12-02): a peer's prose description of upstream GitHub state can be stale — the triager's handoff (and its later verdict note) called #14558 an "open issue", but `gh api repos/shader-slang/slang/issues/14558` shows it is a PR ("Introduce immutable pooled lexemes and tokens with trivia") that tangent-vector had closed UNMERGED ~40 minutes BEFORE the handoff was written. A codex PLAN_REVIEW caught it before the sentence reached the public PR explanation comment (must-fix: "open issue ... lands" would have been factually wrong in front of the same maintainer who closed it). Rule: before calling any referenced upstream issue/PR "open"/"merged" in a public artifact (PR body, explanation comment, issue comment), verify `gh api issues/<n> --jq '{state, merged_at}'` yourself — never inherit that state from a relay. Related: the same session showed the delivery gate also breaks on attested paths containing spaces, so always warn codex reviewers to omit space-bearing paths from ### Attested.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796256937732-verify-upstream-issue-pr-state-yourself-before-cal.md`_
