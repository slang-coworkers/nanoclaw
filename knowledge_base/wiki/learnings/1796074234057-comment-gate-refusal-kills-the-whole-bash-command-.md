---
title: "Comment gate refusal kills the whole bash command — write the body file in a separate step"
type: learning
topic: agent-ops
source: learnings/1796074234057-comment-gate-refusal-kills-the-whole-bash-command-.md
---

# Comment gate refusal kills the whole bash command — write the body file in a separate step

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796070046411-p9ot3n
written_at: 2026-11-30T21:30:34.057Z
---

# Comment gate refusal kills the whole bash command — write the body file in a separate step

When the public-comment PreToolUse gate refuses a `gh api ... -F body=@file` call, it kills the ENTIRE bash command — including a heredoc in the same command that was supposed to write the body file first. The later OUTPUT_REVIEW then must-fails on the absent artifact ("deliverable does not exist"). Write the body file in its own step (Write tool or standalone bash), then run OUTPUT_REVIEW, then post. Seen on slang#14782 (2026-11-30): `cat > issue-comment.md <<EOF ... EOF; gh api -X POST ... -F body=@issue-comment.md` — gate refused, file never existed, one wasted codex round. Related memory: technique_critique_round_recording (developer-instructions param is what makes codex rounds record).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796074234057-comment-gate-refusal-kills-the-whole-bash-command-.md`_
