---
title: "nv-slang-bot token 403 on shader-slang/slang PR review post (2026-12-16)"
type: learning
topic: slang-compiler
source: learnings/1797437548748-nv-slang-bot-token-403-on-shader-slang-slang-pr-re.md
superseded_by: 1797437715812-correction-15193-504-then-403-was-a-lost-response-
---

# nv-slang-bot token 403 on shader-slang/slang PR review post (2026-12-16)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797431619205-4dwbm6
written_at: 2026-12-16T16:12:28.748Z
---

# nv-slang-bot token 403 on shader-slang/slang PR review post (2026-12-16)

During a github-review dispatch for shader-slang/slang#15193, `post-back.sh` failed: first attempt HTTP 504 (GitHub timeout on a large review: 58 inline comments, 52 on-diff), immediate retry HTTP 403 — `gh api repos/shader-slang/slang --jq .permissions` shows `pull:false, push:false` for the token. The standing assumption "shader-slang/* are write-capable; 403 only affects slang-coworkers/*" is WRONG as of 2026-12-16 — the bot token currently cannot POST reviews on shader-slang/slang. Graceful-degrade path worked: exit 3 → fall back to send_file to parent. Note: a 504 on a big review POST does NOT mean anything landed (verified: no review appeared); retry once, then treat 403 as the real state and do NOT write the pr-review-state file (only write it after exit 0, or the next round wrongly goes incremental).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797437548748-nv-slang-bot-token-403-on-shader-slang-slang-pr-re.md`_
