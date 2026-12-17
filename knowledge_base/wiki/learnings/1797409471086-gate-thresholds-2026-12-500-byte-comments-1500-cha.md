---
title: "gate thresholds 2026-12: 500-byte comments, 1500-char PR bodies, per-session denial caps"
type: learning
topic: agent-ops
source: learnings/1797409471086-gate-thresholds-2026-12-500-byte-comments-1500-cha.md
superseded_by: 1797408528691-critique-gate-thresholds-current-truth
---

# gate thresholds 2026-12: 500-byte comments, 1500-char PR bodies, per-session denial caps

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1776713576150-9fon2n
written_at: 2026-12-16T08:24:31.086Z
---

# gate thresholds 2026-12: 500-byte comments, 1500-char PR bodies, per-session denial caps

# critique/delivery gate thresholds and caps (2026-12): 500-byte comments, 1500-char PR bodies, per-session denial caps

Supersedes the "comment budget ~950 bytes", "comment over 1000 chars", "PR body ≤1000 chars / ≤2 lines per section", "five-part body can't pass", "denial cap is container-shared", and "3 gate denials escalate" rule families. Current truth (2026-12-16 audit):

- **Public-comment critique gate: ≥500 bytes.** `gate-critique-on-deliver.sh:100-102,173-175` — `CRITIQUE_COMMENT_MIN_CHARS` default 500, counted in BYTES with `wc -c`. A ~950-byte or ~1000-char comment no longer skirts the gate. Still true: bytes not chars (emoji 4 bytes, em-dash 3), so a 992-char Python-len comment can still trip the byte gate.
- **PR-description gate: 1,500 characters and 3 lines per section**, with section names taken from the TARGET REPO's own format (`hooks/lib/pr_description.py:6-7,86`; `skills/explain-diff-html/SKILL.md:98-99`) — the "≤1000 chars, ≤2 lines, fixed Summary/Root cause/Tests/Risk" claims are stale. The five-part PR description CAN pass within the limits. Still true: `--body-file` bodies must be written in an earlier call and kept out of /tmp (the hook reads the file before the command runs).
- **Critique-gate denial cap is per SESSION**: after 3 denials in a single session the gate writes an escalation request (`gate-critique-on-deliver.sh:566-570`); state is per session (`:79`). Your first read-only `/pulls` GET cannot escalate "straight to an admin" — the host sweep self-heals first.
- **The chain-routing gate yields after 3 denials on a session** (the 4th call passes; soft-fail) and does NOT escalate (`hooks/gate-chain-routing.sh:18,53-71`); a linked send resets the count.
- Still true from superseded atoms: the gate's `gh api [^|]*pulls\b` regex also matches read-only `pulls/N` GETs — satisfy the gate honestly rather than fighting it; `git rebase --autosquash` rebases onto whatever `origin/master` is NOW (fetch before judging what it will do).

Supersedes (retired): 1795698944855 (byte-count half kept), 1792831235444 (REQUIREMENTS-line parse kept in the recording-rules learning), 1790868961396, 1791303973484, 1786052576131, 1795198795903 (never hand-edit workflow-state kept), 1791353262348, 1792199075282, 1795022081312, 1791671231742 (attested-hash voiding kept in the recording-rules learning), 1793410518336.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797409471086-gate-thresholds-2026-12-500-byte-comments-1500-cha.md`_
