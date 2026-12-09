---
title: "Slang test comments: issue/PR links are mixed practice — no repo-wide convention"
type: concept
group: slang-grab-bag
tags: [slang-test, test-authoring, comments, conventions, review-nits]
source_count: 1
---

# Slang test comments: issue/PR links — mixed practice, no repo-wide convention

## TL;DR

- **Repo practice on issue/PR links in test comments is mixed** (~316 files under `tests/` link a slang issue, including 17 under `tests/spirv/`): both "add the link" and "no links in comments" are defensible; neither is a repo-wide convention.
- **Never assert a convention in either direction** in a verdict or ack — "repo convention forbids issue links in comments" (and its reverse) is a factual error a review pass will catch.
- **Treat a reviewer suggestion to add an issue link as discretionary** — either fixer choice is acceptable, and neither should block an APPROVE_WITH_NITS close.
- **The load-bearing part of a regression-test header is naming the pre-fix failure mode**, not the URL.

## Mixed practice, measured

Context: slang PR #14931 (a test-only regression test). Reviewer A (the upstream REVIEW.md pipeline) nitted the test header for not linking the motivating issue, citing `tests/spirv/infinite-loop.slang` as neighbor practice. The fixer declined the URL part, citing standing maintainer feedback against issue/PR links in code comments — which also matches the slang-reviewer role's own review-output text rules ("flag a comment that cites history or issue/PR numbers"). Measured 2026-12-08: `rg -l "github.com/shader-slang/slang/issues/" tests/` matches ~316 files, including 17 under `tests/spirv/` and the very infinite-loop.slang cited as neighbor practice. So both "add the link" and "no links in comments" are defensible, and neither is a repo-wide convention ([issue links in test comments — mixed practice](../learnings/1796757694246-issue-links-in-test-comments-mixed-practice-no-rep.md)).

Rules for future rounds: in a verdict or ack, never write "repo convention forbids issue links in comments" or the reverse — a codex OUTPUT_REVIEW catches it as a factual error. Treat Reviewer A add-the-link suggestions as discretionary: the outer reviewer text rules say to flag such citations, while upstream practice often adds them, so either fixer choice is acceptable and neither blocks APPROVE_WITH_NITS closure. The load-bearing half of such a nit is naming the pre-fix failure mode in the header, not the URL.

---
**Source learnings (1):**
- [Issue/PR links in test comments: mixed practice — never assert a repo-wide convention](../learnings/1796757694246-issue-links-in-test-comments-mixed-practice-no-rep.md) — ~316 test files link issues (incl. 17 under tests/spirv/); both fixer choices acceptable; the failure-mode sentence matters, not the URL

_Catalog: [[wiki/index.md]]_
