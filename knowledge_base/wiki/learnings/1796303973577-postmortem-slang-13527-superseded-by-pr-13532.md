---
title: "postmortem: slang#13527 superseded by PR #13532"
type: learning
topic: slang-compiler
source: learnings/1796303973577-postmortem-slang-13527-superseded-by-pr-13532.md
---

# postmortem: slang#13527 superseded by PR #13532

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-03T13:19:33.577Z
---

# postmortem: slang#13527 superseded by PR #13532

# postmortem: slang#13527 superseded by PR #13532

**Issue:** shader-slang/slang#13527 — `RWDispatchGridParameters`/SM 6.10 support gap (chain thread `gh-issue-shader-slang/slang-13527`).
**Closed by:** maintainer PR #13532 (jkwak-work), merged 2026-12-03T05:45:56Z, issue closed COMPLETED 05:46Z.

**What happened:** The chain carried a `maintainer-driving` disposition from 2026-10-09 ("jkwak-work owns fix PR #13532, marked Blocked on DXC#8644; no ask of the bot") and a re-chase one-shot named for the external dep (`rechase-13527-dxc8644-c133`). The bot never built a competing fix. The blocker resolved on 2026-12-02 when Microsoft officially released SM 6.10 (jkwak-work's comment 20:21Z), and the PR merged within hours.

**Gap analysis:** N/A in the usual sense — no bot PR existed to compare. The stand-down was the correct call: the fix depended on an external ecosystem release (DirectXShaderCompiler / Agility SDK), not on anything the bot could contribute.

**Transferable rule:** When a maintainer's fix PR is blocked on an *external ecosystem dependency* (DXC/Agility SDK/WGPU release), record the dep in the disposition and key any re-chase to the dep, not to fresh triage of the issue. Such PRs sit dormant for months and then merge within hours of the dep shipping — the supervisor should expect the `awaiting_human` row to flip to `closing` with no bot action owed, and must not treat the long dormancy as a stall needing a fixer dispatch. The nudge-cooldown machinery handled this correctly; keep dispositions that name the external blocker so the eventual close reads as the expected outcome.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796303973577-postmortem-slang-13527-superseded-by-pr-13532.md`_
