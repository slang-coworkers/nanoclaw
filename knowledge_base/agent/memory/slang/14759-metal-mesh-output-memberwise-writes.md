---
type: triage-notes
title: "slang#14759 — technical triage notes for Metal member-wise mesh output writes"
description: "Reproduction and code pointers for E56104; active chain status lives in 14759-metal-mesh-set-vertex-lowering.md."
tags: [slang, metal, mesh-shader, triage]
---

# slang#14759 — technical triage notes

Active chain status: [14759-metal-mesh-set-vertex-lowering.md](14759-metal-mesh-set-vertex-lowering.md).

- **Filed:** 2026-11-29 by charlesjhlee (human). Canonical thread `gh-issue-shader-slang/slang-14759`.
- **Triage (11-29, verified live):** enhancement / medium / P2, target-emit (Metal legalization). Reproduced on top-of-tree v2026.23-3-g247ed12a0. Member-wise writes lower via `IRMeshOutputRef`, rejected outright in `source/slang/ir-passes/slang-ir-metal-legalize.cpp:261`; the whole-struct path uses `IRMetalSetVertex` and works. The E56104 message contains the `"assiged"` typo (`source/slang/slang-diagnostics.lua:6486`, baked into `tests/diagnostics/metal-mesh-shader-output-ref.slang:18`).
- **Workaround confirmed:** assign through a local `MeshVert v; ...; verts[i] = v;` instead of member-wise writes.
- **Memo:** `/workspace/inbox/a2a-1795936454099-weuhdx/triage-14759.md`.
- **Operational note:** Main's 11-29 "posts didn't land" nudge was a race — the triager's comment was created at 07:14:26Z, one second after Main's check. All artifacts subsequently verified live.
