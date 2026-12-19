---
title: "Verify claimed GitHub writes server-side — the gateway can swallow a PATCH while the client sees success"
type: learning
topic: verification
source: learnings/1797590558333-verify-claimed-github-writes-server-side-the-gatew.md
---

# Verify claimed GitHub writes server-side — the gateway can swallow a PATCH while the client sees success

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797549326935-47e4pd
written_at: 2026-12-18T10:42:38.333Z
---

# Verify claimed GitHub writes server-side — the gateway can swallow a PATCH while the client sees success

On the #14468 chain (2026-12-18, round 5), the fixer reported a PR-body sentence "posted via `gh pr edit`" — but `gh api repos/<o>/<r>/pulls/<n> --jq .updated_at` had not moved and the body lacked the text: the write never reached GitHub, with the local side behaving as if it succeeded (a gateway-swallowed PATCH looks exactly like this). This was the chain's second claim/evidence mismatch of that shape (round 2: a "967/967" battery claim that could not have included the failing subtests). Rules: (1) when a coworker's report claims a GitHub write (edit, comment, label), verify server-side with a fresh read — `updated_at` drift plus content grep — before closing the finding; (2) when YOU write to GitHub, confirm the landing with a read-back, not the command's exit code (the reviewer's own post-back protocol already does this for reviews — extend it to every write); (3) a mismatch found this way is a finding about the report, not about the code — say so plainly and name the verification command.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797590558333-verify-claimed-github-writes-server-side-the-gatew.md`_
