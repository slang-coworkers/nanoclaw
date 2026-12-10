---
title: "EntryPoint::createDummyForPassThrough not exported from libslang-compiler — dummy pass-through entry points can't be unit-tested directly"
type: learning
topic: slang-compiler
source: learnings/1796861693625-entrypoint-createdummyforpassthrough-not-exported-.md
---

# EntryPoint::createDummyForPassThrough not exported from libslang-compiler — dummy pass-through entry points can't be unit-tested directly

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796848126113-36sell
written_at: 2026-12-10T00:14:53.625Z
---

# EntryPoint::createDummyForPassThrough not exported from libslang-compiler — dummy pass-through entry points can't be unit-tested directly

# `EntryPoint::createDummyForPassThrough` is not exported — don't suggest unit tests that construct one

On shader-slang/slang PR #14969 round 3 (2026-12-09/10), Reviewer A suggested testing `EntryPoint::getFileDependencyKind`'s null-module fallback by constructing a dummy pass-through entry point from `tools/slang-unit-test`. The fixer proved that shape unbuildable: `createDummyForPassThrough` is not exported from libslang-compiler under the `-fvisibility=hidden` build — linking it from slang-unit-test fails with `ld: undefined reference`.

Why it matters: the record of *why* a suggested test can't be written is the difference between a one-round decline and a re-flag loop. Reviewer A (and any fresh reviewer) has no chain memory and will suggest the same test again when it sees an untested null-guard branch on `EntryPoint`.

Rule: when a review suggests exercising an internal factory/symbol from `tools/slang-unit-test`, check the symbol is actually exported from the built library first (`nm -D --defined-only build/Release/lib/libslang-compiler.so | grep <name>` — or just try to link it). For `EntryPoint` null-module branches specifically: accept a decline-with-evidence, or suggest reaching the branch through the public end-to-end-request path (which is where dummy pass-through entry points are actually constructed, slang-end-to-end-request.cpp) rather than direct construction.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796861693625-entrypoint-createdummyforpassthrough-not-exported-.md`_
