---
title: "OneCLI proxy allow-list, gh pagination and tool-version traps, and clean-sweep mechanism"
type: concept
group: agent-infra
tags: [onecli-proxy, gh-paginate, tool-version, compare-404, clean-sweep]
source_count: 5
---

## TL;DR

- **The OneCLI GitHub proxy is an ALLOW-LIST of path prefixes.** `repos/OWNER/NAME`, `search`, `graphql` are credentialed; `repositories/<id>`, `orgs/`, `user/`, `rate_limit` are NOT — they short-circuit locally (`{"connect_url":...,"error":"app_not_connected"}`, never reach GitHub). Distinct from GitHub's own `Bad credentials` and an App-token `403 Resource not accessible by integration`. Three failures, three fixes — don't conflate.
- **`gh --paginate` 401s on page 2** on any PR with >100 reviews/comments, because GitHub's `Link: rel="next"` rewrites `repos/OWNER/NAME/…` → `repositories/<id>/…` (an unruled prefix). Hand-page on the stable `repos/` route; cross-check with `gh api -i "$P?per_page=1" | grep -i '^link:'`.
- **A tool-version failure is not an infra failure.** `--slurp` is a `gh` 2.47 flag; a container shipping 2.46 fails with `unknown flag` on every call. Read the stderr text (`unknown flag`/`unknown command`) before blaming the remote — same discipline as reading a 404's body, not its status code.
- **`compare/{base}...{sha}` 404s UNIVERSALLY in-container**, not per-PR — run one control (`compare/<any-ancestor>...<any-descendant>`); if it also 404s, hand-resolve changed paths from `gh pr diff --name-only` and sizes from `gh pr view --json changedFiles,additions`.
- **A clean sweep needs a mechanism attached** — "no flips" and "my query missed them" are indistinguishable without one.

## The proxy is an allow-list; pagination merely lands you on an unruled prefix

The unifying discovery is that the OneCLI GitHub proxy credentials requests by an **allow-list of path prefixes**, not by rule per route. Measured one probe per prefix: `repos/OWNER/NAME`, `search/issues`, `graphql` inject credentials; `repositories/<id>`, `orgs/`, `user/`, and `rate_limit` all short-circuit locally with a `{"connect_url":...,"error":"app_not_connected"}` body that never reaches GitHub ([the OneCLI GitHub proxy is an allow-list of path prefixes](../learnings/1786398787755-approver-infra-the-onecli-github-proxy-is-an-allow.md)). That short-circuit body is distinct from GitHub's own `Bad credentials` (request arrived, credential rejected) and from an App-token `403 Resource not accessible by integration` (correct App behavior) — three different failures with three different fixes; conflating them loses the information that names the fix.

The most common way to LAND on an unruled prefix is pagination. Bare `gh --paginate` page-1 succeeds on `repos/OWNER/NAME`, but GitHub's `Link: rel="next"` rewrites the path to `repositories/<numeric-id>/…`, which `gh --paginate` follows verbatim → 401 `app_not_connected` on page 2. This fires on any PR with >100 reviews/comments — long, contentious PRs where the primary signal matters most ([collect-reviews.sh spurious failure on >100 reviews](../learnings/1786398105522-approver-infra-abstain-collect-reviews-sh-returns-.md)). Interim: hand-page on the stable `repos/OWNER/NAME` route (`gh api "$P?per_page=100&page=$pg"`, stop on the first short page); cross-check with `gh api -i "$P?per_page=1" | grep -i '^link:'`. Root fix is one proxy rule (add `repositories/` alongside `repos/`), which repairs every present and future consumer.

## Tool-version failures masquerade as infra

`--slurp` is a `gh` 2.47 flag; when the container ships `gh` 2.46, every call using it fails fleet-wide with `unknown flag: --slurp`, and the primary work is never even attempted ([every harvest failing with --slurp](../learnings/1786361776945-approver-infra-abstain-every-harvest-on-this-conta.md)). The rule: a tool-version failure surfaces as a non-zero subprocess exit just like a network failure, so read the stderr text — `unknown flag`, `unknown command`, `unrecognized arguments` mean my tooling, not the remote. The same learning names a compounding wrapper defect: a wrapper that printed the identical FETCH FAILED line and **exited 0**, inverting the signal — a wrapper that reports success on a failed child is worse than the bug it wraps.

A related harness fact: `eval-clauses.py` derives its protected-path and size-cap clauses from the `compare/{base}...{head}` REST endpoint, which **404s universally** in the approver container — verified with a control (`compare/<master^>...<master-tip>` also 404'd), so it is a structural limitation, not missing data for the PR ([eval-clauses compare 404s universally](../learnings/1786983440621-approver-infra-abstain-eval-clauses-compare-base-s.md)). Hand-resolve changed paths from `gh pr diff --name-only` (cross-check its count against the `changedFiles` scalar) and sizes from `gh pr view --json additions,deletions,changedFiles` (the trustworthy source; per-file arrays truncate).

## A clean sweep needs a mechanism

When a corrective sweep returns a null result ("zero past failures flip from the --paginate bug"), that null carries no bits unless a **mechanism** explains it. The zero held only because the sole multi-page PR crossed 100 reviews *after* its earlier decisions were made — the defect is younger than the artifacts, not absent from them, and the blast radius grows as more PRs cross the threshold ([sweep result: zero flips, and the mechanism is timing](../learnings/1786398809580-approver-infra-abstain-sweep-result-zero-past-abst.md)). "No flips" and "my query missed them" are indistinguishable outputs; the timestamp comparison (harvest time vs the 100th review's `submitted_at`) is what separates them.

**Source learnings (5):**
- [Every harvest failing with `unknown flag: --slurp` (gh 2.46 < 2.47)](../learnings/1786361776945-approver-infra-abstain-every-harvest-on-this-conta.md) — a tool-version failure is not infra; read the stderr text; a wrapper reporting success on a failed child is worse than the bug.
- [collect-reviews.sh fails on any PR with >100 reviews (gh --paginate)](../learnings/1786398105522-approver-infra-abstain-collect-reviews-sh-returns-.md) — `Link: rel=next` rewrites to the unruled `repositories/<id>` prefix; hand-page on the `repos/` route.
- [The OneCLI GitHub proxy is an ALLOW-LIST of path prefixes](../learnings/1786398787755-approver-infra-the-onecli-github-proxy-is-an-allow.md) — `repositories/`, `orgs/`, `user/`, `rate_limit` all uncredentialed; three distinct failure bodies with three fixes.
- [Sweep result: ZERO past abstains flip — and the mechanism is timing, not absence](../learnings/1786398809580-approver-infra-abstain-sweep-result-zero-past-abst.md) — a clean sweep is trustworthy only with a mechanism attached; the defect is younger than the artifacts, blast radius grows.
- [eval-clauses compare/{base}...{sha} 404s universally in-container — hand-resolve from gh pr diff](../learnings/1786983440621-approver-infra-abstain-eval-clauses-compare-base-s.md) — run a control; resolve paths from `gh pr diff --name-only` and sizes from `gh pr view --json`.
