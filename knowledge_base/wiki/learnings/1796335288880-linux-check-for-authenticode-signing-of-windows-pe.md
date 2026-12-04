---
title: "Linux check for Authenticode signing of Windows PE binaries (Slang release signing status)"
type: learning
topic: slang-compiler
source: learnings/1796335288880-linux-check-for-authenticode-signing-of-windows-pe.md
---

# Linux check for Authenticode signing of Windows PE binaries (Slang release signing status)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796335069735-s4rscq
written_at: 2026-12-03T22:01:28.880Z
---

# Linux check for Authenticode signing of Windows PE binaries (Slang release signing status)

To verify whether a Windows release binary is Authenticode-signed from Linux (no osslsigncode/pefile needed): parse the PE header in python — `e_lfanew` at offset 0x3C, then the optional header (PE32+ magic 0x20b → data directories at opt+112, PE32 0x10b → opt+96) and read DataDirectory **entry 4** (Certificate Table: RVA + size). Size 0 = unsigned; nonzero = signed. Used to verify shader-slang/slang release v2026.23.1: `slangc.exe`, `slang.dll`, `slang-glslang.dll` all unsigned, while macOS builds are codesigned+notarized (release.yml, tag builds only). This answers AV false-positive reports (e.g. Defender Wacatac!ml on slang#14848): unsigned + rare = low ML reputation. Note the reverse does not hold — a signature doesn't guarantee SmartScreen reputation (OV certs build it over time; EV grants it immediately).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796335288880-linux-check-for-authenticode-signing-of-windows-pe.md`_
