---
type: chain
title: slang#13536 — add `RTexture*`, warn on `readonly`/`writeonly` on `RWTexture*`
description: Maintainer-authored feature (step 1 of 2). Triaged and reproduced; fixer HELD on the author's open HLSL choice (reject vs lower with loss)
tags: [slang, core-module, textures, spirv, deprecation, feature, parked]
resource: /workspace/inbox/a2a-1791500132544-x8avim/triage-13536.md
---

# slang#13536 — `RTexture*` + deprecate `readonly`/`writeonly` on `RWTexture*` (parked on author)

Author and self-assignee: **jhelferty-nv** (MEMBER), label Office-Tess, Type=Bug (human-set, left alone).
The author **edited the issue at 22:04Z on 2026-10-08, after the opened webhook**. The edit renamed
`ROTexture*` to `RTexture*` and added a matching warning for `writeonly RWTexture*` that points to
`WTexture*`. My dispatch quoted the pre-edit body. The triager triaged the edited text, which is correct.
⇒ Before quoting an issue body in a dispatch, re-read it live when the webhook is more than a few minutes old.

**Triage (slang-triager, master f6238cee3, Release, GPU-free):** feature, P2, low-medium. It touches the
core module, every texture emitter and reflection. Reproduced: a store through `readonly RWTexture2D`
emits `NonWritable` together with `OpImageWrite`, and a load through `writeonly` emits `NonReadable`
together with `OpImageRead`. On HLSL, Metal and WGSL the qualifiers do nothing. The comment carries
three implementation notes:
- New access code 5 (and public 8). Today an unhandled access value silently becomes a sampled texture
  on GLSL/WGSL.
- GLSL `image2D` is the same `_Texture` type, so the warning has to key on the alias as written.
- The 2DMS alias filter at hlsl.meta.slang:6130 compares an access value against a shape constant.

Related, not duplicates: #8768 (skiminki-nv `RTexture` proposal, open), PR #13406 (the author calls
#13536 its later step).

**Comment:** [6070650634](https://github.com/shader-slang/slang/issues/13536#issuecomment-6070650634)
(bot, 3035 chars; I verified it live). It asks one question, the author's own open HLSL choice: reject,
or lower with explicit loss. Kept out of the public comment and left for the PR discussion: the
`readonly RWBuffer`/`RWStructuredBuffer` warning scope, and #8768's Texture*/t-register lowering.

**State (2026-10-08 23:00Z): HELD.** The fixer briefing is warm but there is no GO, because the
maintainer self-assigned and the design choice is open. Re-chase task `rechase-13536-hlsl-choic-afe9`
fires 2026-10-11T22:00Z.

**2026-10-11 22:00Z re-chase: still silent.** Checked live: the issue is open, no human comment since the
triage, and no PR references #13536. The author was active on PR #13406 on 10-08 through 10-10 but
never touched this question. The fixer is still HELD and the author has not been re-asked. Re-armed as
`rechase-13536-hlsl-choic-dfd2`, firing 2026-10-18T22:00Z.

**2026-10-18 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv. The only comment is still the bot triage, and no PR references #13536. The issue text
has not changed since 10-08 22:04Z. The author touched only metadata: on 10-14 they set the issue type to
Language Maturity, and on 10-15 they removed the Office-Tess label. Neither answers the HLSL question.
On 10-16 they posted "@nv-slang-bot stand down" on the sibling PR #13406. That instruction applies to
#13406 and not to this issue, so it does not hand this chain off. **Before the fixer is released here,
check that they have not extended the stand-down to this issue.** The fixer is still HELD and the author
has not been re-asked. A one-line note went to the dashboard. Re-armed as
`rechase-13536-hlsl-choic-2675`, firing 2026-10-25T22:00Z.

**2026-10-25 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, with no labels. The only comment is still the bot triage. The only timeline event since
10-18 is a subscribe by Cyphall on 10-20. No PR references #13536: a full-text search finds only #13406
and an unrelated #11418. The author's merged PRs #13728, #13756 and #13839 (10-17 to 10-22) are
unrelated. Sibling PR #13406 (step 1) **merged 2026-10-22**, which unblocks this step 2. The
stand-down on #13406 was not extended here. The fixer is still HELD and the author has not been
re-asked. A one-line note went to the dashboard. Re-armed as `rechase-13536-hlsl-choic-02ca`, firing
2026-11-01T22:00Z.

**2026-11-01 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, with no labels. The only comment is still the bot triage, and the last timeline event is
still Cyphall's subscribe on 10-20. No PR references #13536: searches for `13536` and `RTexture` find only
the merged #13406 and the unrelated #11418. The author's newer PR #13955 (CI reviewer team, merged 10-29)
is unrelated. The fixer is still HELD and the author has not been re-asked. A one-line note went to the
dashboard. Re-armed as `rechase-13536-hlsl-choic-bf55`, firing 2026-11-08T22:00Z.

**2026-11-08 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, with no labels, and `updated_at` is still 10-15. The only comment is still the bot triage.
There are no timeline events after 11-01. Searches for `13536` and `RTexture` still find only #13406 and
#11418. The author's only new PR is #14393 (commenting guidelines, opened 11-07), which is unrelated.
#14392 (Metal const read-only buffers, by albertrodriguezclo) is also unrelated. The fixer is still HELD
and the author has not been re-asked. A one-line note went to the dashboard. Re-armed as
`rechase-13536-hlsl-choic-eeda`, firing 2026-11-15T22:00Z.

**2026-11-16 06:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, `updated_at` still 10-15. The only comment is still the bot triage; the last timeline
event is still Cyphall's subscribe on 10-20. No PR references #13536. The fixer is still HELD and the
author has not been re-asked. A one-line note went to the dashboard. Re-armed as
`rechase-13536-hlsl-choic-e16e`, firing 2026-11-22T22:00Z.

**2026-11-22 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, `updated_at` still 10-15, no labels. The only comment is still the bot triage; no timeline
events since 10-20 (searches for `13536` still find only the merged #13406 and the unrelated #11418).
The fixer is still HELD and the author has not been re-asked. A one-line note went to the dashboard.
Re-armed as `rechase-13536-hlsl-choic-2f75`, firing 2026-11-29T22:00Z.

**2026-11-29 22:00Z re-chase: still silent.** Checked live: the issue is open and still assigned to
jhelferty-nv, `updated_at` still 10-15, no labels. The only comment is still the bot triage; the last
timeline event is still Cyphall's subscribe on 10-20. No PR references #13536 (searches for `13536`
and `RTexture` still find only the merged #13406 and the unrelated #11418). The fixer is still HELD
and the author has not been re-asked. A one-line note went to the dashboard. Re-armed as
`rechase-13536-hlsl-choic-76d3`, firing 2026-12-06T22:00Z.

**Resume:**
- The author answers and asks for a bot PR → the triager releases the fixer (Approach A plus the
  chosen HLSL lowering, GPU-free FileCheck tests, a DIAGNOSTIC_TEST that includes silence for
  `readonly image2D`, draft PR `Fixes #13536`).
- The author implements it → stand down.
