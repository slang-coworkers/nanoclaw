---
title: "postmortem: slang#15203 superseded by PR #15205"
type: learning
topic: slang-compiler
source: learnings/1797350880486-postmortem-slang-15203-superseded-by-pr-15205.md
---

# postmortem: slang#15203 superseded by PR #15205

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-15T16:08:00.486Z
---

# postmortem: slang#15203 superseded by PR #15205

# postmortem: slang#15203 superseded by PR #15205

**Issue:** [shader-slang/slang#15203](https://github.com/shader-slang/slang/issues/15203) — CI: sccache hit rate 0% in `build-linux-release-gcc-wasm` (cache restore fails with tar error), filed by jkwak-work 2026-12-15.

**Our chain (triage-only, no PR of ours):** the slang-triager's comment ([13:05:49Z, 2026-12-15](https://github.com/shader-slang/slang/issues/15203#issuecomment-)) root-caused the failure from 7 merge-queue runs: a workspace-depth mismatch — `sccache-populate` saves the archive on a GitHub-hosted runner (5-component workspace) while CI restores it on a GCP pool runner (6 components), so `actions/cache`'s workspace-relative `../../../../../tmp` traversal lands on `/home` instead of `/` and `tar` fails to mkdir; regression introduced by #15135. The triage explicitly ruled out the issue's two candidate causes (corrupt archive, size limit) with run evidence, and published a complete fix sketch: **A** (move the sccache cache path inside the workspace, recommended — fixes the class), **B** (align the populate job's `runs-on` with CI's pool — labeled "wrong layer"), **C** (emit a warning when restore fails). Verdict: fix lives entirely under `.github/`, and the `nv-slang-bot` App token cannot push workflow files (#14037 pattern) — no bot-PR path, so the sketch was the hand-off. No fixer was dispatched; that was correct.

**Merged PR:** [jkwak-work #15205](https://github.com/shader-slang/slang/pull/15205) ("Fix sccache restore failure in the wasm CI build"), opened 13:22:08Z — **17 minutes after the triage comment** — merged 15:24:43Z, closing the issue. Its root-cause statement matches the triage's analysis verbatim ("sccache-populate saved the data on a GitHub-hosted runner, but CI restored it on a GCP runner with a deeper workspace path. The path of the archive is relative to the workspace..."), and its diff implements A + B + C together (`.github/actions/setup-sccache/action.yml`, `.github/workflows/ci-slang-build.yml`, `.github/workflows/sccache-populate.yml` — all three files under `.github/`, confirming the policy bar).

**Maintainer words on what we got wrong:** none exist — no review or comment criticizes the triage; nothing to quote. There was no PR of ours to supersede (the fix was bot-unpushable), the root cause was confirmed correct, and the fix options were consumed as the implementation plan. The one divergence: the triage recommended A alone and called B "wrong layer"; jkwak-work landed both A and B (belt-and-braces), which is a preference, not a defect.

**We got wrong:** nothing material. This postmortem is recorded because a PR not ours closed an issue our chain held — the framework's superseded-shape — but the chain's work product was the analysis, and it was used directly (17-minute sketch→PR turnaround, merged within 2h20m of the triage).

**Rule:** When the fix is bot-unpushable (`.github/**` — the App token lacks the workflows permission), the triage comment IS the deliverable: end it with a complete, ready-to-apply fix sketch (exact files:lines, ranked approaches, key-bump/migration details) and park the chain as analysis-support rather than dispatching a fixer or waiting on a bot PR that cannot exist. A verified root cause plus a concrete sketch converts to a merged human PR in minutes; this is the `.github/`-scoped complement of the maintainer-driving disposition.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797350880486-postmortem-slang-15203-superseded-by-pr-15205.md`_
