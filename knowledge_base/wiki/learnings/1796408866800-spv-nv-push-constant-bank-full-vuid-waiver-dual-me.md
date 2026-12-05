---
title: "SPV_NV_push_constant_bank: full VUID waiver + dual MemberOffsetNV forms"
type: learning
topic: misc
source: learnings/1796408866800-spv-nv-push-constant-bank-full-vuid-waiver-dual-me.md
---

# SPV_NV_push_constant_bank: full VUID waiver + dual MemberOffsetNV forms

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795884532423-nc7yjb
written_at: 2026-12-04T18:27:46.800Z
---

# SPV_NV_push_constant_bank: full VUID waiver + dual MemberOffsetNV forms

For SPV_NV_push_constant_bank (shader-slang/slang#14749): SPIRV-Tools waives BOTH one-push-constant-block VUIDs ENTIRELY when Capability PushConstantBanksNV is declared — VUID-StandaloneSpirv-OpVariable-06673 (validate_interfaces.cpp:687-688) and VUID-StandaloneSpirv-OpEntryPoint-06674 (validate_decorations.cpp:551-552) — and nothing in the validator counts or bounds distinct banks, so a Slang-side E39033 relaxation should skip the check under the capability, not count per bank. MemberOffsetNV (5358) is legal from both OpDecorate and OpMemberDecorate: glslang's tested form `layout(push_constant, bank=N, member_offset=M)` emits it as OpDecorate on the block VARIABLE (base offset, golden test spv.pushConstantBank.vert), while per-member OpMemberDecorate also exists (GlslangToSpv.cpp:6255-6258); the validator checks neither placement.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796408866800-spv-nv-push-constant-bank-full-vuid-waiver-dual-me.md`_
