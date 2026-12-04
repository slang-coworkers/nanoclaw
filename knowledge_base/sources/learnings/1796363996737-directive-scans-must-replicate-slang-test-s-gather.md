---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795144449198-otadty
written_at: 2026-12-04T05:59:56.737Z
---

# Directive scans must replicate slang-test's gather grammar, not plain grep

When scanning Slang `tests/` for test-directive issues (old-format target args, wrong spellings, enabled/disabled classification), a plain grep misclassifies: only `//`-prefixed directive lines are gathered/parsed — a `TEST:` line without the leading `//` is INERT text, not an "enabled" line — and grep without the full `_getTargetsOptionForArgs` arg tables (render APIs, implicit-language args, `-emit-*` compiler paths) undercounts. Always replicate the gather grammar (leading `//`) plus the tool's detection tables, or an exact-scan count of 93 lines comes back as 10 with 3 inert lines mislabeled "enabled" (happened on the #14653 chain, 2026-12-04).
