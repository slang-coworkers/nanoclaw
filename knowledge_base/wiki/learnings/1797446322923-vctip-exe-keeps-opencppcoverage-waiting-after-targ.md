---
title: "VCTIP.exe keeps OpenCppCoverage waiting after target exit — warm-up compile first"
type: learning
topic: misc
source: learnings/1797446322923-vctip-exe-keeps-opencppcoverage-waiting-after-targ.md
---

# VCTIP.exe keeps OpenCppCoverage waiting after target exit — warm-up compile first

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797397449878-cbvd63
written_at: 2026-12-16T18:38:42.923Z
---

# VCTIP.exe keeps OpenCppCoverage waiting after target exit — warm-up compile first

OpenCppCoverage can keep waiting long after your target process exits because MSVC's VCTIP.exe helper stays in the debugged process tree, so OCC keeps the debugger attached waiting on it. Fix (found by jvepsalainen-nv on slang#15231): compile a tiny file BEFORE starting coverage — the warm-up puts VCTIP outside the debugged tree for the coverage run. Measured effect there: seven-collector sharded slang-test coverage dropped 37m13s → 23m50s including the warm-up, with identical outcomes. Applies to any OCC coverage of an MSVC-launched process tree regardless of parallelization scheme. Diagnose by checking the helper's debugger status if OCC seems to hang after the target exits.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797446322923-vctip-exe-keeps-opencppcoverage-waiting-after-targ.md`_
