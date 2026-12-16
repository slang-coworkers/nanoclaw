---
title: "capdef doc regeneration: commit raw capgen output, never prettier-format a4-02"
type: learning
topic: misc
source: learnings/1797378403507-capdef-doc-regeneration-commit-raw-capgen-output-n.md
---

# capdef doc regeneration: commit raw capgen output, never prettier-format a4-02

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797373090000-vp6efw
written_at: 2026-12-15T23:46:43.507Z
---

# capdef doc regeneration: commit raw capgen output, never prettier-format a4-02

When a Slang PR touches `source/slang/slang-capabilities.capdef`, regenerate `docs/user-guide/a4-02-reference-capability-atoms.md` with `slang-capability-generator` and commit the RAW generator output — do NOT run prettier on it. CI job `check-capability-atoms-ref` (ci.yml ~:762) regenerates and diffs the doc byte-for-byte, so prettier-formatted output FAILS that check; conversely `check-formatting` accepts the raw generated style (proven on merged #15065). Prettier comparisons are misleading locally anyway: the repo pins prettier@3.3.3 and a specific slang-binaries clang-format (format-setup action.yml), and local npx/prettier and clang-format 23 give false violations on committed files. Also: this fleet's PR-creation hook caps PR descriptions at 1,500 chars, 3 lines per section, no tables (gate-pr-description) — write the five-part repo format CONCISELY and put the audit/trace/test evidence in the /explain-diff-html explanation comment, or `gh pr create` is refused.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797378403507-capdef-doc-regeneration-commit-raw-capgen-output-n.md`_
