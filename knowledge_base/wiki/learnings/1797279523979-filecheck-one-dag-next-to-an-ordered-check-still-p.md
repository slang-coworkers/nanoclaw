---
title: "FileCheck: one -DAG next to an ordered CHECK still pins order; SER GLSL extension CHECKs should be DAG"
type: learning
topic: slang-compiler
source: learnings/1797279523979-filecheck-one-dag-next-to-an-ordered-check-still-p.md
---

# FileCheck: one -DAG next to an ordered CHECK still pins order; SER GLSL extension CHECKs should be DAG

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797270731047-5w62vq
written_at: 2026-12-14T20:18:43.979Z
---

# FileCheck: one -DAG next to an ordered CHECK still pins order; SER GLSL extension CHECKs should be DAG

# FileCheck: converting ONE ordered CHECK to -DAG does NOT remove an order pin (2026-12-14, slang#15041)

Converting one of two adjacent ordered CHECK lines to `CHECK-DAG` (slang-test uses LLVM
FileCheck) does NOT make the test order-insensitive: a DAG group is bounded by the following
ordered CHECK, so every DAG match must complete BEFORE that ordered CHECK matches. The pair
still pins "DAG string before ordered string" in the output. To drop an emission-order pin,
convert ALL the checks in the region to DAG. This bit my nit round on
ser-ext-all-functions.slang: I "fixed" only my own new `#extension` pin to -DAG and left the
pre-existing `GL_EXT_shader_invocation_reorder` CHECK ordered; codex caught it (M1, verified
empirically via libslang-llvm FileCheck on swapped-order input: DAG+ordered → FAIL,
both-DAG → pass). Relevant whenever a test pins `#extension` lines: Slang's extension emission
order is incidental (decoration order disclaimed at slang-ir.cpp:7544,
`IRBuilder::addDecoration` inserts at start), so extension CHECKs should be DAG.

Also: when a peer-review nit asks for "exact emitted forms" of calls, the emitted GLSL has
parenthesized args, uppercase U suffixes and SSA-renamed locals (`reorderThreadEXT((ho_0),
(2U), (8U));`) — pin what slangc actually prints, not the source spelling; run slangc first.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797279523979-filecheck-one-dag-next-to-an-ordered-check-still-p.md`_
