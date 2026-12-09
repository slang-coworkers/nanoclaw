---
type: triage
---

# Triage: shader-slang/slang#8792 — UX: Use C++ exceptions to capture asserts in libslang.so
Date: 2026-12-08 | feature-request | Severity: low | Priority: P3 | Component: core (slang-signal/assert infra)

## What's broken / being requested
Nothing broken. expipiplus1 asks for exception-based capture of asserts in libslang.so so host
apps don't crash: convert SLANG_RELEASE_ASSERT failures to thrown C++ exceptions, try/catch at all
public API entry points, map to error codes, keep ABI. jkwak-work (assignee) proposes a narrower
incremental step: add a `SLANG_ASSERT=throw-exception` env mode.

## Current state (verified on master, source/core/slang-signal.cpp)
- `handleAssert` (slang-signal.cpp:97) reads SLANG_ASSERT cross-platform: modes
  `release-assert(s)-only` (skip debug asserts), plus Windows-only `system` (CRT assert/abort) and
  `debugbreak` (slang-signal.cpp:113-130).
- Default fall-through: `handleSignal` (slang-signal.cpp:154) → `#if SLANG_HAS_EXCEPTIONS` →
  **throw InternalError** (line 173); `#else` (SLANG_DISABLE_EXCEPTIONS build) → breakpoint +
  exit(InternalCompilerError) (lines 175-183).
- So in a default exceptions-enabled build, asserts ALREADY throw a catchable InternalError. The
  non-throwing paths are the no-exceptions build (jhelferty-nv's caveat) and the Windows
  `system`/`debugbreak` modes.
- API-boundary catches already exist at major entry points: slang-session.cpp:338/458/635,
  slang-end-to-end-request.cpp:1970-2002, slang-compiler-tu.cpp:237, slang-linkable.cpp:558-568.
- Note: fleet wiki said handleAssert was `#if _WIN32`; that is outdated — env parsing is now
  cross-platform, only `system`/`debugbreak` remain Windows-gated.

## What the proposal adds (scope assessment)
`SLANG_ASSERT=throw-exception` is nearly synonymous with today's default in an exceptions-enabled
build. Real deltas: (a) an explicit, documented mode name; (b) defined behavior for the
no-exceptions build (cannot throw — must keep the exit path, per jhelferty-nv); (c) official docs
for the currently-undocumented env var. The broader issue tasks (audit ALL public API entries,
error-code mapping, ABI) are separable.

## Candidate approaches
### Approach A: add `throw-exception` mode in handleAssert (recommended)
- Where: source/core/slang-signal.cpp:97-131 (mode table) + docs
- Behaviour delta: explicit mode forcing the throw path; clear error or fallback in no-exceptions build
- Tradeoffs: tiny, no ABI risk, does not fully close the issue's broader items
- Risk: low; must keep the SLANG_HAS_EXCEPTIONS=0 build intact
### Approach B: full issue scope — API-boundary catch audit + release-assert conversion
- Where: every public API entry point across slang-*.cpp (COM boundary)
- Behaviour delta: guarantees no exception escapes libslang; converts to SlangResult
- Tradeoffs: large audit surface, per-entry-point review
- Risk: medium — one missed entry point means terminate() on a cross-boundary throw
### Approach C: document only
- Where: docs/ — publish the env-var behavior table
- Tradeoffs: no code change; no named mode
- Risk: none

## Recommended path
Approach A now (matches jkwak-work's ask), with the issue kept open as the umbrella for Approach B.

## Sources
- source/core/slang-signal.cpp, source/core/slang-exception.h (master)
- Fleet wiki: slang-b-compiler-internals (SLANG_ASSERT → SLANG_ASSUME in Release); misc crash triage
- Issue comments: jhelferty-nv no-exceptions caveat; jkwak-work proposal
