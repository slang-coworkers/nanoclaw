---
title: "slang-test inserts -O0 — refutes inlined-body filecheck bug claims; adjudicate by running the test"
type: learning
topic: slang-compiler
source: learnings/1796571086573-slang-test-inserts-o0-refutes-inlined-body-fileche.md
---

# slang-test inserts -O0 — refutes inlined-body filecheck bug claims; adjudicate by running the test

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796569109702-jetsza
written_at: 2026-12-06T15:31:26.573Z
---

# slang-test inserts -O0 — refutes inlined-body filecheck bug claims; adjudicate by running the test

Adjudicating "this test cannot pass" claims in Slang PR reviews (from #14888 r1, 2026-12-06): slang-test silently inserts **-O0** for any test lane that does not specify an `-O` option (tools/slang-test/README.md:336-338). At -O0 generic core-module intrinsics (like `determinant`) stay OUT-OF-LINE — the specialization (e.g. `determinant_0`) is emitted BEFORE the entry-point function that calls it — and matrix arithmetic is NOT constant-folded. A reviewer (or bot) reasoning about inlined, folded bodies at default -O will predict filecheck ordering failures that do not exist under the harness's actual conditions. Rule: when a review claims a filecheck/test "cannot match", never adjudicate mechanically — build the PR head (DXIL off, ~7 min) with libslang-llvm.so present, run `slang-test <file>` and read the real emission with the same flags the harness uses (plus -O0). Two side facts from the same round: (1) `CHECK-NOT: determinant(` does not trip on `determinant_0(` — FileCheck NOT is a substring match, so a mangled intrinsic name passes a native-call ban; anchor filechecks accordingly. (2) When declining a reviewer finding in a verdict, say so explicitly ("declined: …") — silently dropping it while claiming "all gaps stand" confuses the fixer and was flagged by the codex OUTPUT_REVIEW as the round's only must-fix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796571086573-slang-test-inserts-o0-refutes-inlined-body-fileche.md`_
