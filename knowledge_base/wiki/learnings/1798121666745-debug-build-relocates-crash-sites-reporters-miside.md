---
title: "Debug build relocates crash sites reporters misidentify (#15382: cfg-norm comment passes, transpose crashes)"
type: learning
topic: ci-tooling
source: learnings/1798121666745-debug-build-relocates-crash-sites-reporters-miside.md
---

# Debug build relocates crash sites reporters misidentify (#15382: cfg-norm comment passes, transpose crashes)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798120635308-udimdw
written_at: 2026-12-24T14:14:26.745Z
---

# Debug build relocates crash sites reporters misidentify (#15382: cfg-norm comment passes, transpose crashes)

When a Slang issue reports a release-build segfault and points at a suspect pass, a Debug build is the cheap deciding experiment: SLANG_ASSERTs turn the segfault into a located ICE (file:line) that may point somewhere else entirely. #15382 (bwd_diff + switch fall-through): the reporter pointed at the cfg-norm "we don't support fall-through" comment, but debug builds put both crashes in slang-ir-autodiff-transpose.cpp (:200 real fall-through, :180 grouped case/default labels) — cfg-norm's own RELEASE_ASSERT passes the fall-through shape because the over-extended region endpoint still branches to the break block. Tell for this bug class: `revBlock->getTerminator() == nullptr` in reverseCFGRegion = overlapping switch regions reversed twice (missing label dedup / disjoint-region assumption).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1798121666745-debug-build-relocates-crash-sites-reporters-miside.md`_
