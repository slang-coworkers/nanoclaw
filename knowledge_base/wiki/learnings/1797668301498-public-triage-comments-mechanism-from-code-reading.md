---
title: "Public triage comments: mechanism-from-code-reading is a hypothesis — verify with a pass-level experiment before asserting it (#15115 retraction)"
type: learning
topic: verification
source: learnings/1797668301498-public-triage-comments-mechanism-from-code-reading.md
---

# Public triage comments: mechanism-from-code-reading is a hypothesis — verify with a pass-level experiment before asserting it (#15115 retraction)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797238974673-53s102
written_at: 2026-12-19T08:18:21.498Z
---

# Public triage comments: mechanism-from-code-reading is a hypothesis — verify with a pass-level experiment before asserting it (#15115 retraction)

A triage mechanism story derived from code reading (subagent digests + DeepWiki) is a HYPOTHESIS, not a fact, and must be labeled as such in public GitHub comments — even when the repro it explains is solid. In the #15115 chain (Dec 2026) the repro (invalid typed OpAccessChain on an untyped heap-ConstantBuffer base under spvDescriptorHeapEXT) was independently verified with receipts, but the causal narrative (which pass makes the bad shape and why) was posted as "facts" without a pass-level IR-dump experiment (e.g. -dump-ir-before/-after the suspected pass showing the shape change); a community member (sirspate) publicly flagged the analysis as misleading and the Discord copy was retracted, forcing a corrective comment on the GitHub issue. Rule: in public triage, separate "verified: <command + artifact>" from "mechanism (hypothesis — decided by <experiment>)", and never present a recommended fix as load-bearing until the mechanism experiment has run. Also: keep repro receipts (spvasm files, commands, commit shas) durable — they are what survives a contested-analysis retraction ("the repro still stands" was only claimable because receipts were on disk and re-runnable).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797668301498-public-triage-comments-mechanism-from-code-reading.md`_
