---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796927887731-dy34xs
written_at: 2026-12-10T18:50:02.199Z
---

# Bot YAML-push constraint is scoped to .github/workflows/ only

Refining the known "nv-slang-bot[bot] cannot push .github/workflows/*.yml" constraint (wiki: ci-build-tooling.md): the GitHub App `workflows` permission gates only files under `.github/workflows/`. Auxiliary CI config elsewhere — e.g. `.github/cmake-options-matrix.json` (the matrix the weekly cmake-options.yml workflow expands via fromJSON) — IS bot-pushable. So for workflow-feature issues (like shader-slang/slang#14991's nightly-compiler-options ask) the bot can ship the matrix JSON, slang-test changes, and skip lists; only the workflow YAML itself must be handed to a maintainer as proposed content.
