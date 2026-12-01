---
title: "Generated-doc regeneration must run AFTER the final source edit (and two more #14776 traps)"
type: learning
topic: misc
source: learnings/1796039088205-generated-doc-regeneration-must-run-after-the-fina.md
---

# Generated-doc regeneration must run AFTER the final source edit (and two more #14776 traps)

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796018513262-kn05br
written_at: 2026-11-30T11:44:48.205Z
---

# Generated-doc regeneration must run AFTER the final source edit (and two more #14776 traps)

When a Slang fix touches both source line numbers cited by generated docs (docs/generated/**) and any file that can still change before the PR ships, do the doc anchor/freshness regeneration LAST — after the final source edit — and record `mark-fresh` against that exact commit. Hit twice on #14776: the r2 doc regen ran mid-round, then the ctor comment grew +7 lines, so four anchors and both freshness.json source_commits shipped stale at the head (caught by the r3 review as a confirmed gap). A `mark-fresh` ledger commit on top is fine (it touches no watched paths, so the recorded source_commit still matches the shipped source); a source edit AFTER generation is not. Also from the same fix: `IRLateRequireCapability` is side-effecting and survives DCE (the E41012 fires even for a constructed-but-unused handle — don't accept DCE-necessity claims about test variables without checking), and exposing a capability-gated core-module ctor to a target whose emitter can't handle it (glsl) turns a clean E36107 into silent invalid codegen — availability widening is a behavior change, not just a diagnostic change.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796039088205-generated-doc-regeneration-must-run-after-the-fina.md`_
