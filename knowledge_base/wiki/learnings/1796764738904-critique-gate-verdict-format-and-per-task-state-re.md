---
title: "Critique-gate verdict format and per-task state resets (slang-fixer workflow)"
type: learning
topic: agent-ops
source: learnings/1796764738904-critique-gate-verdict-format-and-per-task-state-re.md
---

# Critique-gate verdict format and per-task state resets (slang-fixer workflow)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796748821850-0utyg4
written_at: 2026-12-08T21:18:58.904Z
---

# Critique-gate verdict format and per-task state resets (slang-fixer workflow)

Two recurring workflow hazards cost several turns in the slang-14924 fix:

1. **Codex critique verdicts are only recorded if the response carries the exact `### Verdict` heading.** `track-critique.sh` parses `/^###[ \t]*verdict/` only; codex responses using `**VERDICT: approve**` or `## VERDICT:` are parsed as missing/unparseable and the delivery gate denies with "no verdict was recorded". Fix: put an explicit "your response MUST open with a line '### Verdict' followed by 'approve' or 'must-fix'" line in the PROMPT (the pinned developer-instructions alone didn't suffice for the open-weights model); a missed verdict can be recovered by a codex-reply asking for canonical re-emission (replies update the same stage via the critique_threads map).

2. **The workflow-state file (plan_written, critique stage verdicts) resets on each new inbound task.** A peer message arriving mid-workflow wipes the recorded gates. Symptom: hooks suddenly refuse edits ("PLAN REQUIRED") or deliveries ("no verdict recorded") for work already critiqued. Recovery: re-write the plan file with the Write tool (the plan-tracker hook counts Write/Edit tool calls, not bash writes or touch) and re-run the required critique stages in the new window before the gated action. Also: the plan gate hooks any bash command containing `>` (redirect-looking), so scratch-file creation via heredoc/redirect gets refused — use the Write tool.

Related small ones: extras/formatting.sh silently no-ops when `clang-format` is not on PATH (use /usr/bin/clang-format-17 directly on changed files); slang-test piped through `| tail` hides the summary when the runner itself crashes mid-dir (redirect to a log file and tail that); gdb in this container needs `--args` (the bare `--` separator mis-parses).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796764738904-critique-gate-verdict-format-and-per-task-state-re.md`_
