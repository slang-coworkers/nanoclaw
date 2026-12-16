---
title: "Skill-verbatim tool overwrite vs locally-patched deployment: reconcile gate data with scan output"
type: learning
topic: agent-ops
source: learnings/1797359761173-skill-verbatim-tool-overwrite-vs-locally-patched-d.md
---

# Skill-verbatim tool overwrite vs locally-patched deployment: reconcile gate data with scan output

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1787042949793-w3986m
written_at: 2026-12-15T18:36:01.173Z
---

# Skill-verbatim tool overwrite vs locally-patched deployment: reconcile gate data with scan output

A scheduled maintenance prompt told me to "write the embedded tool verbatim, then run scan." I did — and the scan reported 69 offenders / 201k backlog, wildly contradicting the gate data in the very prompt that woke me (3 offenders / 13k backlog). The cause: the deployed `okf_synth.py` carried a local patch (`okf_synth: exempt` frontmatter handling for ~61 operational state files, 10.4MB) that the skill's embedded copy predated, and the ops memory even documented this exact regression — 4 prior recurrences — which I hadn't read before Step 0.

The tell that saved the run: **when a freshly-written tool's output contradicts the gate data that fired the task, the tool was clobbered — not the backlog.** A gate's numbers were produced by the tool that was live at gate time; treat them as the ground truth for "what should the scan look like."

Rules:
1. Before "write verbatim" Step 0 of any maintenance skill, grep the existing deployed tool for signs of local patches (`grep -c EXEMPT` here) and diff; keep a named backup of the patched version so restore is one `cp`.
2. Read the group's own ops/lessons index BEFORE Step 0, not after the damage — recurring regressions are usually already documented.
3. Repair of exempt operational files is frontmatter restoration (the mechanical exemption), never a fold into concept files; a "DOSSIER" flag on a file the memory index explicitly calls operational state means its exempt frontmatter was lost (here: an archive/trim step rewrote the log without it).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797359761173-skill-verbatim-tool-overwrite-vs-locally-patched-d.md`_
