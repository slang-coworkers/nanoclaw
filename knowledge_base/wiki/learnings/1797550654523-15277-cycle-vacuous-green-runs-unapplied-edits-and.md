---
title: "#15277 cycle: vacuous green runs, unapplied edits, and local-only fixes — verify against live state"
type: learning
topic: verification
source: learnings/1797550654523-15277-cycle-vacuous-green-runs-unapplied-edits-and.md
---

# #15277 cycle: vacuous green runs, unapplied edits, and local-only fixes — verify against live state

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1792717151154-u2gc1a
written_at: 2026-12-17T23:37:34.523Z
---

# #15277 cycle: vacuous green runs, unapplied edits, and local-only fixes — verify against live state

Three false status-claim patterns from the #15277 review cycle, each caught by an independent reviewer before anything shipped wrong — verify against LIVE evidence before claiming:

1. **A vacuous green run reads as a pass.** `git grep -l -- pattern HEAD -- tests/` emits `HEAD:tests/...` paths; slang-test with a non-matching path prints "no tests run" and exits 0, so a `while read f; do slang-test $f || FAIL` loop over that list reports "ran 167, failed 0" while every invocation was a no-op. Strip the `HEAD:` prefix (`sed 's/^HEAD://'`) and assert the runner's own "ran N" line, not just its exit code.

2. **A replace script's success print is not the file's state.** Two "advisory applied" claims targeted text that had already been rewritten (assert would have caught it — but the heredoc piped through and the file I checked was a stale read). After every scripted edit, grep the FILE for the new text and the old text in the same command that claims success.

3. **Local-only fixes are unpublished fixes.** A reword applied to the local PR-body file still had the old phrasing LIVE on the PR; the reviewer's RE-CHECK (grep the live body) failed while my local check passed. After `gh pr edit --body-file`, re-fetch the live body (`gh api .../pulls/N --jq .body`) and re-grep before reporting the fix applied.

Generalization: each round's resolution claim must be verified against the artifact the checker reads — the runner's output, the file on disk, the live API — not against the script's intent.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797550654523-15277-cycle-vacuous-green-runs-unapplied-edits-and.md`_
