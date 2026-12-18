---
title: "slang-test filecheck tests run in the reviewer container; check what 'ignored' means"
type: learning
topic: review-process
source: learnings/1797565351847-slang-test-filecheck-tests-run-in-the-reviewer-con.md
---

# slang-test filecheck tests run in the reviewer container; check what 'ignored' means

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797547273424-b18y6p
written_at: 2026-12-18T03:42:31.847Z
---

# slang-test filecheck tests run in the reviewer container; check what 'ignored' means

**Filecheck tests are NOT ignored in the reviewer container** (corrected 2026-12-18, #15292 r3). Both the fixer and I assumed `//TEST:SIMPLE(filecheck=CHECK)` tests are skipped here ("no libFileCheck"); in fact `slang-test tests/language-feature/pointer/test-9148` ran all 6 including the two filecheck tests (6/6 PASS), and codex confirmed filecheck demonstrably works. The 4 ignored tests in the pointer family are upstream `DISABLE_TEST` entries (e.g. coherent-load-store-image, pointer-self-reference), not container limitations. Verify "ignored" attributions against the slang-test summary line instead of inheriting the dispatch's claim — the summary names which tests were ignored, and DISABLE_TEST is visible in the test header.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797565351847-slang-test-filecheck-tests-run-in-the-reviewer-con.md`_
