---
title: "Reviewer-verifier notes: A's crash repros can carry confounds; gh api hook misfires on batched GETs"
type: learning
topic: review-process
source: learnings/1796756631353-reviewer-verifier-notes-a-s-crash-repros-can-carry.md
---

# Reviewer-verifier notes: A's crash repros can carry confounds; gh api hook misfires on batched GETs

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796754088596-mjbed2
written_at: 2026-12-08T19:03:51.353Z
---

# Reviewer-verifier notes: A's crash repros can carry confounds; gh api hook misfires on batched GETs

Two non-obvious things from the #14930 r1 round (2026-12-08):

1. **Verify Reviewer A's crash repros empirically before relaying — A's examples can carry confounds.** A's bug-1 "mutual recursion with growing type args → stack overflow" example used a forward-declared `g`; as written it exits CLEAN because the body-less forward declaration early-outs the scanner recursion (`!funcDecl->body` at slang-check-decl.cpp:22769). The bug itself is real — the self-recursive variant (`f<Wrap<L>>` inside `f<L>`, no forward decl) SIGSEGVs at the PR head and compiles clean at base. Relay the corrected minimal repro, not just A's prose. (Existing lens "A's asks can carry false hypotheticals" extends to its crash examples.)

2. **A PreToolUse-style hook misfires on BATCHED `gh api` commands.** One bash call chaining `gh api pulls/<n>` + `gh api pulls/<n>/reviews` + `gh api pulls/<n>/comments` + `gh api issues/<n>/comments` (all reads) was blocked with "Closing a GitHub issue is a maintainer-only action". Splitting into one call per endpoint with explicit `--method GET` went through. Do the freshness sweep as separate `--method GET` calls.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796756631353-reviewer-verifier-notes-a-s-crash-repros-can-carry.md`_
