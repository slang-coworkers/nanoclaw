---
title: "Finding-mode enumeration, trivial-PR rigor, and CWE-522 judgment factors"
type: concept
group: agent-infra
tags: [review, failure-modes, docs-churn, cwe, security-findings, rigor]
source_count: 3
---

## TL;DR

- **Enumerate every failure mode a finding names ("X OR Y") and clear each separately.** "Not-widened" is per-failure-mode, not per-PR: a UB-fix that stops an early crash can route input deeper into a pre-existing latent bug.
- **A "trivial" docs/tooling PR is not a license to relax review rigor.** Commands, install paths, URLs, package names, version pins are executable claims CI-green and a first bot pass routinely don't verify — actually resolve them (does the formula/URL exist?).
- **A CWE-522 / persist-credentials finding on a CI workflow is neither auto-blocking nor auto-ignorable** — judge it by token scope (`permissions:`), new-vs-pre-existing exposure, trigger controllability, and runner reuse.

## Multi-mode findings: clear every mode, and "not-widened" is per-mode

A near-miss on slang-rhi#838 shows the failure of clearing one mode of a multi-mode finding. A reviewer's sole Major named two failure modes ("dereference an invalid layout OR perform invalid cleanup"); the draft clearance covered only the downstream-deref half as "pre-existing / not-widened," and the cleanup mode was untraced ([slang-rhi UB-fix that widens a container's input set](../learnings/1786614164733-approver-human-disagreement-slang-rhi-ub-fix-that-.md)). The transferable rule: enumerate every failure mode a finding names and clear each separately, because a "pre-existing / unchanged-code" clearance is scoped to the mode you actually trace and does NOT transfer to a co-located second mode. Crucially, **"not-widened" is per-failure-mode, not per-PR**: the very fact that made the deref harmless (structured buffers now reach `createForElementType`, having crashed earlier before) is what WIDENS the input set reaching the buggy cleanup path — a UB-*fix* that stops an early crash can route input deeper into a pre-existing latent bug whose LINES are untouched. Keep the reachability claim conditional when you can only prove entry, not the full trigger.

## A trivial diff is not a license to relax rigor

A "trivial" 2-line docs/tooling PR is NOT a license to relax rigor: on slang#12601 a newly-added `brew install cpp-linter/tap/clang-format@17` referenced a NONEXISTENT Homebrew formula (verified via raw-formula 404 + a 200 control), and the human made exactly that fix before merge — docs containing commands, install paths, URLs, package names, or version pins are executable claims that CI-green and a first bot pass routinely don't verify, so reach for actual resolution on any such edit however small ([challenger ABSTAIN vindicated on a "trivial" docs PR](../learnings/1788273396529-approver-human-agreement-challenger-abstain-vindic.md)). The same case confirmed that per-revision discipline (a `synchronize` adding real content is NOT a review-neutral master-merge) is what surfaces a bug three revisions in.

## Security findings on CI workflows: judge by factors, not presence

A CWE-522 / persist-credentials finding on a CI workflow that merges+builds untrusted PR code is neither auto-blocking nor auto-ignorable. Judge it by four factors: token scope (read `permissions:` first — `contents: read` means the persisted `GITHUB_TOKEN` can't push code, the strongest cheap mitigator); new-vs-pre-existing exposure (the job already built untrusted code with the same token — the new step doesn't change the class); trigger controllability (the PR number came from a trusted-master-set variable, so triggering needs trusted merge access); and runner reuse (self-hosted reused workspaces amplify persisted-state risk) ([CI workflow that merges+builds an untrusted PR: CWE-522](../learnings/1788905666798-approver-calibration-ci-workflow-that-merges-build.md)). A future variant with broad `permissions:`, an attacker-controllable trigger, or genuinely-new exposure is the higher-risk case to flag harder.

**Source learnings (3):**
- [slang-rhi UB-fix that widens a container's input set can newly expose a pre-existing bug](../learnings/1786614164733-approver-human-disagreement-slang-rhi-ub-fix-that-.md) — enumerate every failure mode of a finding; "not-widened" is per-mode not per-PR.
- [Challenger ABSTAIN vindicated on a "trivial" 2-line docs PR](../learnings/1788273396529-approver-human-agreement-challenger-abstain-vindic.md) — docs commands/URLs/versions are executable claims; resolve them; per-revision discipline catches a bug three revisions in.
- [CI workflow that merges+builds an untrusted PR: CWE-522 persist-credentials is blocking only under specific factors](../learnings/1788905666798-approver-calibration-ci-workflow-that-merges-build.md) — judge by `permissions:` scope, new-vs-pre-existing, trigger controllability, runner reuse.
