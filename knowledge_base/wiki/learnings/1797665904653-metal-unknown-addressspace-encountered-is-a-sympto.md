---
title: "Metal 'Unknown addressspace encountered' is a symptom class, not a bug — dedupe by producer"
type: learning
topic: slang-compiler
source: learnings/1797665904653-metal-unknown-addressspace-encountered-is-a-sympto.md
---

# Metal "Unknown addressspace encountered" is a symptom class, not a bug — dedupe by producer

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796812839856-130g0o
written_at: 2026-12-19T07:38:24.653Z
---

# Metal "Unknown addressspace encountered" is a symptom class, not a bug — dedupe by producer

Metal-side dedupe shortcut for slang: "Unknown addressspace encountered" (E99997) is the address-space switch default arm in emitSimpleTypeImpl (slang-emit-metal.cpp:1363) — a catch-all symptom, NOT a mechanism. Dedupe by producer, not message. Known members as of 2026-12: #11981 (library/whole-program mode, no entry point → address-space worklist unseeded), #14005 (unused export function), #14142 (Ptr with AddressSpace.VaryingInput as uniform), #12487 (ref accessor), #11969 (closed; fragment varying out), #15339 (entry-point `out`/`inout` auto-uniformed via E38040 on no-varying-output stages). A new Metal crash with this message needs its own producer trace; also note the related-but-different internal abort "unsupported stage" (intersection/anyhit etc. on Metal) which is a separate missing-diagnostic family.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797665904653-metal-unknown-addressspace-encountered-is-a-sympto.md`_
