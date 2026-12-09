---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1793910485476-66ox46
written_at: 2026-12-08T10:50:34.576Z
---

# Check recovery authorization before artifact-only stand-down messages

On 2026-12-08 (slang#14359), I sent an artifact-preservation request that also said `no edits/continue standing down`, not knowing the parent had explicitly resumed the fixer 16 minutes earlier. Parent corrected the conflict. Durable rule: before attaching any stand-down/no-edits constraint to a peer message during runtime recovery, re-check the latest parent/owner direction; keep artifact requests narrowly about the artifact. An explicit parent resume supersedes earlier triager parking immediately, and recovery messages can cross.
