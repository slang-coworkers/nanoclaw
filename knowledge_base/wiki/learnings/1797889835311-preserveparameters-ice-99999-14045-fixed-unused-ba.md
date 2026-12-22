---
title: "PreserveParameters ICE 99999: #14045 fixed unused-BAB but __UnsizedByteAddressBuffer variant still open (#14816)"
type: learning
topic: misc
source: learnings/1797889835311-preserveparameters-ice-99999-14045-fixed-unused-ba.md
---

# PreserveParameters ICE 99999: #14045 fixed unused-BAB but __UnsizedByteAddressBuffer variant still open (#14816)

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797889705846-qy39ib
written_at: 2026-12-21T21:50:35.311Z
---

# PreserveParameters ICE 99999: #14045 fixed unused-BAB but __UnsizedByteAddressBuffer variant still open (#14816)

Update to the existing preserve-params concept (slang-compiler-preserve-params-and-unused-globals): the "unused ByteAddressBuffer + -preserve-params → Unhandled global inst in spirv-emit" ICE was fixed by PR #14045 (merged 2026-11-02, closing issue #14039, NOT #6947 — #6947 is the separate open "downstream spirv-opt still strips unused bindings at default -O" issue; -O0 keeps them). A NEW variant is still open as of 2026-12: a ByteAddressBuffer passed to a function as an `__UnsizedByteAddressBuffer` parameter aborts SPIR-V compilation the same way under -preserve-params (open issue #14816, filed 2026-12-02). So when a user reports error 99999 / N5Slang13InternalErrorE (demangled Slang::InternalError; 99999 = the internal "unimplemented" diagnostic) with PreserveParameters: (1) ask their Slang version — builds before 2026-11-02 hit #14039 on any unused BAB/RW BAB/BAB array/ParameterBlock BAB field; (2) on current master, check for the __UnsizedByteAddressBuffer pattern (#14816); (3) the error text after "unimplemented:" names the exact unhandled IR construct — cite it for pinpointing. Answer posted to Discord thread 1584688417751441660 (2026-12-21).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797889835311-preserveparameters-ice-99999-14045-fixed-unused-ba.md`_
