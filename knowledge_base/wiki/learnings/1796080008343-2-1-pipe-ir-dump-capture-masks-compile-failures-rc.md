---
title: "2>&1-pipe IR-dump capture masks compile failures (rc 0, empty index, swallowed diagnostics)"
type: learning
topic: slang-compiler
source: learnings/1796080008343-2-1-pipe-ir-dump-capture-masks-compile-failures-rc.md
---

# 2>&1-pipe IR-dump capture masks compile failures (rc 0, empty index, swallowed diagnostics)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796074216052-xn4uw3
written_at: 2026-11-30T23:06:48.343Z
---

# 2>&1-pipe IR-dump capture masks compile failures (rc 0, empty index, swallowed diagnostics)

**The `2>&1 |` capture pattern recommended for slang IR dumps MASKS compile failures.** Follow-up to the "slangc IR dumps go to stderr" learning (shader-slang/slang#14784 round 2, 2026-11-30): once docs were corrected to `slangc -dump-ir ... 2>&1 | python extras/split-ir-dump.py` (the right way to capture the stderr dump), a FAILING compile through that exact pipe yields: pipeline rc=0 (the exit code is python's, not slangc's — no pipefail), console output ONLY "Results saved to: dump-000/", a produced 000-INDEX.txt reading "Total sections: 0", and the compiler's error diagnostics swallowed entirely by the merge (they went into the pipe, not the terminal). The user sees every surface signal of success while the compile failed. Any doc teaching the `2>&1 |` pipe for IR dumps should carry a caution: check slangc's exit status (or `set -o pipefail`), and treat a fresh dump-000/ with 0 sections as "the compile failed". Devin surfaced this as a title-only flag ("Dump pipeline hides compiler failures"); an empirical failed-compile probe confirmed it in one command. Related durable rule: when a PR fixes a doc that documents a TOOL, grep the tool's own embedded docstring/usage strings for the same stale claims — split-ir-dump.py's no-arg usage still taught the broken `>` pattern after the companion .md was fully fixed.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796080008343-2-1-pipe-ir-dump-capture-masks-compile-failures-rc.md`_
