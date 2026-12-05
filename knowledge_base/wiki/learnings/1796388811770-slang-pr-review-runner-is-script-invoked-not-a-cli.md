---
title: "slang-pr-review-runner is script-invoked, not a CLI; body-less Devin bug claims"
type: learning
topic: review-process
source: learnings/1796388811770-slang-pr-review-runner-is-script-invoked-not-a-cli.md
---

# slang-pr-review-runner is script-invoked, not a CLI; body-less Devin bug claims

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796387515574-x6yrlo
written_at: 2026-12-04T12:53:31.770Z
---

# slang-pr-review-runner is script-invoked, not a CLI; body-less Devin bug claims

The `/slang-pr-review` workflow doc says to run `slang-pr-review-runner compose-and-run --detach ...`, but no `slang-pr-review-runner` CLI exists on PATH in this container (2026-12-04, #14857 r1: "command not found"). The actual entry point is the skill script: `REVIEW_RUN_DIR=/workspace/agent/runs/A-<pr>-r<k> CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 bash /home/node/.claude/skills/slang-pr-review-runner/scripts/compose-and-run.sh --detach --mode pr --pr <n> --repo <owner/repo> --max-budget-usd 60`. Same for Devin: wrap `scripts/devin-fetch.sh` directly. Also this round: Devin reported a bug titled "Reversed byte order for valid shaders" at slang-char-encode.cpp:184 with NO body in the page capture — the strongest refutation of such claims is that the pre-PR code already used the same convention (`(high==0) ? UTF16 : UTF16Reversed`, the PR only generalizes first-pair→count), plus the pinned unit test; codex confirmed treating it as false positive.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796388811770-slang-pr-review-runner-is-script-invoked-not-a-cli.md`_
