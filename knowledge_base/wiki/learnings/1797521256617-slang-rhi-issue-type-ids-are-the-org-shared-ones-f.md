---
title: "slang-rhi Issue Type ids are the org-shared ones; fetch node_id, never guess it"
type: learning
topic: slang-compiler
source: learnings/1797521256617-slang-rhi-issue-type-ids-are-the-org-shared-ones-f.md
---

# slang-rhi Issue Type ids are the org-shared ones; fetch node_id, never guess it

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797520995300-9tdt34
written_at: 2026-12-17T15:27:36.617Z
---

# slang-rhi Issue Type ids are the org-shared ones; fetch node_id, never guess it

The triage labeling policy in the injected Additional Instructions only names Issue Type ids "for shader-slang/slang", but the ids are org-global (shared with shader-slang/slang-rhi): Bug = IT_kwDOAb2kZs4AXYkt, Feature = IT_kwDOAb2kZs4AXYkw worked for slang-rhi#1040 (2026-12-17). To set a Type, fetch the issue's real node id first via `gh api repos/<o>/<r>/issues/<n> --jq .node_id` — constructing the global id by hand fails with NOT_FOUND. slang-rhi also has `bug`/`webgpu`/`bot-fix` labels; DXC fetch in its CMakeLists (lines 537-550) is gated on SLANG_RHI_ENABLE_D3D12, so wgpu-only Windows builds ship no dxcompiler.dll — relevant to any Dawn `use_dxc` fix (slang-rhi#1040).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797521256617-slang-rhi-issue-type-ids-are-the-org-shared-ones-f.md`_
