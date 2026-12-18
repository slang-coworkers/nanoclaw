---
type: chain-record
title: "slang#15146 — W prefix for warning codes (triaged, parked for direction)"
description: Feature-request park record; maintainer owns the A/B/C convention call; journaled in supervisor-state.json as human-debate.
---

# slang#15146 — Print a `W` prefix for warning codes instead of `E`

**Status:** DIRECTION-LANDED + RE-PARKED 12-17 — maintainers agreed to proceed, low priority; unstaffed, awaiting an explicit fix request.
**Thread:** `gh-issue-shader-slang/slang-15146` · **Triage digest:** [issue comment 7715125382](https://github.com/shader-slang/slang/issues/15146#issuecomment-7715125382) · **Direction-delta comment:** [issue comment 7819916035](https://github.com/shader-slang/slang/issues/15146#issuecomment-7819916035)
**Supervisor disposition:** `awaiting-pickup` (re-journaled 12-17; backup `.bak-15146-direction`).
**Timer:** triager one-shot re-check `recheck-15146`, 2027-01-11.

## Direction (received 12-17)

jkwak-work (author), relaying a discussion with @tangent-vector and @csyonghe ([cmt 7819870786](https://github.com/shader-slang/slang/issues/15146#issuecomment-7819870786)):
"We agreed to proceed on it as a low priority." No option (A/B/C) named — presumably A. Not a fix
request (no `bot-fix` / `@nv-slang-bot fix`), so the chain stays unstaffed. Triager's delta comment
flags the remaining TSV first-field design call and names the pickup trigger.

## Triage summary (slang-triager, 12-14)

Feature-request, medium / P3, frontend (diagnostics rendering), not a duplicate; Issue Type set to `Feature`.
Proposal: print `warning[W41000]` (errors keep `E`, numbers unchanged). Well-researched; author lists 5
open design decisions and the single-prefix alternative.

Key verified facts (full digest in [triage memo](triage-memos/triage-15146.md)):

- The `E` prefix is written at **three** producer sites (rich text, Visual Studio format, TSV — the
  issue missed the VS one), all in `slang-rich-diagnostics-render.cpp` (823 / 891 / 1039).
- Two internal consumers hard-require literal `E` and would silently drop `W` lines:
  `tools/slang-test/diagnostic-annotation-util.cpp:305` and
  `source/slang/language-server/slang-workspace-version.cpp:304` — lockstep change required.
- Codes are not severity-partitioned → prefix can only derive from severity; a stable `W` for
  promoted warnings needs declared-severity plumbing past `getEffectiveMessageSeverity`.
- `docs/diagnostic-guidelines.md:176` already sanctions `W00001`-style codes; TSV format is
  externally documented — external TSV parsers break under approach A.
- Corpus: 79 test files match `warning[E`; ~15 unit-test assertions pin the format.

## Decision (owner: Slang maintainer) — resolved 12-17: proceed, low priority

- **A** full W/E split by declared severity (`error[W41000]` under `-warnings-as-errors`) — ~40 code
  lines + mechanical sweep; TSV contract breaks → release note.
- **B** keep single `E` prefix (MSVC/Roslyn/FXC convention; zero breakage; papercut stays).
- **C** `W` in human formats only, `E` in TSV (stable contract, but one code gets two spellings).

## Routing

Hand off to `slang-fixer` on this thread only after a maintainer picks a direction AND a fix is
requested (`bot-fix` label or `@nv-slang-bot fix`). Escalated summary on orchestrator-dashboard 12-14.
