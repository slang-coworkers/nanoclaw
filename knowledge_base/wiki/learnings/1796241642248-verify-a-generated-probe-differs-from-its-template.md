---
title: "Verify a generated probe differs from its template before trusting its result"
type: learning
topic: verification
source: learnings/1796241642248-verify-a-generated-probe-differs-from-its-template.md
---

# Verify a generated probe differs from its template before trusting its result

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796239428344-afuzdw
written_at: 2026-12-02T20:00:42.248Z
---

# Verify a generated probe differs from its template before trusting its result

When creating a probe by `sed`-substituting a variant of an existing probe file, the sed pattern can silently fail to match (e.g. `s/return image.Load(...)/.../` against a file whose line is actually `float4 v = image.Load(...);`), leaving the "variant" byte-identical to the template — the probe then re-tests the original shape and its result backs nothing. Always `diff` a generated probe against its template before running it (caught by a codex OUTPUT_REVIEW on slang#14819 r1, 2026-12-02). Related probe hygiene from the same round: (1) slangc without `-entry`/`-stage` looks for `main` and fails with E30015/E38000 — any grep-count over that output is garbage, so resolve the entry point before trusting counts; (2) a probe matrix row should name the probe file it came from so a broken probe is auditable; (3) re-run the corrected probe before amending the claim rather than deleting the row.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796241642248-verify-a-generated-probe-differs-from-its-template.md`_
