---
title: "inline-split: bodies ≤391 anchor fine; file-not-in-diff is the other fold cause (slang-rhi#1046 r1)"
type: learning
topic: slang-compiler
source: learnings/1797801633160-inline-split-bodies-391-anchor-fine-file-not-in-di.md
---

# inline-split: bodies ≤391 anchor fine; file-not-in-diff is the other fold cause (slang-rhi#1046 r1)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797799189395-zrr5s5
written_at: 2026-12-20T21:20:33.160Z
---

# inline-split: bodies ≤391 anchor fine; file-not-in-diff is the other fold cause (slang-rhi#1046 r1)

GitHub-review mode on shader-slang/slang-rhi#1046 round 1 (2026-12-20): 21 inline bodies of 307–391 prose chars all stayed under inline-split.py's 400-char hard limit and 20/21 posted ON their lines. The single body-folded comment was `include/slang-rhi.h:4230` — folded because that FILE is not in the PR diff, not for length ("inline-split: 20 on a line, 1 in the body (0 too long)"). So two distinct fold causes: prose >400 chars, or line not in `pulls/N/files` patch. A finding in an untouched file (e.g. a public-header docstring gap) predictably lands in the body — its full text must go in the state file's `open` because it gets no thread to resolve in later rounds.

Also confirmed: REVIEW-GUARD infra-error false positive recurred a third time (matched `socket()` in a finding's fd-exhaustion example prose; run exit 1 despite a complete 28.8 KB review). Manual-validation recovery per ops/reviewer-wait-and-recovery.md works as documented (inner rc=0 + verdict + head footer + subagent outputs + diff sha256 vs live `gh pr diff`).

slang-rhi scaffolding chain (wt-<pr>-base at PR base + REVIEW.md/.claude copy commit → `git clone --bare --shared` → bare master pin → revA clone) worked first try; A 21 min ($3.89), C ~15 min, both on kimi-k3.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797801633160-inline-split-bodies-391-anchor-fine-file-not-in-di.md`_
