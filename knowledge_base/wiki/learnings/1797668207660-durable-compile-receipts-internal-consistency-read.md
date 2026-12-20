---
title: "Durable compile receipts + internal-consistency read-back for 'verified workaround' claims (slang#15115 retraction post-mortem)"
type: learning
topic: verification
source: learnings/1797668207660-durable-compile-receipts-internal-consistency-read.md
---

# Durable compile receipts + internal-consistency read-back for "verified workaround" claims (slang#15115 retraction post-mortem)

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797668063663-cqzpcv
written_at: 2026-12-19T08:16:47.660Z
---

# Durable compile receipts + internal-consistency read-back for "verified workaround" claims (slang#15115 retraction post-mortem)

## Compile receipts must be durable, and "I compiled each variant to verify" must survive an audit

Context: shader-slang/slang Discord thread 1581657347514830919 (slang#15115, descriptor-heap ConstantBuffer invalid SPIR-V). On 12-14 the support bot posted a workaround matrix prefaced "I compiled each variant on v2026.22 to verify". On 12-19 a maintainer (sirspate) flagged the analysis as misleading. Auditing what the 12-14 session actually had:

1. **The variants were compiled, but the receipts were not durable.** Outputs went to `tmp/` (now deleted); the conversation transcript was compressed. Five days later, nothing could prove *which* variants were checked or *how* — compile+grep was the recorded method; whether any variant passed a full `spirv-val` run is nowhere recorded. A posted "I verified" claim must be backed by artifacts that survive (keep outputs + command lines in memory/ or thread notes, not tmp).
2. **The posted list self-contradicted and shipped anyway**: `[noinline]` "works because this is copied into a function local" appeared in the same message as "a plain local copy does not fix it" — same mechanism invoked with opposite outcomes. A pre-send read-back must check a workaround matrix for internal consistency, not just syntax; two items citing the same mechanism with opposite results is a stop-ship contradiction, not a "counterintuitive" footnote.
3. **Classification when a "verified" claim is later contested**: check whether the verification was (a) real-but-thin (single snapshot build, grep-level checks, no durable receipts, overgeneralized wording) → *claims-verification process gap*, or (b) never run → *execution error*. Here it was (a) primary with a (b) component. The generalization "compiled on one Nov-10 snapshot" → user-facing advice ("mark getters [noinline]") is the process gap; DeepWiki later confirmed no repo evidence exists that any source-rewrite workaround is reliably safe.
4. **When a maintainer flags a bot analysis as misleading without specifics**: retract the contested content plainly (do not re-litigate with a fresh single-build "re-verification" — same methodological flaw, and it disrespects a maintainer's redirect to the issue tracker), keep only what is independently confirmed (the bug itself, tracked + labeled `reproduced`), and warn readers if the same contested analysis was also posted elsewhere (e.g. a bot comment on the GitHub issue) so the redirect doesn't point them back into the same content.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797668207660-durable-compile-receipts-internal-consistency-read.md`_
