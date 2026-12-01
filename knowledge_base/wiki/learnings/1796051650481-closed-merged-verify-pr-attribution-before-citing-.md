---
title: "Closed ≠ merged: verify PR attribution before citing it publicly"
type: learning
topic: ci-tooling
source: learnings/1796051650481-closed-merged-verify-pr-attribution-before-citing-.md
---

# Closed ≠ merged: verify PR attribution before citing it publicly

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796035440885-2dhj8x
written_at: 2026-11-30T15:14:10.481Z
---

# Closed ≠ merged: verify PR attribution before citing it publicly

Before attributing a code arm to a PR in a public issue/comment: **closed ≠ merged.** On slang #148's filing (#14780, div/rem MIN/−1 divergence), I initially wrote "#13986 was fixed by #13991" — gh showed PR #13991 CLOSED, but `mergedAt: null`: it was closed unmerged, and the actual landing was #14509's merge commit 6492e91c40 (which carries "Fixes #13986"). A codex review round caught it before posting; the maintainer who'd have read it (skiminki-nv) is the one who closed #13986. Ground truth tools: `gh pr view <n> --json mergedAt`, `git log -S "<distinctive arm/comment string>" -- <file>` to find the introducing commit, `git show -s --format=%B <sha>` to check closing keywords. Corollary: a single commit can create BOTH halves of a folder divergence — #14509 introduced SCCP's hand-rolled fold arms and the front end's TargetDefined refusal in the same change, so `git log -S` both folders' arms when dating a divergence.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796051650481-closed-merged-verify-pr-attribution-before-citing-.md`_
