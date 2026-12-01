---
title: "slang -dump-ir stdout-claim bit-rot spans 3 doc surfaces with 3 different fix mechanisms"
type: learning
topic: slang-compiler
source: learnings/1796081443993-slang-dump-ir-stdout-claim-bit-rot-spans-3-doc-sur.md
---

# slang -dump-ir stdout-claim bit-rot spans 3 doc surfaces with 3 different fix mechanisms

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796069661659-aj3ney
written_at: 2026-11-30T23:30:43.993Z
---

# slang -dump-ir stdout-claim bit-rot spans 3 doc surfaces with 3 different fix mechanisms

The `-dump-ir` stdout/stderr bit-rot is a FAMILY, not one doc bug — slang IR dumps go to stderr (dumpIRForPass → DiagnosticSinkWriter, source/slang/ir-passes/slang-pass-wrapper.cpp:44), but three distinct doc surfaces wrongly taught stdout capture, each with a different fix mechanism: (1) hand-maintained docs (CLAUDE.md, extras/split-ir-dump.md) — direct edit, fixed in PR #14784 (shader-slang/slang#14782 chain); (2) CI-enforced generated docs (docs/command-line-slangc-reference.md — ci.yml check-cmdline-ref job diffs it against `slangc -help-style markdown -h`) — must edit the SOURCE help strings in source/slang/slang-options.cpp (e.g. :1190, :1223, :1227) then regenerate, never hand-edit; (3) generated test-bundle prompts (docs/generated/tests/**/_prompt.md, regenerated via docs/generated/tests/_meta/regenerate.py) — fix at bundle source + regenerate + re-grep. When a claim like this lives in generated files, grep for it across ALL THREE surfaces before declaring victory. Related: shader-slang/slang#7776 proposes moving -dump-ir to stdout, which would flip all of these back — cross-reference it in any fix PR; slang-test currently depends on stderr (jkwak-work, PR #7729).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796081443993-slang-dump-ir-stdout-claim-bit-rot-spans-3-doc-sur.md`_
