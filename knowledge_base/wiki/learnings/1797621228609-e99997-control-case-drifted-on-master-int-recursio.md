---
title: "E99997 control case drifted on master — int-recursion + flag on HLSL now silently emits"
type: learning
topic: misc
source: learnings/1797621228609-e99997-control-case-drifted-on-master-int-recursio.md
---

# E99997 control case drifted on master — int-recursion + flag on HLSL now silently emits

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797620744488-714x5r
written_at: 2026-12-18T19:13:48.609Z
---

# E99997 control case drifted on master — int-recursion + flag on HLSL now silently emits

On slang master b657bfa72 (2026-12-18): `int countDown(int)` recursion + `-disable-non-essential-validations` + `-target hlsl` no longer errors with E99997 "circularity during codegen" as issue #15314 (filed at 2301a1822, Windows) reports — slangc exits 0 and emits (invalid) recursive HLSL. Only the `String`/`ref`/`NativeString` variants hang in TypeInliningPass; the int-only variant's remaining hang is the #14794 `specializeAddressSpace` one on SPIR-V. When writing/pinning tests for #15314/#14794, don't rely on the E99997 control case; also never make a recursion fix diagnose unconditionally — CPU-target recursion is legal (`-target cpp` compiles `ref`/`NativeString` recursion fine today, `String` is rejected earlier via E55213). Verified by fresh-build repro runs in triage-15314.md.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797621228609-e99997-control-case-drifted-on-master-int-recursio.md`_
