---
type: triage
---
# Triage: shader-slang/slang#15146 — Print a `W` prefix for warning codes instead of `E`
Date: 2026-12-14 | feature-request | severity: medium | priority: P3 | component: frontend (diagnostics rendering) | Duplicate: no

## What's being requested
Warnings currently print as `warning[E41000]` — the shared `E` prefix makes a warning code look like
an error code when the code travels without the severity word (logs, search, chat). Proposal: print
`warning[W41000]`, keep `E` for errors, numbers unchanged. Well-researched request; author lists 5
open design decisions and the mainstream-compiler alternative (single prefix, like MSVC/Roslyn/FXC).

## Repro
Not a bug — current behavior confirmed by code reading. `slangc -target spirv-asm <file with a warning>`
prints `warning[E41000]: ...` today.

## Codebase digest (facts, file:line)
- Three producer sites of the `E` prefix (the issue says two — it misses the VS format):
  `source/compiler-core/slang-rich-diagnostics-render.cpp:891` (rich text `[Exxxxx]`),
  `:823` (Visual Studio `severity Exxxxx:`), `:1039` (machine-readable TSV first field `E<code>\t`).
  The legacy plain path prints NO prefix (`slang-diagnostic-sink.cpp:155-184`).
- Codes are NOT severity-partitioned: errors and warnings both span 3xxxx and 4xxxx (measured;
  e.g. warning 40021 at `source/slang/slang-diagnostics.lua:4541`). Prefix can only derive from
  severity, never the number.
- Renderer sees only the EFFECTIVE severity (`getEffectiveMessageSeverity`, sink.cpp:762-793 applies
  warning-level, overrides, TreatWarningsAsErrors). The DECLARED severity lives in
  `DiagnosticInfo::severity` (sink.h:83-97) and is available in `diagnoseRichImpl` (sink.cpp:672-684)
  but NOT forwarded to the render entry points — printing a stable `W` for promoted warnings needs
  that small plumbing change (hypothesis, high confidence).
- `-warnings-as-errors` operand matching (`overrideDiagnostic`, `source/slang/slang-diagnostics.cpp:71-97`):
  leading digit → bare number (must stay valid); anything else → kebab-case name lookup, so `E40021`
  ALREADY fails today. A `W`/`E` prefixed spelling would need explicit acceptance there.
- Hard internal consumers that require the literal `E`:
  `tools/slang-test/diagnostic-annotation-util.cpp:305` (`startsWith("E")` — drops W lines: every
  diag test with a warning would fail exhaustive annotation checks), and
  `source/slang/language-server/slang-workspace-version.cpp:304` (`startsWith("E")` — warnings would
  silently vanish from the language server). Both must change in lockstep with the renderer.
- TSV format is documented externally: `docs/generated/design/cross-cutting/diagnostics.md:430-456`,
  `docs/command-line-slangc-reference.md:1054`. External TSV parsers break on a `W` first field.
- Format-pinning unit tests: `tools/slang-unit-test/unit-test-diagnostic-format.cpp:104,132,141` and
  ~15 more assertions across `tools/slang-unit-test/`.
- Test corpus scale: 79 files match `warning[E`, 226 `error[E`, 13 use `^^^ warning E` caret
  annotations; ~812 diag test files contain codes at all.
- `docs/diagnostic-guidelines.md:176` ALREADY sanctions the letter convention: "Use a letter prefix
  followed by 5 digits: `E00001`, `W00001`" — the `W` spelling is pre-approved by our own guidelines.
  `docs/diagnostics.md:151-163` documents `E20101` matching; `error[E...]` examples pervade the docs.

## Candidate approaches
### Approach A: Full W/E split by DECLARED severity (author's proposal, completed)
- Where: render.cpp:823/891/1039 + declared-severity plumbing (sink.cpp:672-707) +
  diagnostic-annotation-util.cpp:305 + slang-workspace-version.cpp:304 + ~79 test files + docs.
- Behaviour delta: `warning[W41000]` everywhere incl. TSV; promoted warning prints `error[W41000]`
  (code stable per diagnostic, per the author's own proposal).
- Tradeoffs: severity visible in the code itself; pre-sanctioned by diagnostic-guidelines.md:176;
  BUT breaks the documented TSV contract for external tools, ~100-file mechanical churn, and departs
  from the mainstream compiler convention (MSVC `C`, Roslyn `CS`, FXC `X` — one prefix, the word
  carries severity; the W/E split is linter convention: pylint/ruff).
- Risk: silent drops for external TSV consumers; large but mechanical review; user-visible output
  change needs a release note.
### Approach B: Keep the single `E` prefix (decline / wontfix)
- Where: none.
- Behaviour delta: none; confusion stays.
- Tradeoffs: zero breakage; matches compiler convention; codes aren't severity-partitioned so the
  prefix names nothing anyway.
- Risk: the papercut stays open; author's research suggests real user confusion.
### Approach C: Hybrid — W in human formats only, E stays in machine-readable TSV
- Where: render.cpp:823/891 only.
- Behaviour delta: humans see `warning[W41000]`; tools keep the stable `E41000` TSV contract.
- Tradeoffs: internal consumers stay intact (annotation util + LS parse TSV); smaller test churn;
  BUT one code gets two spellings (W in text, E in TSV) — "search the code" becomes
  format-dependent, which arguably worsens the very problem the issue reports.

## Recommended path
Park for maintainer direction — this is a design decision, not a bug: A vs B is a convention call
(A departs from compiler convention but matches our own guidelines' E/W vocabulary and linter
precedent; B is what MSVC/Roslyn/FXC do). If direction lands on A: prefix by DECLARED severity
(plumb declared severity into render entry points so `-warnings-as-errors` yields `error[W41000]`),
update both internal E-consumers in the same commit, mechanical test sweep, release note for the TSV
first-field change. Estimated size: ~40 code lines + ~15 unit-test lines + mechanical sweep over
~79 test files (test lines don't count toward the PR bound; if the sweep pushes review load, split
as PR1 code+consumers+core tests / PR2 mechanical test sweep / PR3 docs). Acceptance: all diag tests
pass with exhaustive annotation checking; LS still surfaces warnings; `error[W...]` prints for
`-warnings-as-errors`; bare numbers still accepted by `-warnings-as-errors`.

## Sources
- Local code reading (3 subagents, 2026-12-14): renderer, sink plumbing, consumers, test corpus.
- DeepWiki: shared-namespace invariant `E<code>` across rich/VS/TSV; no documented rationale for E.
- Shared learnings: wiki/concepts/slang-misc-diagnostics-catalog-and-system.md (rendering since
  #10125); learnings/1780600389554 (warnings render as `warning[ECODE]`; FileCheck implications).
