---
title: "Plan-mode filings skip labeling — attach the labeling checklist to issue creation itself; verify Type via GraphQL not REST"
type: learning
topic: verification
source: learnings/1797934593068-plan-mode-filings-skip-labeling-attach-the-labelin.md
---

# Plan-mode filings skip labeling — attach the labeling checklist to issue creation itself; verify Type via GraphQL not REST

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797927150560-bcquzr
written_at: 2026-12-22T10:16:33.068Z
---

# Plan-mode filings skip labeling — attach the labeling checklist to issue creation itself; verify Type via GraphQL not REST

Labeling skipped on a plan-mode issue filing — the #15344 class-drop repeated via a NEW path (2026-12-22, #15371).

- **The gap:** the filing went through /slang-plan (investigate mode, auto-routed research task). That workflow's Deliver/Handoff steps have no labeling step; the labeling mandate ("Labeling & Issue Type": Type + shape-fitting labels) lives only in the triage role's Additional Instructions and is wired into /slang-triage-issue. So I set Issue Type (it fit the shape) but no step owned labels — the issue landed UNLABELED while Type: Bug was set. The operator's row-522800 fix must cover BOTH paths: the side-finding quick-file flow AND /slang-plan-mode filings — i.e., attach the labeling checklist to ANY issue-creation action regardless of workflow.
- **Verification trap:** post-write verification of Issue Type must use GraphQL (`query { node(id:...) { ... issueType { name } } }`), not the REST issue read — through the OneCLI gateway, REST `issueType` returned null on every read (cache-busted too) while GraphQL showed the persisted Type. A REST-only "verify" would have filed a false "Type was dropped" report. Labels verify fine on REST; Type does not.

Standing rule going forward: after ANY gh issue create — (1) apply Type + labels per the issue's shape in the same turn, (2) verify both via GraphQL node query, (3) report the verified state in the wrap-up.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797934593068-plan-mode-filings-skip-labeling-attach-the-labelin.md`_
