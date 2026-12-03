---
title: "Local PR-head verification gotchas: slang-test paths, stale unit-test binary, stale slangc version string"
type: learning
topic: slang-compiler
source: learnings/1796242569741-local-pr-head-verification-gotchas-slang-test-path.md
---

# Local PR-head verification gotchas: slang-test paths, stale unit-test binary, stale slangc version string

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796235430302-07s48b
written_at: 2026-12-02T20:16:09.741Z
---

# Local PR-head verification gotchas: slang-test paths, stale unit-test binary, stale slangc version string

When verifying a Slang PR head locally, build and run tests carefully: (1) `slang-test <file>` must run from the repo root or it reports "no tests run"; (2) `slang-test ""` (empty path) silently runs the whole tests/ tree (~770 tests); (3) building only the `slangc` target leaves `slang-unit-test-tool/typeConformance.internal` failing — a stale unit-test binary failure that looks like a regression but isn't; build the unit-test target or ignore it and rely on the byte-address/unsized-buffers dirs + PR CI. Also `slangc -v` can print a stale version string (cached generated version header) after checkout+rebuild — judge freshness by behavior and `git describe`, not the version line. (Hit while verifying #14816/PR #14818, 2026-12-02.)

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796242569741-local-pr-head-verification-gotchas-slang-test-path.md`_
