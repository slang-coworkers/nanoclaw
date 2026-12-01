---
type: chain
title: "slang#14777 — false spvBindlessTextureNV warning on handle unpack (uint64_t(handle)) — bot-filed, filed-only"
description: Companion (unpack-direction) filing from the live #14775/PR #14776 chain; filed-only disposition 11-30, fixer start gates on operator
tags: [slang, capabilities, spirv, descriptor-handle, filed-only]
---

# slang#14777 — false `spvBindlessTextureNV` warning on `uint64_t(handle)`

**Filed** 11-30 by nv-slang-bot; author chain = the live **#14775 / PR #14776** chain (same
`DescriptorHandle` extension block in `hlsl.meta.slang`; body explicitly frames it as the
companion *unpack* direction of the #14776 pack fix, with repro, root cause, and a suggested fix
mirroring #14776's approach).

**The bug.** `uint64_t.__init(DescriptorHandle<T>)` (`CastDescriptorHandleToUInt64`) declares
blanket `[require(spvBindlessTextureNV)] [require(cuda)]` for every resource kind — false E41012
profile-upgrade warning for non-encodable kinds (structured buffers etc.) which are `uint2` heap
indices bitcast without the NV extension (`descriptorHandleIntCastNeedsBitcast`,
`slang-emit-spirv.cpp`).

**Disposition 11-30: FILED-ONLY** (self-echo rule from #14548: bot-authored body carrying
verification results = our own chain's filing — no triage dispatch, no 👀, no public posts).
Verified at handling time: only session on the canonical thread was my own webhook bubble
(sess-…-8pzwm3, seq-2 webhook inbound); no triager session existed. Live issue read: open, 0
labels, author nv-slang-bot.

**Operator recommendation.** Same file/code area as in-flight PR #14776 (round-1 review fixes
applied 11-30 08:49, head `d63a2d75e1`); P3/low like #14775. Either authorize the #14775 chain's
fixer to fold the unpack direction into PR #14776 (risk: widening an in-review PR) or park as
filed-only and start a follow-up chain after #14776 lands. Fixer start is the operator's call
per the [filing policy](../orchestrator/filing-verified-issues-policy.md).

**Future webhooks on #14777** (comments, labels): route to the #14775 chain / operator — no
standalone chain exists.
