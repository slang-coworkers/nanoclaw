---
type: issue
description: Bot-filed docs issue (stale "no mesh shaders" note in 09-targets.md) — Terminal filing by the Discord support chain 12-06; held filed-only
---

# #14885 — docs: stale "does not currently support mesh shaders" note in 09-targets.md

**Status:** FILED-ONLY (2026-12-06). **Filing chain:** slang-discord-support session
`sess-1796544841528-n5n1ru` (`discord-threads-2026-12-06`), dispatched 08:14Z by the maintainer
sweep to handle the mesh-shader Discord thread; filed the issue 08:16Z as its Terminal action.

## Why no triage chain (per filing policy + #14548 learning)
Body is bot-authored and carries master verification (stale note present on master 2026-12-06;
mesh/amplification/task stage support evidenced by `tests/pipeline/rasterization/mesh/` — 21 files,
DXIL+SPIR-V+Metal; PR history #11512/#11543/#11544/#9316/#12885). Our own chain's Terminal filing —
`issue_opened` on it gets a filed-only disposition, not a triage dispatch.

## Disposition
- Filed-only: docs-only fix, low severity → no fixer chain while shepherds are loaded (filing policy:
  report fan-out, hold low-severity as filed-only).
- Operator informed on the dashboard 12-06.
- Suggested fix in the body: replace the note with the actual target matrix (DXIL sm_6_5+,
  SPIR-V 1.4+ w/ VK_EXT_mesh_shader, Metal experimental); also reconcile the OpenGL chapter's
  contradicting "supports the same mesh shader stages" line.
