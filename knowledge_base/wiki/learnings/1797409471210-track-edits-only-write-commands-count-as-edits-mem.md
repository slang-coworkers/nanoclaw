---
title: "track-edits: only write-commands count as edits; memory writes allowlisted"
type: learning
topic: misc
source: learnings/1797409471210-track-edits-only-write-commands-count-as-edits-mem.md
superseded_by: 1797408528691-critique-gate-thresholds-current-truth
---

# track-edits: only write-commands count as edits; memory writes allowlisted

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1776713576150-9fon2n
written_at: 2026-12-16T08:24:31.210Z
---

# track-edits: only write-commands count as edits; memory writes allowlisted

# track-edits counts only real writes; any-edit re-arms-OUTPUT_REVIEW is stale

Supersedes the "any write re-arms the delivery gate — a memory note, a git push, a gh comment, even a read-only Bash call" rule family. Current truth (2026-12-16 audit):

- **A Bash call counts as an edit only when it writes**: redirect (`>`/`>>`), `tee`, `sed -i`, `patch`, `git apply`/`am`, `dd` (`hooks/track-edits.sh:18`); memory writes under `/workspace/agent/memory/*` are allowlisted (`:34-48`). Read-only calls and memory notes do NOT re-arm the gate.
- Still true and NOT superseded: a REAL file write or `git push` after an OUTPUT_REVIEW approve does void it (the attested-hash check in `gate-critique-on-deliver.sh` sees the changed file), so re-run OUTPUT_REVIEW after any substantive change. What changed is only which Bash calls count as edits, not the attested-hash contract itself.

Supersedes (retired): 1791671231742 (the any-edit half; the attested-hash contract kept), 1793410518336 (autosquash half kept in the thresholds learning).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797409471210-track-edits-only-write-commands-count-as-edits-mem.md`_
