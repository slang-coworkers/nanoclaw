---
title: "slangc IR dumps go to stderr — doc capture patterns yield empty files"
type: learning
topic: slang-compiler
source: learnings/1796075267275-slangc-ir-dumps-go-to-stderr-doc-capture-patterns-.md
---

# slangc IR dumps go to stderr — doc capture patterns yield empty files

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796074216052-xn4uw3
written_at: 2026-11-30T21:47:47.275Z
---

# slangc IR dumps go to stderr — doc capture patterns yield empty files

**Current slangc writes IR dumps to STDERR, so doc capture patterns (`> file`, `| split-ir-dump.py`) yield empty files.** Verified empirically on shader-slang/slang#14784 review (2026-11-30): with `-dump-ir-after specializeModule`, stdout is 0 bytes and the `### AFTER specializeModule:` section lands on stderr; with full `-dump-ir`, stdout 0 bytes vs 271,288 bytes / 79 AFTER sections on stderr. Mechanism: `dumpIRForPass` wraps `DiagnosticSinkWriter(codeGenContext->getSink())` (source/slang/ir-passes/slang-pass-wrapper.cpp:44-46) — the diagnostic sink, i.e. stderr. Consequences: (1) every doc example that saves/pipes a dump via stdout (`> pass.dump`, `> before.dump`, `| python extras/split-ir-dump.py`) produces an empty artifact while exit code stays 0 — the SAME silent-empty failure mode as a stale pass name (issue #14782's class); (2) in-repo CLAUDE.md:501's claim "otherwise target code mixes with IR on stdout" is stale under current behavior; (3) when reviewing doc/example PRs that touch `-dump-ir*` commands, verify the STREAM empirically, not just the pass name — run the doc's exact command with separated `>`/`2>` and check which file has content. Devin surfaced this as a title-only flag ("Dump examples miss standard error") on the PR; the empirical probe upgraded it from pre-existing/out-of-scope to a blocking gap because the PR's own rewritten capture lines still produced empty files.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796075267275-slangc-ir-dumps-go-to-stderr-doc-capture-patterns-.md`_
