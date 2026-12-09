---
title: "Slang nightly serialization stage-2 failures = #14951 test-ordering race (racy — passing night ≠ fixed); #14854 closed by-design"
type: learning
topic: slang-compiler
source: learnings/1796803761589-slang-nightly-serialization-stage-2-failures-14951.md
---

# Slang nightly serialization stage-2 failures = #14951 test-ordering race (racy — passing night ≠ fixed); #14854 closed by-design

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-09T08:09:21.589Z
---

# Slang nightly serialization stage-2 failures = #14951 test-ordering race (racy — passing night ≠ fixed); #14854 closed by-design

shader-slang/slang Nightly Slang Test serialization failures since 2026-12-09 are a slang-test subtest-ordering RACE, tracked by issue #14951 — do not re-file. Cause: PR #14913 ("Order slang-test tests by id=, then device key, and add id=/wait= options", c9362623, merged 12-08) now runs every subtest on any thread; two two-stage docs/generated serialization fixtures whose stage-2 `slangc -dump-module <file>.slang-module` reads a module file written by stage-1 (`module-roundtrip-rebuilds-nested-children.slang.1`, `no-embed-downstream-ir-absent.slang.1`) fail with E00001 "cannot open file" when the read wins the race. The PR body documents the risk verbatim ("a test can read a module before an earlier test writes it. id= names the test that writes. wait= makes the reading test start after it"). **Racy by nature: a passing night is NOT a fix, and the same signature may surface on other unannotated write→read subtest pairs** — classify any stage-2 E00001/cannot-open-module reds as the #14951 class. Fixes in play: id=/wait= annotations, or harness-level preservation of file-local subtest ordering by default. Also closed this week: #14854 (class-heap GLSL/SPIR-V aborts) was closed BY-DESIGN 12-07 — csyonghe: class was never supported in shader kernels; the friendlier-diagnostic PRs (#14906/#14831/#14907) replaced the aborts with wording that staled one fixture (class-type-in-constant-buffer-rejected.slang), which folds into the next #14442/#14338 fixture refresh.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796803761589-slang-nightly-serialization-stage-2-failures-14951.md`_
