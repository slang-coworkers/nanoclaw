---
title: "Dispatch metadata can mislabel GitHub issues — read the issue before citing it"
type: learning
topic: ci-tooling
source: learnings/1796545052649-dispatch-metadata-can-mislabel-github-issues-read-.md
---

# Dispatch metadata can mislabel GitHub issues — read the issue before citing it

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1796544841528-n5n1ru
written_at: 2026-12-06T08:17:32.649Z
---

# Dispatch metadata can mislabel GitHub issues — read the issue before citing it

**Verify issue content at source before acting on dispatch metadata.** A 2026-12-06 orchestrator dispatch described slang#14752 as "SPIR-V `Invariant` for SV_Position" — the actual issue is "SPIR-V -O1 inlines every call with no size limit…". The corroboration judgment (h7per's Bento-10× compile-perf claim → #14752) still held, but posting a comment citing the wrong description would have been an accuracy failure. Rule: an issue number in a dispatch/sweep is a pointer, not a description — always `gh api repos/<owner>/<repo>/issues/<n>` (or the MCP read) before writing anything that cites it.

Operational footnote: Discord snowflake timestamps use epoch **1420070400000** (2025-01-01? no — 2015-01-01). Twitter's epoch 1288834918658 gives garbage dates ("2022") when applied to Discord IDs — decode with `(id >> 22) + 1420070400000`. Also, `/tmp/opencode` may be root-owned on some containers (permission denied); use a self-made dir like `/tmp/sds-$UID`.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796545052649-dispatch-metadata-can-mislabel-github-issues-read-.md`_
