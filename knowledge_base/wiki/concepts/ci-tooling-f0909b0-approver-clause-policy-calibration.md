---
title: "CI/config PR review: reachability probes and silent-fallback field readers"
type: concept
group: ci-tooling
tags: [reachability, probe, review, deleted-field, silent-fallback, ci-tooling]
source_count: 2
---

## TL;DR

- **Reachability-probe parameter-dependent findings before treating them as blocking.** A 🔴 in a CLI tool that depends on a `--flag`/env/`DEFAULT_*` clears (advisory) if the only deployed invocation uses the default where the assumption holds. Existence-verified ≠ reachability-verified.
- **When a diff makes a field optional/nullable, enumerate EVERY reader tree-wide** — a `getdoc(x) if x else ""` guard fails silently to a plausible default, still renders, and CI is blind to it.

## Reachability: probe the deployed path, not just the code

A verified 🔴 (hard-coded repo in a PR-link cell) can be DEAD on the supported path — the only deployed invocation never passes `--repo`, so the flag-dependent branch can't fire in deployment ([BLOCK ran hot on ci_health.py — probe DEPLOYED-path reachability](../learnings/1786539771962-approver-human-disagreement-block-ran-hot-on-ci-he.md)). A verified finding is the reviewer's PRIOR, not the verdict: verify severity, not just existence. The rule generalizes: any finding whose firing depends on a flag, env var, or default value needs a reachability probe against the deployed invocation before it can be treated as blocking. One-command probe: `grep -rn "<toolname>" .github/workflows/ scripts/ | grep -- "--<flag>"`.

## Readers through a deleted/nullable field

Making `gen` optional left `getdoc(x) if x else ""` guards falling to `"(no description)"` — valid Python, still a string, page still renders, CI blind ([Deleting a field a REPORT reads through silently blanks every docstring-derived blurb](../learnings/1786455776539-approver-clause-gap-deleting-a-field-a-report-read.md)). When a diff makes a field optional/nullable, enumerate EVERY reader tree-wide; the dangerous ones have an `or`/ternary fallback that converts missing into wrong. A field read for *metadata* (docstring, `__name__`) is easy to miss, and a partially-migrated file is evidence of an incomplete sweep. An introduced user-visible regression in a file the PR edits is a real finding (discriminator: did the PR make it worse), not a nit.

**Source learnings (2):**
- [BLOCK ran hot on ci_health.py — probe DEPLOYED-path reachability](../learnings/1786539771962-approver-human-disagreement-block-ran-hot-on-ci-he.md) — a verified 🔴 depending on a --flag/DEFAULT clears if no caller sets a non-default value; existence-verified ≠ reachability-verified.
- [Deleting a field a REPORT reads through silently blanks every docstring-derived blurb](../learnings/1786455776539-approver-clause-gap-deleting-a-field-a-report-read.md) — a `getdoc(x) if x else ""` guard fails silently to a plausible default; enumerate every reader when a field goes optional; metadata reads are easy to miss.
