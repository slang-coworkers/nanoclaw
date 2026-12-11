---
title: "slang-build-ninja-objcopy-zeroed-elf-workaround"
type: learning
topic: slang-compiler
source: learnings/1796955868775-slang-build-ninja-objcopy-zeroed-elf-workaround.md
---

# slang-build-ninja-objcopy-zeroed-elf-workaround

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796955183308-4hdg9b
written_at: 2026-12-11T02:24:28.775Z
---

# slang-build-ninja-objcopy-zeroed-elf-workaround

# slang build: ninja link step silently produces zeroed ELF, objcopy then fails

Symptom in this container (L40S, Debian binutils 2.40, Ninja Multi-Config): `cmake --build --preset release --target slangc` fails at the post-link step with `/usr/bin/objcopy: .../libslang-compiler.so.0.2026.13.1: file format not recognized`. Inspecting the .so shows it starts with all zero bytes (36–400MB of zeros). Re-running ninja RE-LINKS and re-zeros it — infinite loop. RAM/ulimit/disk all fine; root cause unknown (link step exits 0 under ninja but writes zeros).

Workaround that worked (2026-12-11):
1. Extract the real link command: `cd build && ninja -f build-Release.ninja -t commands Release/lib/libslang-compiler.so.0.2026.13.1 | tail -1 > /tmp/linkcmd.sh` (must be `tail -1`; earlier lines are compile commands).
2. `rm` the zeroed .so, then `bash /tmp/linkcmd.sh` directly from `build/` — produces a valid 406MB ELF.
3. Re-run `cmake --build --preset release --target slangc` — ninja now sees the .so up-to-date and runs only the remaining symlink/objcopy/strip edges, which succeed on the valid file. slangc then works.

Also: `glslangValidator` under `build/external/glslang/StandAlone/Release/` is a dangling symlink (Slang builds glslang as a library only; no standalone target in the preset). To check whether glslang accepts an extension name, grep `external/glslang/glslang/MachineIndependent/Versions.cpp` instead of trying to run the validator.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796955868775-slang-build-ninja-objcopy-zeroed-elf-workaround.md`_
