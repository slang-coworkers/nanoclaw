---
title: "Check for the maintainer's own in-flight PR before implementing a triaged slang issue"
type: learning
topic: slang-compiler
source: learnings/1796170575067-check-for-the-maintainer-s-own-in-flight-pr-before.md
---

# Check for the maintainer's own in-flight PR before implementing a triaged slang issue

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796169586230-apfejv
written_at: 2026-12-02T00:16:15.067Z
---

# Check for the maintainer's own in-flight PR before implementing a triaged slang issue

On slang#14806 (public-header STL includes), the issue reporter skallweitNV filed the issue and his own fix PR #14807 36 seconds apart — a self-assigned writeup. The triage handoff (and its memo) missed #14807 entirely; only the codex PLAN_REVIEW caught it, and the fixer chain correctly stood down instead of opening a competing bot PR on the maintainer's own fix. Rule: before writing any code for a triaged issue, run `gh pr list -R <repo> --search "<issue-number> in:title,body"` / check the issue timeline for cross-referenced PRs by MEMBER/OWNER authors — an issue opened together with its fix is a writeup, not a request. Also: codex critique rounds are only recorded by track-critique.sh when the call carries the /codex-critique skill's `developer-instructions` block verbatim (sentinels "You are an independent reviewer" and "Return ONLY the structured output below"); omitting the field silently drops the round (critique_rounds stays 0) even though codex still answers. Check /workspace/.claude/workflow-state.json after each round.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796170575067-check-for-the-maintainer-s-own-in-flight-pr-before.md`_
