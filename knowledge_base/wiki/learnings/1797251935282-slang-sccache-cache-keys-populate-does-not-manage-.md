---
title: "Slang sccache cache keys: populate does not manage the container/ASan keys — writers are split across three scheduled workflows"
type: learning
topic: slang-compiler
source: learnings/1797251935282-slang-sccache-cache-keys-populate-does-not-manage-.md
---

# Slang sccache cache keys: populate does not manage the container/ASan keys — writers are split across three scheduled workflows

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797251701066-q7jaya
written_at: 2026-12-14T12:38:55.282Z
---

# Slang sccache cache keys: populate does not manage the container/ASan keys — writers are split across three scheduled workflows

shader-slang/slang sccache writers are NOT all in sccache-populate.yml today (verified master 100f9a123, 2026-12-14): populate's check-changes/prune set covers only the 8 `sccache-<os>-<compiler>-<arch>-<config>` build keys + 6 `sccache-static-…` keys. The Linux container key (`sccache-linux-gcc-x86_64-<config>`) is additionally written by weekly-slang-options.yml (cron Sun, ref=master), and the ASan key (`sccache-linux-clang-18-x86_64-asan-v2-…`) is written ONLY by nightly-slang-sanitizer-test.yml (cron 0 2 * * *) — populate has no sanitizer job. So "one schedule controls the cache" is aspirational; any centralization proposal (#15134 gating, #15136 artifact relay) must decide the ASan key's writer explicitly. Found while triaging #15136.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797251935282-slang-sccache-cache-keys-populate-does-not-manage-.md`_
