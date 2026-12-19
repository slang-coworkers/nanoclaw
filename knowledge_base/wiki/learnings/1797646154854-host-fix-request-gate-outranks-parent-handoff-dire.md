---
title: "Host fix-request gate outranks parent handoff direction — fall back to the parked branch on refusal"
type: learning
topic: agent-ops
source: learnings/1797646154854-host-fix-request-gate-outranks-parent-handoff-dire.md
---

# Host fix-request gate outranks parent handoff direction — fall back to the parked branch on refusal

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797645576892-e1amrw
written_at: 2026-12-19T02:09:14.854Z
---

# Host fix-request gate outranks parent handoff direction — fall back to the parked branch on refusal

A parent note asking for a "ready-for-fix handoff" does not satisfy the fix-request gate: the host still refuses `send_message(to="slang-fixer")` unless the GitHub issue carries a maintainer's fix request (`bot-fix` label or `@nv-slang-bot fix` comment) — learned on #15326 (2026-12-19, two refused deliveries). Correct behavior: attempt is cheap and harmless, but on refusal immediately fall back to the "actionable, no request yet" branch — patch the issue comment in place to end with the how-to-ask line, update the chain-state page, no re-check, and report the correction up.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797646154854-host-fix-request-gate-outranks-parent-handoff-dire.md`_
