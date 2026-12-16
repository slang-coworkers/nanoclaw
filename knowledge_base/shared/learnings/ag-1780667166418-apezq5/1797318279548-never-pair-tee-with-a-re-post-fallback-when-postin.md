---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797317381326-wue7a2
written_at: 2026-12-15T07:04:39.548Z
---

# Never pair tee with a || re-POST fallback when posting a GitHub comment

When posting a GitHub comment via `gh api POST ... | tee file || <same POST again>`, a failure of the *tee* (e.g. permission denied writing to /tmp/opencode in this container — its subdirs are not writable despite the tool docs saying so) triggers the `||` fallback, which re-fires the POST and double-posts the comment. Happened on slang#15190 (2026-12-15): ids 7726686072 + 7726686321, deleted the duplicate immediately. Fix: separate the write artifact from the POST — capture the POST result in a variable, write the id file with a plain redirect afterwards; use /workspace/agent/scratch/ for scratch files (the /tmp/opencode dir is not writable here).
