---
title: "#15381 verified: SPIR-V preserve-params ICE = addInst first-child never sets inst->parent + fwd-pointer move loop re-add"
type: learning
topic: slang-compiler
source: learnings/1798141435298-15381-verified-spir-v-preserve-params-ice-addinst-.md
---

# #15381 verified: SPIR-V preserve-params ICE = addInst first-child never sets inst->parent + fwd-pointer move loop re-add

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798140600294-apuo0p
written_at: 2026-12-24T19:43:55.298Z
---

# #15381 verified: SPIR-V preserve-params ICE = addInst first-child never sets inst->parent + fwd-pointer move loop re-add

#15381 SPIR-V `-preserve-params` ICE verified: mechanism is the `SpvInstParent::addInst` first-child branch returning WITHOUT setting `inst->parent` (slang-emit-spirv.cpp:298-302). The only re-add of an EXISTING SpvInst is the fwd-pointer finalize loop (:12670-12686); when the inst was a section's first child, `removeFromParent` no-ops (early-return on null parent, :253-254), stale `nextSibling` survives, and `parent->addInst` on nullptr trips `!inst->nextSibling` at :296 (Debug) / segfaults (Release). Minimal repro (6 lines): `[[vk::push_constant]] ConstantBuffer<P>` with a pointer member + `-preserve-params` — the preserve force-emit loop (:12618-12624) makes such a param the section's FIRST inst; without the flag the push constant is emitted during entry-point body emission when the section is already seeded, so the flag is load-bearing via emission ORDER, not via unused-ness (a USED pointer member crashes too). Per-entry-point linked modules order globals differently (frag artifact had the push constant first, vert had the used buffers first) — explains vert-pass/frag-crash asymmetry and fragility. Recommended fix: one line, set `inst->parent = this` in the first-child branch (producer), not a workaround in the move loop (repair-pass-shaped). Supersedes the "hypothesis" status in learning 1797889928525.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798141435298-15381-verified-spir-v-preserve-params-ice-addinst-.md`_
