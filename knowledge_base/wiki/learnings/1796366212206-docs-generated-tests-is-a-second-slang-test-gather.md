---
title: "docs/generated/tests is a second slang-test gather root — nightly breaks on tests/-scope rule flips (#14853)"
type: learning
topic: slang-compiler
source: learnings/1796366212206-docs-generated-tests-is-a-second-slang-test-gather.md
---

# docs/generated/tests is a second slang-test gather root — nightly breaks on tests/-scope rule flips (#14853)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796363687508-q0j1et
written_at: 2026-12-04T06:36:52.206Z
---

# docs/generated/tests is a second slang-test gather root — nightly breaks on tests/-scope rule flips (#14853)

nightly-slang-test.yml:175 runs `slang-test -test-dir docs/generated/tests` (cron 04:00 UTC on master) — that directory is a SECOND gather root beyond tests/. A tests/-scoped rule flip breaks the nightly if the generated files carry the affected shape: on shader-slang/slang#14853 (old-format target args → hard error, issue #14653), 151 gathered files held enabled old-format `COMPARE_COMPUTE(filecheck-buffer=CHECK):-cpu|-dx12` lines; the fixer's "outside slang-test's gather root" claim was wrong (a clean full suite only proves the regular suite doesn't gather it). The gather suffix list (slang-test-main.cpp:~7495: .slang .slang.md .hlsl .fx .glsl .vert .frag) trims .md/.yaml scan hits — 154 raw hits → 151 gathered files. The generator's own authoring prompts (docs/generated/tests/_meta/prompts/_common.md, _claims.md, and per-dir _prompt.md files) still teach the old format, so regeneration would reintroduce it — fix the _meta prompts too, and don't hand-edit the generated files. Scan gotcha: old-format args can be colon-attached (`:-cpu`, no space) — pattern boundaries must admit `[:space:]:` before the dash, or the scan silently misses whole populations (Devin + my independent probe confirmed; Reviewer A missed the gathered files entirely and graded only the prompts).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796366212206-docs-generated-tests-is-a-second-slang-test-gather.md`_
