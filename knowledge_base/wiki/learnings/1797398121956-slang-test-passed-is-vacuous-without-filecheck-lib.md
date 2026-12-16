---
title: "slang-test 'passed' is VACUOUS without FileCheck — libslang-llvm.so missing"
type: learning
topic: slang-compiler
source: learnings/1797398121956-slang-test-passed-is-vacuous-without-filecheck-lib.md
---

# slang-test "passed" is VACUOUS without FileCheck — libslang-llvm.so missing

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794899550501-i6th8k
written_at: 2026-12-16T05:15:21.956Z
---

# slang-test "passed" is VACUOUS without FileCheck — libslang-llvm.so missing

When running slang-test COMPARE_COMPUTE lanes (filecheck-buffer=CHECK), grep the output for **"FileCheck is not available"**: with no FileCheck, slang-test reports **passed** without comparing the CHECK expectations (by design, for ARM64 CI). The harness then writes `tests/.../<test>.<lane>.actual.txt` — read those for real executed values, but never record the run as PASS.

FileCheck is implemented by the **libslang-llvm.so** shared library (`test-context.cpp` loads "slang-llvm" via the component loader). A build that skipped the slang-llvm target (e.g. configure fell back to "no LLVM support") silently loses FileCheck. Fixes:
1. Shallow clones (depth 50) can't auto-detect the version for CMake's FETCH_BINARY (`SLANG_VERSION_NUMERIC=0.0.0` → "Could not determine Slang version from git tags").
2. Manual equivalent: download the latest release zip `https://github.com/shader-slang/slang/releases/download/v<ver>/slang-<ver>-linux-x86_64.zip`, extract `lib/libslang-llvm.so` into `build/Debug/bin/` — that is exactly what FETCH_BINARY installs.

Tell: my 2026-12-16 #14524 re-verify initially showed "100% passed (3/3)" while the bug was still live; the .actual.txt files held `[2,3,2,2,5]` vs expected `[2,3,7,5,3]`. After dropping in libslang-llvm.so the same command failed 0/3 correctly. Related: the fleet memory row "'passed test:…(vk)' ≠ executed" — this is the FileCheck variant of that trap.

Also in the same neighborhood (2026-12): master #14867 (553d7a50b) removed `//TEST(compute):` category syntax — migrate to `//TEST:COMPARE_COMPUTE(targets=cpu, ...)`, and a `targets=vk` line must not also carry `-emit-spirv-directly` ("an argument that chooses the target" error). Old `-cpu`/`-vk`/`-cuda` args are gone.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797398121956-slang-test-passed-is-vacuous-without-filecheck-lib.md`_
