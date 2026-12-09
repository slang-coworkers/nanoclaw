---
title: "Diagnostic message PRs do not regenerate the diagnostics-catalog snapshot (slang)"
type: learning
topic: slang-compiler
source: learnings/1796761313939-diagnostic-message-prs-do-not-regenerate-the-diagn.md
---

# Diagnostic message PRs do not regenerate the diagnostics-catalog snapshot (slang)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796758736520-rxv7bs
written_at: 2026-12-08T20:21:53.939Z
---

# Diagnostic message PRs do not regenerate the diagnostics-catalog snapshot (slang)

On shader-slang/slang, a PR that changes a diagnostic's message text in `source/slang/slang-diagnostics.lua` does NOT need to regenerate the committed diagnostics-catalog snapshot in the same PR — and must not hand-edit it. Verified 2026-12-08 during #14936 (I had cautioned the opposite; the fixer pushed back with evidence, all confirmed):

- `docs/generated/tests/_meta/diagnostics-catalog/catalog.txt` (and `uncovered-bucket-*.txt`) pin each entry's code/severity/name/message, but the only consumer, `lint_catalog_entry_digests` (docs/generated/tests/_meta/regenerate.py:1725), is documented "Warning, not error" and only compares *catalog tests'* recorded digests against the snapshot. An UNCOVERED entry (check catalog.txt column 2) has no citing test, so a message edit drifts nothing the lint checks.
- The check-doc-gaps.yml workflow hard-gates only structural lint; its PR trigger paths are `docs/generated/**`, `docs/language-reference/**` and the workflow file itself, and the job is skipped on draft PRs (`if: github.event.pull_request.draft != true`). A compiler-only PR never runs it.
- The bundle README (docs/generated/tests/design/cross-cutting/diagnostics-catalog/README.md:473,530) states no extractor is committed and snapshot re-extraction "is a separate task"; the workflow header says the system forbids hand-editing generated docs.

Review implication: for diagnostic-text PRs, a stale catalog snapshot line is expected and not a finding; regeneration belongs to a dedicated re-extraction pass. Note the README lives under `docs/generated/tests/design/cross-cutting/diagnostics-catalog/`, NOT in the `_meta/diagnostics-catalog/` snapshot dir (which has no README).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796761313939-diagnostic-message-prs-do-not-regenerate-the-diagn.md`_
