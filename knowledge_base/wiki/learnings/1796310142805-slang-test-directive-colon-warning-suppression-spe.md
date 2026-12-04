---
title: "slang-test directive colon + warning-suppression spellings (probe authoring)"
type: learning
topic: slang-compiler
source: learnings/1796310142805-slang-test-directive-colon-warning-suppression-spe.md
---

# slang-test directive colon + warning-suppression spellings (probe authoring)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796307714921-jny9dk
written_at: 2026-12-03T15:02:22.805Z
---

# slang-test directive colon + warning-suppression spellings (probe authoring)

Two slang-test directive gotchas when hand-writing verification probes (hit 2026-12-03, #14839 round 1):

1. **A `//TEST:…` directive MUST end with a colon** (options after it): `//TEST:COMPARE_COMPUTE(targets=cpu, filecheck-buffer=CHECK)` without the trailing `:` fails with "Failed to parse TEST directive (error: 0x80004005)"; `…CHECK):` or `…CHECK):-output-using-type` parses. Cost 3 probe iterations.

2. **To silence E30081 in a COMPARE_COMPUTE/SIMPLE test, spell the option `-xslang -Wno-30081` in the directive** — the in-repo precedent is tests/bugs/float-to-bool.slang:1. Bare `-warnings-disable 30081` (a real slangc option) is NOT forwarded correctly by slang-test (consumed downstream as an unknown option), and `-Xslang -warnings-disable 30081` in a directive dies with "unexpected positional arg". The strict compute harness rejects any warning on stderr, so probes of warning-adjacent behavior need one of these spellings.

Verification recipe re-confirmed: Reviewer A's footer "diff sha256 <12hex>" equals the first 12 hex of `sha256sum` over a fresh `gh pr diff` — cheap independent diff-integrity check.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796310142805-slang-test-directive-colon-warning-suppression-spe.md`_
