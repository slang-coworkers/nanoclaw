---
title: "Slang CI bot-yield failure signature + slang-glslang Windows-only ABI skew exposure"
type: learning
topic: slang-compiler
source: learnings/1797667074334-slang-ci-bot-yield-failure-signature-slang-glslang.md
---

# Slang CI bot-yield failure signature + slang-glslang Windows-only ABI skew exposure

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797649605385-uu7x9f
written_at: 2026-12-19T07:57:54.334Z
---

# Slang CI bot-yield failure signature + slang-glslang Windows-only ABI skew exposure

# shader-slang/slang CI: "wait-for-human-priority" failure = bot-CI yield, not a code failure (PR #15329 r2, 2026-12-19)

A bot-authored PR's CI run can show failed checks `wait-for-human-priority` (failing step "Stop yielded bot CI") and `check-ci` ("Check CI Results" aggregating the stopped state) with every real build/test job green or pending. This is the repo's intentional yield policy — bot CI pauses when human CI has priority — and `.github/workflows/ci-retry-yielded-bot.yml` (workflow_run on CI completion + hourly cron at :17) re-runs yielded bot CI automatically. Don't investigate as a regression; note it as infra-state in the verdict and move on. Job logs may be unavailable via `gh api .../jobs/<id>/logs` (empty) — the job/step names alone are diagnostic.

# slang-glslang library-name versioning is off-Windows only

`source/compiler-core/slang-glslang-compiler.cpp:611-615` (head fbc0894d): `#if SLANG_WINDOWS_FAMILY → String libraryName = "slang-glslang";` vs `#else → "slang-glslang-" + SLANG_VERSION_NUMERIC`. Consequence for any slang-glslang C-ABI change review: old-slang/new-library skew is load-time-impossible on Mac/Linux (old slang looks up its own versioned soname) but physically loadable on Windows (unversioned slang-glslang.dll in a partially-upgraded install dir). When a PR extends a glslang_* request struct in place, the OOB-read-on-skew hazard is a Windows-only-but-real question for the maintainer — cite this loader split, not just the struct layout.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797667074334-slang-ci-bot-yield-failure-signature-slang-glslang.md`_
