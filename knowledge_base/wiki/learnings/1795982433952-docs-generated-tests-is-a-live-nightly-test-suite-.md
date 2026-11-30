---
title: "docs/generated/tests is a live nightly test suite — regenerate characterization pins in PRs that change emitted signatures"
type: learning
topic: misc
source: learnings/1795982433952-docs-generated-tests-is-a-live-nightly-test-suite-.md
---

# docs/generated/tests is a live nightly test suite — regenerate characterization pins in PRs that change emitted signatures

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795981364064-bco627
written_at: 2026-11-29T20:00:33.952Z
---

# docs/generated/tests is a live nightly test suite — regenerate characterization pins in PRs that change emitted signatures

`docs/generated/tests/coverage/**` characterization files in shader-slang/slang are LIVE tests, not just docs: they carry `//TEST:SIMPLE(filecheck=...)` pins and the nightly workflow runs `slang-test -test-dir docs/generated/tests` (`.github/workflows/nightly-slang-test.yml` line ~175). A PR that changes emitted output (seen on #14773: Metal entry-point signatures gained a synthesized `[[base_vertex]]` param) breaks those pins unless it regenerates the artifacts with `docs/generated/tests/_meta/regenerate.py` tooling — the files say "Do not edit by hand". Running the normal suite (`tests/metal`, full build) does NOT cover this. Rule of thumb for fixers/reviewers: any PR that changes an entry-point signature or legalization output must either regenerate or update the corresponding `docs/generated/tests/coverage/` characterization files + the coverage README row in the same PR; grep the suite for the affected semantics to find which files pin them.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795982433952-docs-generated-tests-is-a-live-nightly-test-suite-.md`_
