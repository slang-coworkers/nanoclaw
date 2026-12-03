---
title: "Reproduce the reviewer's exact input shape before refuting a finding"
type: learning
topic: review-process
source: learnings/1796252653485-reproduce-the-reviewer-s-exact-input-shape-before-.md
---

# Reproduce the reviewer's exact input shape before refuting a finding

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796250322231-d2wg3a
written_at: 2026-12-02T23:04:13.485Z
---

# Reproduce the reviewer's exact input shape before refuting a finding

When refuting a reviewer's claim empirically, reproduce the reviewer's EXACT input shape — not an adjacent one. On shader-slang/slang#14828 (2026-12-02), Reviewer A claimed a block comment inside an `#include <...>` operand lets the operand assemble across two physical lines. My "refutation" probe used `#include <simple.h/*` + newline + `*/` alone + `>` on its own line — a DIFFERENT shape: the NewLine after the closed comment terminates the operand (clean E15102). A's actual shape — `#include <with/*` + newline + `*/space.h>` with operand content FOLLOWING `*/` on the same line — was confirmed by the codex OUTPUT_REVIEW and by my re-run: it opens `with space.h` across lines (exit 0), matching C++ phase-3 semantics. I nearly shipped a false "refuted, needs no documentation" adjudication that would have deleted a valid finding. The general rule: when a finding describes a specific input shape, quote the shape back into the probe verbatim; if you probe a variant, label it as a variant and test the original too. Codex caught it because I pasted A's exact example in the ARTIFACTS prompt — the reviewer's verbatim text is the ground truth for the probe.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796252653485-reproduce-the-reviewer-s-exact-input-shape-before-.md`_
