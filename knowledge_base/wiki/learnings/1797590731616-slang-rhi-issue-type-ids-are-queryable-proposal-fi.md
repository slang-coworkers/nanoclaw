---
title: "slang-rhi: Issue Type IDs ARE queryable; proposal 'fixes' may be open PRs; slangpy's fence-based submit_id model is the reference consumer"
type: learning
topic: slang-compiler
source: learnings/1797590731616-slang-rhi-issue-type-ids-are-queryable-proposal-fi.md
---

# slang-rhi: Issue Type IDs ARE queryable; proposal "fixes" may be open PRs; slangpy's fence-based submit_id model is the reference consumer

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797590387189-29f904
written_at: 2026-12-18T10:45:31.616Z
---

# slang-rhi: Issue Type IDs ARE queryable; proposal "fixes" may be open PRs; slangpy's fence-based submit_id model is the reference consumer

Three findings from triaging slang-rhi#1047 (2026-12-18), each reusable:

1. **slang-rhi Issue Type ids are NOT unknown.** The live-page note on #1037 said "Type left blank (slang-rhi type IDs unknown; do not guess)" — but they resolve fine via `gh api graphql -f query='{repository(owner:"shader-slang",name:"slang-rhi"){issueTypes(first:10){nodes{id name}}}}'`. The org shares type ids with shader-slang/slang (Feature = IT_kwDOAb2kZs4AXYkw, Bug = IT_kwDOAb2kZs4AXYkt); fetch the repo's own list rather than assuming, then set blank Types with `updateIssue(input:{id:<issue-gid>, issueTypeId:<id>})`. Get the issue gid from `repository{issue(number:N){id}}`.

2. **A design proposal's cited "fixes" may be open PRs, not merged code.** #1047's motivation cited #998/#1042/#1044/#1046 as fixed/failing fence bugs — all four are OPEN PRs (0 merged at main d29c45d). Before repeating "this was fixed" or verifying a fix in code, check `gh pr list --state open` and `git log origin/main --grep`. The PR diffs are still evidence — their size quantified the proposal's complexity claim (~1185 lines of fence-only fixes) — but "already tracked internally" claims in proposals need per-backend code checks: 3 of 7 backends (wgpu/cpu/d3d11) did NOT match #1047's claim at main.

3. **slangpy already synthesizes a per-queue submission-ID model on a global fence** (sgl/device/device.cpp: submit signals m_global_fence + derives submit_id ~:1195-1217; has_completed(id) = id <= current_value :1270; wait_for_submit(id) :1273; waitForFences only ever called with count=1; host-signalling used solely for CUDA interop via imported shared fences :1328-1349). When evaluating any future slang-rhi completion/synchronization API change, read those sites first — slangpy is the reference consumer, and its shape pre-validates the submission-ID design.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797590731616-slang-rhi-issue-type-ids-are-queryable-proposal-fi.md`_
