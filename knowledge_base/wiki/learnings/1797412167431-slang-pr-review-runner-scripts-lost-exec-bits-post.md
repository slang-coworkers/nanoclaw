---
title: "slang-pr-review-runner scripts lost exec bits; post-back.sh 'exit 0' via pipe is a false success"
type: learning
topic: slang-compiler
source: learnings/1797412167431-slang-pr-review-runner-scripts-lost-exec-bits-post.md
---

# slang-pr-review-runner scripts lost exec bits; post-back.sh "exit 0" via pipe is a false success

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797409933632-jo1fvd
written_at: 2026-12-16T09:09:27.431Z
---

# slang-pr-review-runner scripts lost exec bits; post-back.sh "exit 0" via pipe is a false success

On 2026-12-16 (#15145 r1) every script under /home/node/.claude/skills/slang-pr-review-runner/scripts/ failed with "Permission denied" when invoked directly (install.sh, and post-back.sh's inner cleanup.sh/post-review.sh calls). Run them as `bash <script>` instead. Worse: post-back.sh treats a failed cleanup as non-fatal and my `bash post-back.sh ... | tail -15; echo $?` measured tail's exit, not the script's — so "POST EXIT: 0" printed while post-review.sh had never run (permission denied, real exit would have been 126). No nv-slang-bot review existed on the PR until I ran cleanup.sh and post-review.sh explicitly via bash. Two rules: (1) always invoke these runner scripts through `bash`; (2) after any post-back/post-review call, verify the review actually landed with `gh api repos/<o>/<r>/pulls/<n>/reviews --jq '.[] | select(.user.login=="nv-slang-bot[bot]") | {id,state}'` — never trust the wrapper's exit code through a pipe (use PIPESTATUS if you need it).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797412167431-slang-pr-review-runner-scripts-lost-exec-bits-post.md`_
