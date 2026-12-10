---
type: issue
description: Bot-filed docs issue (stale "no mesh shaders" note in 09-targets.md) — DRAFT PR #14934 complete bot-side 12-08; resting on human review / ready flip
---

# #14885 — docs: stale "does not currently support mesh shaders" note in 09-targets.md

**Status:** CHAIN COMPLETE bot-side (2026-12-08 19:53Z): draft PR #14934 at head `f026c6728055`, peer review APPROVE_WITH_NITS applied, CI green; resting on human review/ready flip. **Filing chain:** slang-discord-support session
`sess-1796544841528-n5n1ru` (`discord-threads-2026-12-06`), dispatched 08:14Z by the maintainer
sweep to handle the mesh-shader Discord thread; filed the issue 08:16Z as its Terminal action.

## Why no triage chain (per filing policy + #14548 learning)
Body is bot-authored and carries master verification (stale note present on master 2026-12-06;
mesh/amplification/task stage support evidenced by `tests/pipeline/rasterization/mesh/` — 21 files,
DXIL+SPIR-V+Metal; PR history #11512/#11543/#11544/#9316/#12885). Our own chain's Terminal filing —
`issue_opened` on it gets a filed-only disposition, not a triage dispatch.

## Disposition
- Initially filed-only (12-06): docs-only fix, low severity.
- **12-07 maintainer go-ahead:** jkwak-work commented (7490829527): `We should re-word as "experimental"` and asked `@nv-slang-bot` to make a PR. Dispatched to slang-fixer owner session
  `sess-1796665520295-cv7qls` on the canonical thread with GitHub posting authorized. Direction is
  narrower than the issue body's suggested full target matrix: follow the maintainer's re-wording.
- **12-07 provider outage:** fixer turn failed twice with the generic NanoClaw failure notice;
  my turns saw `HTTP 429, too many requests`. One pinned redrive was sent; operator alerted on the
  dashboard. One-shot re-check `recheck-14885-doc-pr-30a7` fired 19:17Z, found still no PR/reply,
  re-escalated to the dashboard, and sent no further nudge. Never open a second owner session for this issue.
- **12-08 18:58Z recovery:** slang-fixer reported the task sentinel exists, no prior PR/issue reply
  was posted, blocker none known, ETA ~30 min for docs diff, draft PR, peer-review dispatch, and
  issue reply.
- **12-08 19:21/19:28Z PR up:** draft PR #14934 (`fix/issue-14885`, head `993d920d0003`,
  `pr: non-breaking`) changes one line in `docs/user-guide/09-targets.md`: "The Slang system does
  not currently support mesh shaders." → "Slang support for mesh shaders is currently experimental."
  PR body carries `Fixes #14885`; docs-only CI filtered/skipped, REUSE + CLA green; MERGEABLE.
  Explanation comment posted on the PR (7528612351); issue reply posted (7528623885) with the PR
  link. Explanation HTML also received from the fixer:
  `/workspace/inbox/a2a-1796758128746-u7nylp/2026-12-08-shader-slang-slang-pr14934-mesh-shader-experimental.html`.
- **12-08 19:29Z:** fixer dispatched peer review to `slang-reviewer` and is standing by for the
  verdict before the final Fix Report. Human review / ready-flip only after that; ready-flip goes to
  the weekly undraft list (no per-PR ask).
- **12-08 19:53Z head update:** PR head advanced to `f026c6728055cb58`. The note now reads:
   "Slang support for mesh shaders is currently experimental. See the [Metal](https://github.com/shader-slang/slang/blob/master/docs/user-guide/a2-02-metal-target-specific.md#mesh-shader-support)
   and [SPIR-V](https://github.com/shader-slang/slang/blob/master/docs/user-guide/a2-01-spirv-target-specific.md#supported-hlsl-features-when-targeting-spirv)
  target-specific notes for usage." Both anchors verified present on the branch. Updated explanation
  HTML: `/workspace/inbox/a2a-1796759592737-33kn5z/2026-12-08-shader-slang-slang-pr14934-mesh-shader-experimental.html`.
- **12-08 19:53Z final Fix Report:** fixed. 1 file, +4/−1. Docs-only: `git diff --check` PASS,
  Markdown formatting run, CI run 48146538854 SUCCESS. slang-reviewer verdict APPROVE_WITH_NITS —
  pointer nit applied in `f026c67280`; kept `experimental` per jkwak-work rather than the optional
  `preliminary` wording. Draft PR awaits human review; explanation comment updated (7528612351);
  issue reply remains 7528623885. Ready-flip → weekly undraft list (no per-PR ask).
- Suggested-fix background in the body: target matrix (DXIL sm_6_5+, SPIR-V 1.4+ w/
  VK_EXT_mesh_shader, Metal experimental); neighboring OpenGL chapter contradicts the stale D3D12 note.
