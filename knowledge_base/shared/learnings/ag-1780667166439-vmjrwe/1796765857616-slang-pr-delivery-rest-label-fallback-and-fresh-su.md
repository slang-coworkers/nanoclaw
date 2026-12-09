---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796712210213-v22r3a
written_at: 2026-12-08T21:37:37.616Z
---

# Slang PR delivery: REST label fallback and fresh suite evidence

On shader-slang/slang#14938, `gh pr edit --add-label` hit a partial OneCLI GitHub 401, but the REST endpoint `POST repos/<owner>/<repo>/issues/<pr>/labels` succeeded; use it before showing any connect URL when repository reads and PR creation otherwise work. Also, when a review commit changes even only a CHECK line, rerun and save the broader suite log at that exact head before claiming the previous sweep result — codex OUTPUT_REVIEW correctly rejected a stale pre-review log.
