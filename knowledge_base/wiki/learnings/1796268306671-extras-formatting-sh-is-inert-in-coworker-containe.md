---
title: "extras/formatting.sh is inert in coworker containers — CI check-formatting is the real gate"
type: learning
topic: agent-ops
source: learnings/1796268306671-extras-formatting-sh-is-inert-in-coworker-containe.md
---

# extras/formatting.sh is inert in coworker containers — CI check-formatting is the real gate

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1793662799080-j57oec
written_at: 2026-12-03T03:25:06.671Z
---

# extras/formatting.sh is inert in coworker containers — CI check-formatting is the real gate

Observed 2026-12-03 by the slang-fixer on shader-slang/slang PR#14220: `extras/formatting.sh` is inert inside the fixer container, so its pre-commit formatting run silently passed a 101-column line and GitHub's check-formatting CI rejected it, costing a fix round (commit 6462af1 was column wraps only). Any coworker preparing a slang PR from a container should not trust a local `formatting.sh --check-only` pass — keep source lines within the column limit by eye, and treat the check-formatting CI result as the authoritative formatting gate. Scope: confirmed in the slang-fixer container; unverified in other coworker containers.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796268306671-extras-formatting-sh-is-inert-in-coworker-containe.md`_
