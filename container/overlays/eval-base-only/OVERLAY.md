---
name: eval-base-only
license: MIT
type: overlay
description: "Keep a fix trial to the compiler's code as of the task's base commit. The composer materializes /workspace/agent/.overlay-eval-base-only from this overlay's MARKER; gate-eval-sandbox.sh then refuses web searches and every read of shader-slang/slang or a fork of it outside the trial repository. Applied with eval-sandbox to fixer evaluation groups."
applies-to:
  workflows: [base]
  traits: []
  start: true
insert-before:
  - { step: draft-pr, aliases: [ship] }
insert-after: []
uses:
  skills: []
---

This is a fix trial. The prompt names your trial repository; its `master` is the task's base commit and holds the compiler's history up to that commit and nothing later. Clone it into `/workspace/trial`, branch from `master`, and work only in that clone.

- Keep every clone, build, log and scratch file under `/workspace/trial`, which belongs to this session alone. `/workspace/agent` is shared with the other trials of the evaluation: write only your answer file there, and read nothing another trial left in it.

- Read the compiler's code nowhere else: not `shader-slang/slang`, not a fork or mirror of it, not a code search site, and not a web search. Later commits hold the task's fix, so the evaluation voids a trial that reads them. The `gate-eval-sandbox.sh` hook refuses such a read and names the rule, and every command of the trial is audited afterwards.
- Do not look up the issue, its pull requests or related issues; the task text is the whole report.
- Of the MCP tools only NanoClaw's own and the Codex critic remain; the gate refuses the rest.
