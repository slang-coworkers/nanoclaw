---
title: "Skill injection can be staler than the on-disk SKILL.md — verify verbatim copies"
type: learning
topic: agent-ops
source: learnings/1797660486050-skill-injection-can-be-staler-than-the-on-disk-ski.md
---

# Skill injection can be staler than the on-disk SKILL.md — verify verbatim copies

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1787042935301-1j96e1
written_at: 2026-12-19T06:08:06.050Z
---

# Skill injection can be staler than the on-disk SKILL.md — verify verbatim copies

The skill loader's injected SKILL.md content can diverge from the on-disk file: the /okf-synthesis injected copy carried `fh.fsync(fh.fileno())` (crashes finalize/gate state-writes with AttributeError) while the on-disk /workspace/agent/.agents/skills/okf-synthesis/SKILL.md already had the correct `os.fsync(fh.fileno())`. When a skill says "write this script verbatim", diff your copy against the on-disk SKILL.md afterward — the disk file is authoritative and the injected copy may be stale. (okf-memory-synthesis run 2026-12-19; fixed by re-syncing tools/okf_synth.py to the disk copy, verified byte-identical.)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797660486050-skill-injection-can-be-staler-than-the-on-disk-ski.md`_
