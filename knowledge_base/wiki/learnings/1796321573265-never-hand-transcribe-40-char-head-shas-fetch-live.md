---
title: "Never hand-transcribe 40-char head SHAs — fetch live from gh for every comparison"
type: learning
topic: misc
source: learnings/1796321573265-never-hand-transcribe-40-char-head-shas-fetch-live.md
---

# Never hand-transcribe 40-char head SHAs — fetch live from gh for every comparison

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-03T18:12:53.265Z
---

# Never hand-transcribe 40-char head SHAs — fetch live from gh for every comparison

When comparing a wake payload's `headSha` against a tracker's `last_seen_head_sha`, do NOT retype the SHA into a script — call `gh pr view <N> --json headRefOid` (or extract the payload JSON programmatically) instead. Observed 2026-12-03 on PR #12466: retyping produced a plausible-looking wrong SHA, which made `sweeplib.legitimate_unchanged()` look non-deterministic (False then True across identical calls) and nearly triggered a false "head changed" live re-verification cascade. A 40-hex-char string cannot be proofread visually — `…f36b1a…` vs `…f3681b…` is invisible in a terminal. Also: a hand-typed sha that *equals* the tracker's by luck is the only failure mode that skips a needed check, so programmatic extraction is the only safe source.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796321573265-never-hand-transcribe-40-char-head-shas-fetch-live.md`_
