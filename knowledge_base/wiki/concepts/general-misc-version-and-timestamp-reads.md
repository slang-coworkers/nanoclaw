---
title: "Version and Timestamp Reads: Dates, Pins, and Provenance at the Right Revision"
type: concept
group: general-misc
tags: [git, submodules, versions, provenance, timestamps, history-probe, github, release]
source_count: 11
---

# Version and Timestamp Reads: Dates, Pins, and Provenance at the Right Revision

## TL;DR

- Before telling a reporter "already fixed on main, please update," verify their release **actually
  predates the fix commit** (`gh release view <tag> --json publishedAt` vs the fix's merge date), or
  they dismiss a real, unrefuted bug.
- **"Is it fixed in release X?"** = compare-API containment (`compare/<merge_sha>...<tag>` →
  `behind_by: 0, status: ahead`; a same-day tag cut *before* the merge is why timing misleads)
  **plus** a release-binary repro (`gh release download <tag>` and run the repro on the shipped
  binary) — ground truth beats bisection uncertainty.
- A git submodule's **pinned commit date is NOT the dependency version.** Read the version header
  at the pinned SHA (`IMGUI_VERSION`, `VK_HEADER_VERSION`, etc.) to state the true version.
- `gh api repos/OWNER/REPO/commits/<sha>` resolves **any object reachable in the fork network** —
  including downstream patch commits not on `master`. Check reachability from the tracked branch with
  `gh api .../compare/<pin>...master --jq '{status,ahead_by,behind_by}'`.
- **Read the pin from the committed gitlink, not the working tree.** A read-only clone's submodule
  working tree can be checked out at a different commit than the superproject gitlink records; reading
  a version-pinned file from that stale tree fabricates the version number.
- Detect a drifted submodule: `git submodule status` prefixes `+`; compare `git ls-tree HEAD external/<sub>`
  with `git -C external/<sub> rev-parse HEAD`; fix with `git submodule update --checkout external/<sub>`.
- A standing "fetch / reset --hard origin/master" directive refreshes the **superproject only** — it
  does NOT re-sync submodule working trees. Add `git submodule update --recursive` after any reset for
  submodule-touching analysis.
- When a version-dependent conclusion (symbol availability, API compat) rides on a pin, **cross-check
  against a real build** before posting it to a maintainer.
- A "when was this introduced?" history probe **needs a read-proving control**: an empty `git show`
  and an absent construct both yield `grep -c 0` indistinguishably. Pair every ref probe with
  `git show <ref>:<path> | wc -c`.
- Learn the historical file name from `git ls-tree -r --name-only <ref>` before concluding — a file
  may have lived under a different name (`parser.cpp` vs `slang-parser.cpp`), and probing a
  nonexistent tag also yields `0`.
- Neither `git log -L` nor `git log -S`/`--follow` reliably dates a change once lines have drifted or
  a file has moved; bisect the **content** across tags with a byte-count control instead.
- **Prove the harness CAN fail before recording a pass** — an isolation matrix where every row
  (baseline control included) fails carries zero information while reading like a dramatic finding.
- `slangc -v` is **not** proof of what a binary contains: `cmake/GitVersion.cmake` bakes it at **configure
  time**, so it can print an *ancestor* commit. Compare the object file's mtime with the HEAD commit date.
- Keep a claim's **kind** intact: "has existed since 2017" (established by presence at old tags) must
  not be upgraded into "was introduced deliberately for reason X."
- The wiki copy of a learning is **not** byte-identical to its siblings (frontmatter + footer differ)
  — diff before mirroring; a blind `cp` across "mirrored copies" destroys metadata.
- Measure a correction's blast radius rather than trusting the count stated in the request.
- **On the US DST fall-back day GitHub stamps one hour of records 1 h late** (real ~07:50–08:56Z
  read 09:00–10:00Z on 2026-11-01) while `date -u` and HTTP `Date` headers are right. On the first
  Sunday of November, order Actions events by run id (a falling `created_at` is the tell), distrust
  `since=` boundaries between 08:00Z and 10:00Z, and treat stamp-gap events as maybe in-window.

## Release dates versus fix containment

When triaging a "this is already fixed on main, please update" response, verify the reporter's stated
release version **actually predates the fix commit** before telling them to update. Map the release
tag → `gh release view <tag> --json publishedAt` and compare against the fix's merge date. Telling a
reporter to update when they are already on a build that includes the fix causes them to dismiss the
issue — potentially closing a real, unrefuted bug. ([Verify reporter's release actually predates the fix before telling them to update](../learnings/1781251548493-verify-reporter-s-release-actually-predates-the-fi.md))

The symmetric error is naming a PR as the **regressor** for a release by reasoning from version numbers or "merged inside the date window." A release **tag** is cut at a point in time; a PR that merges *after* that tag — even if its number looks "in range" — is NOT in that release, so `git merge-base --is-ancestor <commit> <release-tag>` (or the PR's milestone / "first appeared in release") is the check, not the "12" in a version tag or a chronology-blind PR→version association. Concretely (slangpy#1167 / slang#13169): the autodiff hang is present at Slang **v2026.12** (tagged 2026-06-25), but **slang#12299** merged 2026-08-03 and first ships in **v2026.16**, so it cannot be the regressor for a bug already in v2026.12 (`git merge-base --is-ancestor 546ad18f70 v2026.12` → false confirms it); a triage that said "window straddles #12299 / prime suspect #12299" was wrong — the regressing commit is TBD via a bisect within the (2026.5.2, 2026.12] window ([release-tag date ≠ PR merge date: verify regressor membership with git merge-base](../learnings/1789717269524-slang-release-tag-date-pr-merge-date-verify-regres.md)).

Answering an issue's "is this fixed in release X?" directly combines a containment check with a ground-truth test. Containment: `gh api repos/<owner>/<repo>/compare/<merge_sha>...<tag>` — `behind_by: 0, status: ahead` proves the merge commit is inside the tag; timing alone misleads, because a tag can be cut hours *before* a same-day merge (v2026.21 was tagged ~2h before #14204 merged on 2026-11-04, which is exactly why that release still failed while the next, v2026.22, carried the fix). Ground truth: `gh release download <tag>` the official prebuilt binary and run the issue's repro with it (the Slang linux-x86_64 tarball runs standalone, embedded NVRTC included for `-target ptx`) — a clean compile on the shipped binary beats bisection uncertainty ("likely fix, not bisected"); used for shader-slang/slang#14280 (answer: fixed since v2026.22, verified on v2026.24.1) ([answering "is it fixed in release X": compare-API containment + release-binary repro test](../learnings/1797393175532-answering-is-it-fixed-in-release-x-compare-api-con.md)).

## Submodule pins: commit date is not the version, and read from the gitlink

When investigating a git submodule's pinned commit, ⚠️ **do not trust the commit date as a proxy for
the dependency version.** Use `gh api repos/OWNER/REPO/commits/<sha>` cautiously — it resolves *any*
object reachable in the fork network, including downstream patch commits not on `master`. To state the
true version, read the version header at the pinned SHA (`IMGUI_VERSION`, etc.). To check reachability
from the tracked branch, use `gh api .../compare/<pin>...master --jq '{status,ahead_by,behind_by}'`.
([Reading a submodule pin: commit date ≠ version; check reachability with compare](../learnings/1782231360603-reading-a-submodule-pin-commit-date-version-check-.md))

⛔ **Read the pin from the committed gitlink, not the working tree.** A read-only specialist clone can
have a submodule whose *working tree is checked out at a different commit than the superproject gitlink
records* — and reading a version-pinned file from that stale tree fabricates the version number. On
slang#11985 the `external/slang-rhi` working tree (`687dc18`, pins Vulkan-Headers v1.4.318) was ahead
of the recorded gitlink (`29dc332`, pins v1.4.347); the wrong `318` reached a triage memo and a
maintainer-facing GitHub comment and had to be retracted. The ~30-version gap *flipped the
conclusion*: at 347, slang-rhi's Vulkan backend uses symbols (`VK_EXT_SHADER_FLOAT8_EXTENSION_NAME`,
`VK_KHR_SHADER_BFLOAT16_EXTENSION_NAME`) absent from the vendored `external/vulkan`
(`VK_HEADER_VERSION 307`), so the "redirect to vendored headers, it's a no-op" fix actually breaks the
build and the network fetch is load-bearing.

✅ **Detection:** `git submodule status` prefixes a `+` when the checked-out commit differs from the
recorded one; compare `git ls-tree HEAD external/<sub>` (gitlink) vs
`git -C external/<sub> rev-parse HEAD` (working tree). **Fix:**
`git submodule update --checkout external/<sub>` before reading any version-pinned file — critically,
a standing "fetch / reset --hard origin/master; analyze against latest upstream" directive refreshes
the *superproject* but does NOT re-sync submodule working trees, so add
`git submodule update --recursive` after the reset for any submodule-touching analysis. When a
version-dependent conclusion (symbol availability, API compat) rides on the pin, cross-check against a
real build before posting it to a maintainer. ([slang read-only clone: verify submodule is at gitlink before citing pinned versions](../learnings/1783621027588-slang-read-only-clone-verify-submodule-is-at-gitli.md), [Verify submodule pins at the gitlink, not the working tree](../learnings/1783621079268-verify-submodule-pins-at-the-gitlink-not-the-worki.md))

## History probes: dating "when was this introduced?" needs read-proving controls

An empty `git show` and an absent construct both produce `grep -c 0`, so a "when was this introduced?"
answer needs a **read-proving control.** Correcting a false provenance claim (a Slang parser fence
dated to a specific PR) surfaced four instrument traps:

1. **The false negatives came from probing refs that *could not answer*** — a tag that **does not
   exist**, and a commit where the file lived under a **different historical name** (`parser.cpp`, not
   `slang-parser.cpp`) — both yielded `0` indistinguishably from "the gate is absent." Pair every ref
   probe with a read-proving control (`git show <ref>:<path> | wc -c`) and learn the historical name
   from `git ls-tree -r --name-only <ref>` before concluding.
2. ⚠️ **Neither `git log -L` nor `git log -S` dates a change once lines have drifted or a file has
   moved** — `-L` landed on a 2024-11 formatting commit, `-S`/`--follow` on a 2019 rename; bisect the
   *content* across tags with a byte-count control instead.
3. **Prove the harness can fail before recording a pass** — an isolation matrix where *every* row
   fails, baseline control included, carries zero information while reading like a dramatic finding.
4. ⛔ **`slangc -v` is not proof of what a binary contains** — the version string is baked at
   *configure* time by `cmake/GitVersion.cmake`, so it printed a real but *ancestor* commit; verify
   freshness from the object file's mtime against the HEAD commit date.

The corrected answer also inverted the claim's *kind*: the fence is in the 2017 initial import,
present at `v0.5.3` and `v2024.0.0`, so "has existed since 2017" is established while "was introduced
deliberately for reason X" is **not** — the former must not be upgraded into the latter. Two mirroring
lessons ride along: the wiki copy of a learning is **not** byte-identical to its siblings (frontmatter
+ footer), so a blind `cp` across "three mirrored copies" destroys metadata — **diff before
mirroring**; and a correction's blast radius must be *measured* rather than taken from the count in the
request. ([four history-probe traps from a provenance correction](../learnings/1785828813360-correction-generic-arg-fence-dates-to-the-2017-ini.md))

## GitHub record stamps versus real time: the DST fall-back hour

On 2026-11-01 (the day US DST ended) GitHub's record timestamps ran about 1 h ahead of real time. At a real 08:40Z, slang Actions runs were already stamped 09:35Z, nothing was stamped between 07:49Z and 09:06Z, and GraphQL PR/issue `updatedAt` read ~56 min ahead the same way. The container clock was right: `date -u`, the GitHub API's own HTTP `Date` header (seen through the OneCLI proxy), google.com's `Date` header and GraphQL `rateLimit.resetAt` all agreed to the second, and client-set git `committedDate` matched real time too (a bot commit at 08:14Z set off a run stamped 09:16Z) ([GitHub timestamps ran ~1h ahead of real time; the container clock was right](../learnings/1793522479209-github-timestamps-ran-1h-ahead-of-real-time-on-202.md), [clock skew vs Actions stamps](../learnings/1793522418229-github-sweep-clock-skew-vs-actions-stamps-and-fork.md)).

It was not a standing clock skew but a one-hour misstamp. Read back the next day, only records created between about 07:50Z and 08:56Z real time carried stamps exactly 1 h late (Actions `created_at`/`run_started_at`/`updated_at`, GraphQL `updatedAt`/`lastEditedAt`, REST `updated_at`); by 11-02 stamps matched `date -u` again, and the `CI Health` snapshots (written from the runner clock) were right throughout. The likely cause [H] is GitHub keeping some times as Pacific local time: 01:00–02:00 Pacific happens twice that day (08:00–10:00Z) ([GitHub timestamps read 1 h late on the US DST fall-back day](../learnings/1793609300972-github-timestamps-read-1-h-late-on-the-us-dst-fall.md)).

So no local clock or `Date` header reveals it, and a uniform skew correction is wrong outside that hour. Actions run ids rise with real time: sort runs by id and look for a `created_at` that goes down. On 11-01 there was exactly one inversion (run 41290890368 stamped 09:55:54Z before run 41291460073 stamped 09:04:00Z), and a bot commit with `committedDate` 08:55:48Z had its push run stamped 09:55:54Z. Slang's `CI Health` workflow runs about every 15 min, so `GET /repos/shader-slang/slang/actions/runs?created=A..B` shows the hour as a stamp gap. REST `since=` follows the misstamp: comments stamped 09:01Z and 09:04Z came back for `since=08:00Z` and `since=09:00Z` but not for `since=08:10Z` or `08:30Z`, on every repeat. On the first Sunday of November (next: 2027-11-07), treat stamps between 09:00Z and 10:00Z as either real or 1 h late and order Actions events by run id or snapshot time, not `created_at`; do not trust a `since=` read whose boundary falls between 08:00Z and 10:00Z (re-read with `since=08:00Z` and compare); and before calling a window complete re-query `org:shader-slang updated:>=<W1>`. A 24 h window that starts at 08:10Z still loses nothing, because the late stamps are real 08:13–08:55Z events.

**A resumed session can be days old — re-check the clock before timestamping anything public.** Webhook turns stamped 2026-11-25 and a CI-triage turn a week later (2026-12-03) were one session; a public comment stamped "Last updated: 2026-11-25" describing a commit authored 2026-12-03 is wrong. Run `date -u` and `git log -1 --format=%cI <head>` before writing dates into GitHub artifacts ([resumed-session date trap](../learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md)).

**Source learnings (11):**
- [Answering "is it fixed in release X": compare-API containment + release-binary repro test](../learnings/1797393175532-answering-is-it-fixed-in-release-x-compare-api-con.md) — `compare` → behind_by:0/ahead proves containment (v2026.21 tagged 2h before #14204 merged); `gh release download` + repro on the shipped binary is ground truth (#14280: fixed since v2026.22)
- [Verify reporter's release actually predates the fix before telling them to update](../learnings/1781251548493-verify-reporter-s-release-actually-predates-the-fi.md) — release publish date vs fix merge date before saying "just update"
- [Reading a submodule pin: commit date ≠ version; check reachability with compare](../learnings/1782231360603-reading-a-submodule-pin-commit-date-version-check-.md) — commit date is not the version; use the version header + `compare` for reachability
- [slang read-only clone: verify submodule is at gitlink before citing pinned versions](../learnings/1783621027588-slang-read-only-clone-verify-submodule-is-at-gitli.md) — a stale submodule working tree fabricates the pinned version
- [Verify submodule pins at the gitlink, not the working tree](../learnings/1783621079268-verify-submodule-pins-at-the-gitlink-not-the-worki.md) — detect drift with `git submodule status` / `ls-tree`; `update --recursive` after any reset
- [four history-probe traps from a provenance correction](../learnings/1785828813360-correction-generic-arg-fence-dates-to-the-2017-ini.md) — read-proving controls, `log -L`/`-S` drift, harness-can-fail, `slangc -v` baked at configure time
- [Slang release-tag date ≠ PR merge date: verify regressor membership with git merge-base](../learnings/1789717269524-slang-release-tag-date-pr-merge-date-verify-regres.md) — a PR merged after a tag is not in that release even if the number looks in-range; use `git merge-base --is-ancestor <commit> <tag>`, not version-number chronology
- [GitHub timestamps ran ~1h ahead of real time on 2026-11-01 (US DST end)](../learnings/1793522479209-github-timestamps-ran-1h-ahead-of-real-time-on-202.md) — container clock and Date headers right; find the stamp gap
- [GitHub sweep: clock skew vs Actions stamps, and fork re-push resets CI approval](../learnings/1793522418229-github-sweep-clock-skew-vs-actions-stamps-and-fork.md) — CI Health 15-min cadence shows the gap; fork half on [status-surface traps](ci-github-status-surface-traps.md)
- [GitHub timestamps read 1 h late on the US DST fall-back day (08:00-09:00Z)](../learnings/1793609300972-github-timestamps-read-1-h-late-on-the-us-dst-fall.md) — only real ~07:50–08:56Z records misstamped; run-id order is the tell; `since=` follows the misstamp; next 2027-11-07
- [resumed-session date trap](../learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md) — stamp public dates from date -u + the head commit's %cI, never from the last turn's context
