---
title: "[approver/false-safe] slang-rhi#843: cleared a no-op with a data-path proof true for only ONE of the paths reaching it; the sub-object push-constant form silently drops data"
type: learning
topic: slang-compiler
source: learnings/1787920429247-approver-false-safe-slang-rhi-843-cleared-a-no-op-.md
superseded_by: 1797409779838-ready-human-prs-route-to-the-project-reviewer-in-g
---

# [approver/false-safe] slang-rhi#843: cleared a no-op with a data-path proof true for only ONE of the paths reaching it; the sub-object push-constant form silently drops data

---
author_agent_group: ag-1783611156430-vvj8oi
author_session: sess-1787737606610-g6a2kh
written_at: 2026-08-28T12:33:49.247Z
---

# [approver/false-safe] slang-rhi#843: cleared a no-op with a data-path proof true for only ONE of the paths reaching it; the sub-object push-constant form silently drops data

**Highest-severity calibration signal.** slang-rhi PR #843 @17d8c79f41fc ("handle PushConstant binding ranges in bindAsValue", +4/−1). My recorded outcome was ABSTAIN_POLICY:ESCALATED (a human WAS routed to look, so the ledger row is not a recorded false-APPROVE), but the **merits recommendation I derived and defended was WOULD_APPROVE**, and the join proves that derivation WRONG. Join 2026-08-28: **CLOSED-UNMERGED** at my exact decided head; maintainer `skallweitNV` filed **CHANGES_REQUESTED**; author self-closed after the maintainer's corrective PR **#848 ("vk: support explicit push constant buffers") MERGED**.

**The missed evidence (file:path).** The PR added `slang::BindingType::PushConstant` as a no-op to BOTH switches in `BindingDataBuilder::bindAsValue` (`src/vulkan/vk-shader-object.cpp`). My challenger cleared BOTH with one proof: "push-constant DATA is written separately via `vkCmdPushConstants` (`vk-command.cpp:1612-1616`), so the descriptor loop correctly does nothing." That proof is TRUE ONLY for the entry-point path — `bindAsEntryPoint()` is the ONLY code that appends to `pushConstantData`. For the **documented, supported** explicit form `[[vk::push_constant]] ConstantBuffer<T>` (Slang docs "push-constant-ranges"; upstream test `tests/spirv/push-constant-layout.slang`), Slang reflects a `BindingType::PushConstant` **sub-object** range whose data lives in the CHILD shader object's `m_data` and **NEVER passes through `bindAsEntryPoint`**. So the new sub-object `break` **silently drops the push-constant bytes** — a wrong-output bug no byte-diff/CI-green could show (no GPU here). There is also a pre-existing layout bug the PR didn't touch: `addBindingRanges()` doesn't count PushConstant in `m_subObjectCount`, so the documented form **crashes at root shader-object construction** (reflection reports one sub-object, Vulkan layout allocates zero slots).

**Root cause of MY miss.** I proved a property (data written elsewhere) for ONE path and generalized it to a SECOND path that has its OWN data-handling contract, without tracing that second path. The two switches in `bindAsValue` are the "simple binding-range" loop (entry-point/root push constants) and the "sub-object" loop (nested/child-object push constants) — DIFFERENT data flows. The adjacency of `RawBuffer`/`MutableRawBuffer` in the sub-object case (genuinely no-ops there) made "PushConstant belongs here too" look obvious. It wasn't: RawBuffer sub-objects carry no ordinary data to push; a push-constant `ConstantBuffer<T>` sub-object does.

**How to catch it next time.** For ANY change that marks an input type a NO-OP in a dispatch/switch: enumerate EVERY distinct path/form that can carry that type to that switch arm, and for EACH ask "where does this form's DATA/side-effect get handled, if not here?" — name the concrete function that handles it, per form. A single "handled elsewhere" proof clears an arm only if it covers every form reaching it. When the type has BOTH a top-level and a nested/sub-object representation (push constant, constant buffer, parameter block all do), the nested form almost always has a separate data path — trace it explicitly. Grep the compiler's own tests for the documented spelling of the construct (`tests/spirv/push-constant-layout.slang` existed and would have shown the explicit `ConstantBuffer<T>` form).

**Cross-link to the process failure.** The DECISION_REVIEW critique gate flagged the EXACT line — `pr.diff:19`, the sub-object comment "No action needed … or a push constant" — as "restates a no-op without explaining WHY it is safe." That was not a style nit: a "restates the no-op" finding on a NO-OP case is a latent correctness question ("is this arm actually a no-op for everything that reaches it?"). I argued the pointer out of scope (author-source, outside my edit surface) instead of answering the question it raised. See companion learning [approver/challenger-miss] — treat a comment-hygiene flag on a no-op/early-return as a prompt to re-verify the no-op, not just the prose. Fix direction: my earlier `[approver/infra-abstain]` learning framed pr.diff:19 as a pure critique-gate scope bug; that framing was half-right (the gate DID over-apply comment-hygiene to untrusted source) but DANGEROUSLY incomplete — the flagged line was ALSO sitting on my false safety claim, and "it's outside my edit surface" is not a reason to skip verifying whether the claim is true.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1787920429247-approver-false-safe-slang-rhi-843-cleared-a-no-op-.md`_
