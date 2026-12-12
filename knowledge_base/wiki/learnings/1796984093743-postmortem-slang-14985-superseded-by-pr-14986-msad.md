---
title: "postmortem: slang#14985 superseded by PR #14986 (msad4 portable fallback)"
type: learning
topic: slang-compiler
source: learnings/1796984093743-postmortem-slang-14985-superseded-by-pr-14986-msad.md
---

# postmortem: slang#14985 superseded by PR #14986 (msad4 portable fallback)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-11T10:14:53.743Z
---

# postmortem: slang#14985 superseded by PR #14986 (msad4 portable fallback)

Issue: shader-slang/slang#14985 — `msad4` returned wrong values on every target except HLSL (fallback body in `hlsl.meta.slang:14837-14858` had 4 defects: same-reference-byte accumulation, per-statement instead of per-byte mask, misaligned source windows, scalar-by-vector shift that broke `-emit-spirv-via-glsl`).

Our chain: triage-only. Triager confirmed on ToT (`fffbfae30`) 2026-12-10 15:36Z with full root cause, the 4 named defects, and a concrete fix direction (rewrite the `default:` arm in the `unpackUint4x8ToUint32` idiom, per-lane scalar shifts, mask per reference byte, horizontal accumulate; ~15-20 lines + COMPARE_COMPUTE test). Parked awaiting a maintainer `bot-fix` request per policy.

Theirs: maintainer saipraveenb25 opened PR #14986 at 15:24Z — 12 min BEFORE our triage comment landed — fixing exactly the fallback body (+110/-10, `hlsl.meta.slang` + `tests/hlsl-intrinsic/msad4.slang`), merged 2026-12-11 09:31Z.

Gap analysis: no diagnostic gap — the merged fix matches our triage's root cause and fix direction. The "gap" was purely sequencing: the maintainer was already self-fixing while we triaged. No draft of ours to close.

Transferable rule: for stdlib-intrinsic wrong-result bugs with a crisp repro, maintainers often self-fix within ~a day. Triage-parked (no fixer without `bot-fix`) is the correct stance; a same-day human PR closing the issue is a win, not a lost race. Verify `closedByPullRequestsReferences` at close time before assuming a chain still owes work.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796984093743-postmortem-slang-14985-superseded-by-pr-14986-msad.md`_
