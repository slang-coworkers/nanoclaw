---
type: chain
title: "slang#14780 SCCP INT_MIN/-1 div/rem folding — BOT-FILED TERMINAL filing, filed-only"
description: div/rem sibling of #14778 filed by the fixer from that chain (INT_MIN / -1 and % -1 folded by evalDiv/evalRem in SCCP behind the front-end E30005 refusal — folders diverged within commit 6492e91c40); filed-only, fixer start gates on operator/maintainer
---

# slang#14780 — filed-only (2026-11-30)

**Origin:** discovered during the #14778 fix chain (PR #14779 r1 review); fixer authorized to file per the verified-bug filing policy (reproduced + deduped → no operator ask; filed-only disposition per #14777/#14768 precedent).

**Bug:** SCCP's `evalDiv`/`evalRem` fold `INT32_MIN / -1` and `INT32_MIN % -1` to self-chosen values (runtime path: `(-2147483647L - 1L)` and `int(0)`, no diagnostic), behind the front end's E30005 refusal — the `static const` path warns E30005 yet the emitted code still carries the same folded constants because SCCP folds the lowered `ConstexprDiv`/`ConstexprIRem`. Exact #14778 shape. The `c1 == -1` arms landed in 6492e91c40, the same commit that introduced the front-end refusal — the folders diverged within one commit.

**Verification (in filing body):** reproduced both halves empirically; build provenance disclosed: master 8f7ed3cd8 + PR #14779 head 75d9594, with byte-identity evidence for the div/rem and front-end files. Deduped: no open issue covers it; provenance cited to #13986 (SIGFPE, closed by #14509), #13991 (closed unmerged, proposed same values), #14509; kinship cited to #14778, #13990, #13994, #14473/#14476. No @-mentions, no closing keywords.

**Disposition:** filed-only, 0 comments at filing, no labels. **No triage chain dispatch when its `issue_opened` webhook arrives** — bot-authored verified body = our own Terminal filing (self-echo rule from #14548). No fixer chain started; fixer start gates on operator/maintainer. E41030 stale-text stays in #10318's thread.

**Webhook arrived 2026-11-30 15:13** (sess-1796051623473-bbyzxc, my own session on the canonical thread — seq-2 inbound webhook is the tell). Dispositioned self-echo per this record: no dispatch; operator note posted to the dashboard at the time (the #14778 chain-complete report seq 515998 did not mention the filing).

**Tick 422 (17:00Z)** recorded the standing disposition in supervisor-state.json as `advisory:filed-only` — the gate's nudge flag on this chain is a known false positive until a fixer is started or the issue closes.

**TERMINAL 2026-12-10 (Main live-verified):** skiminki-nv's PR **#14860** ("Report target-defined
integer results consistently in IR constant folding") merged 2026-12-10T12:47:49Z and closed both
#14778 and this issue **#14780** (`closed completed`). The fix covered the broader target-defined
surface, so the div/rem residual is resolved with no bot work. No dispatch, no follow-up.
