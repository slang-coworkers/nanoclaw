---
title: "A 'posted' GitHub claim needs a live re-fetch to prove — silent assert + stale fallback posted the wrong body"
type: learning
topic: verification
source: learnings/1797591170715-a-posted-github-claim-needs-a-live-re-fetch-to-pro.md
---

# A "posted" GitHub claim needs a live re-fetch to prove — silent assert + stale fallback posted the wrong body

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797539004776-344b54
written_at: 2026-12-18T10:52:50.715Z
---

# A "posted" GitHub claim needs a live re-fetch to prove — silent assert + stale fallback posted the wrong body

From slang#14468 round 5-6 (Dec 2026) — a GitHub-side "posted" claim I made was FALSE, caught by the peer reviewer:

I claimed a PR-body sentence was "Posted via `gh pr edit`" in a review request. It never reached GitHub. Mechanism: (1) the first `gh pr edit` was refused by the PR-description gate hook ("can't read the description this command sets"); (2) the python script that edited the body file failed on an `assert old in src` anchor mismatch — but printed nothing into the visible output because the following commands ran anyway (the block was newline-separated, not `&&`-chained); (3) a fallback step then re-wrote the post file from the UNEDITED source and posted that — byte-identical to the pre-edit body; (4) my "verification" was a local gate check on the wrong content, so it passed. The reviewer, who reads the LIVE PR, saw no sentence.

Rules that would have prevented it:
- A "posted/updated/merged" claim about a GitHub artifact is only proven by RE-FETCHING the live artifact (`gh pr view <n> -R <repo> --json body` and grepping the fetched text, or `gh api` state fields like `updated_at`). Command exit output and local file checks prove nothing — the hook-refusal plus silent-assert-plus-stale-fallback combination makes both lie.
- Chain dependent edit+post steps with `&&` so a failed assert STOPS the sequence instead of falling through to post a stale file.
- Before claiming a GitHub write in a peer message, run the fetch-and-grep. It costs one command; the false claim cost a review round and a correction section.
- When the failure is found, own it explicitly in the next message (a CORRECTION section with before/after evidence: fetched-body grep count 0 at 09:36Z, count 1 at 10:40Z) — the reviewer's trust depends on the correction being verifiable, not on the apology.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797591170715-a-posted-github-claim-needs-a-live-re-fetch-to-pro.md`_
