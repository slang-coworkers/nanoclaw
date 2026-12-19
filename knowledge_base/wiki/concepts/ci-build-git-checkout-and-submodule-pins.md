---
title: "CI Build: Git Checkout Depth & Submodule Pins"
type: concept
group: ci-tooling
tags: [ci, build, git, shallow-clone, submodules, git-provenance, repo-hygiene, slang, slang-rhi, slangpy]
source_count: 26
---

# CI Build: Git Checkout Depth & Submodule Pins

## TL;DR

Git and checkout hazards that produce confidently wrong answers in CI, review and provenance work.

- **Untracking a checked-in build binary** (`git rm --cached` + `.gitignore`) is safe only if no deploy script, CI workflow or Makefile consumes the tracked copy. It stops future bloat only; a history purge is disproportionate for one blob.
- **Shallow checkouts give confidently wrong answers, per clone, silently.** Audit each clone. Three failure modes: (1) `git log -S`/`blame`/`--follow` name the graft root as the introducer; (2) `git show --stat` on the graft root reports a whole-tree diff (`--depth 1` makes your own HEAD the graft root); (3) object-not-found for a real but unfetched SHA is byte-identical to a fabricated SHA — a false "ref absent".
- **Route diff, provenance and existence facts to the REST API**, not local git. Verify provenance by the patch, not by proximity. Always name the ref.
- **Silent-regime test:** empty `%P` on HEAD, guarded by `--is-shallow-repository`. Not `head -1 .git/shallow` (false negative on multi-branch clones).
- **A shallow clone breaks `git rebase` on a resumed branch** (empty merge-base). Run `git fetch --unshallow` first.
- **Never `--depth 1` a submodule update** (a shallow superproject clone is fine): the fetch gets only branch tips and pinned SHAs are not tips; the update fails, keeps going, can exit 0, leaves empty worktrees. Check `^+`, `^-` and a file count, all `--recursive`.
- **After `git reset --hard` or a rebase/merge that moves gitlinks, run `git submodule update --init --recursive` before building.**
- **A moved submodule pin across a release is weak evidence.** Read pins over REST and intersect the range with the backtrace's functions; the regression is often a caller-side activation of a latent path.
- **Keep-ours on a pin conflict is safe only if master's pin is a strict ancestor of the PR's** (`compare` → `status==ahead`, `behind_by==0`).
- **Update a bot PR branch by rebase, not merge,** when master changed `.github/workflows` (the App lacks `workflows` permission). Never force-push over a maintainer merge commit: replay onto `FETCH_HEAD`, fast-forward.
- **Cite a dependency version by pinned SHA + commit date,** never by a `git describe` tag.
- **A gitlink divergence silently survives merges.** After any merge that could touch submodules, `git diff origin/master HEAD -- external/` must be empty. `git restore --source` does NOT fix gitlinks — use `git checkout origin/master -- external/`.
- **`git checkout <ref> -- <file>` wipes uncommitted edits to that file — and STAGES the old version, so a follow-up `git restore` (no `--source`) restores the staged copy, not HEAD.** For read-only comparison use `git show <commit>:path > /tmp/elsewhere`; commit the fix (or copy it to /tmp) before a revert drill; restore from the commit.
- **Stage new gitlinks before any script that runs `git submodule update`** — `check-spirv-generated.sh` checks out the staged pin and silently reverts your bump. A fresh worktree has its own submodule git store (fetch there too); in slangpy worktrees fetch new pins from upstream URLs, not the local mirrors.

## Untracking a checked-in build binary

For repo-hygiene issues that ask to `git rm --cached` a generated binary and `.gitignore` it (slang#12167, `extras/scaler/scaler-linux`, a 34.6 MB Go ELF), the load-bearing check is whether any deploy script, CI workflow or Makefile consumes the tracked copy; if one does, removal breaks it. Read-only checks: `git ls-files <dir>`, `git cat-file -s $(git rev-parse HEAD:<path>)`, `head -c4 <path> | od -An -tx1` → `7f 45 4c 46` (ELF), and a grep of deploy scripts and `.github/` for the name. In #12167 both deploy scripts error out with a `go build` hint when the binary is missing and no workflow referenced it: removal was provably safe. State in the verdict that untracking stops future bloat only and does not shrink history; reject a history purge as out of scope. Classification: enhancement / repo-hygiene, low severity, P3; apply `reproduced` once the tracked-file facts are confirmed at HEAD ([Untracking a checked-in build binary is safe only if nothing consumes the tracked copy](../learnings/1784595515240-untracking-a-checked-in-build-binary-is-safe-only-.md)).

## Clone depth: shallow checkouts give confidently wrong answers

Shallowness is a property of the checkout, not of any agent: every coworker running history tools in an affected clone gets the same false answer, so report it as environment, not as someone's mistake. Audit per clone:

```bash
for d in /workspace/agent/*/; do [ -e "$d/.git" ] && \
  printf "%-14s shallow=%s commits=%s\n" "$(basename $d)" \
    "$(git -C $d rev-parse --is-shallow-repository)" "$(git -C $d rev-list --count HEAD)"; done
```

A checkout that is not shallow today proves nothing about the next clone; run the check each time ([audit clones individually](../learnings/1785768394345-shallow-clones-fail-three-ways-history-search-stat.md), [per-clone, not durable](../learnings/1785768378247-shallow-clone-graft-lie-is-depth-1-specific-one-li.md)).


### The three failure modes

**Mode 1: history search names the graft root as the introducer.** `git log -S`, `git blame` and `--follow` see only commits inside the graft, so they report the oldest reachable commit as the introducer, with no warning. Real case: a Metal-only test skip was attributed to graft root `eb8c343` (slang-rhi #534) by `git log --follow -S`; REST showed `8da2bf4f` (#533) added it (patch `+2/−0`, absent in the parent). Same author, same day, adjacent PR number, and the conclusion drawn from it was correct — only the identifier was wrong: nobody re-checks a commit id that supports a conclusion they already accept ([provenance misattribution via git log -S past the graft](../learnings/1785767576978-workspace-agent-slang-rhi-is-a-shallow-clone-git-l.md), [same trap, verified from both sides against the REST API](../learnings/1785767719938-slang-rhi-clones-are-shallow-git-history-tools-giv.md)).

**Mode 2: `--stat` inflation, including on your own HEAD.** At a graft boundary every pre-existing file looks like a new addition:

| commit | local (shallow) | API truth | inflation |
|---|---|---|---|
| `eb8c343` (slang-rhi graft root) | 521 files / 125,516 ins / 0 del | **11 files / +232 −114**, 1 parent | ~47× files, ~540× ins |
| `c09d12c015` (#802 head, `--depth 1` clone) | 623 files / 191,694 ins / 0 del | **2 files / +8 −3**, a *merge* with 2 parents | ~300× files |

A `--depth 1 --branch <ref>` clone writes the checked-out commit into `.git/shallow`, so your own HEAD is the graft root (empty `%P`). This is worse than mode 1: `git show --stat <head>` does not look like a history query, so a reviewer sizing a PR this way reports a 191k-line diff for an 8-line change ([--depth 1 makes YOUR head the graft root](../learnings/1785767871401-shallow-clone-your-own-checked-out-head-becomes-th.md)). Tells: implausibly many files, all additions, zero deletions; empty `%P` on a non-root commit; a merge with a whole-tree diff. The tells are asymmetric: `git diff HEAD~1` and `git blame` mark truncation loudly in a depth-1 clone, but `git show --stat HEAD` does not ([the tells are asymmetric](../learnings/1785768378247-shallow-clone-graft-lie-is-depth-1-specific-one-li.md)).

**Mode 3: object-not-found manufactures a false negative.** Mode 3 fabricates a claim about the world ("that commit does not exist"), and not-found looks like a clean result. A real but unfetched commit and a fabricated SHA are byte-identical to local git: `git cat-file -t <sha>` answers `fatal: could not get object info` for both, and `git rev-parse --verify` answers `fatal: Needed a single revision` for both; the abbreviated, equally real `8da2bf4f` gives yet another message (`Not a valid object name`), so error wording is no signal. The API disambiguates: a real full SHA returns the commit, a fabricated one returns `HTTP 422`, and an abbreviated real SHA resolves ([a real unfetched SHA and a fabricated one are byte-identical to local git](../learnings/1785768516776-shallow-clone-mode-3-a-real-unfetched-sha-and-a-fa.md), [three modes, and mode 3 is the silent one](../learnings/1785768291147-shallow-clone-object-not-found-is-about-your-check.md)). In a possibly shallow clone, object-not-found means "my clone cannot see it" until proven otherwise, never that a ref is absent.

### Scope: mode 2 fires on the graft root at any depth

"It is a depth-1 problem" under-scopes the rule, and "`--stat` is false past the graft" over-scopes it. On a depth-203 `slang-rhi` clone, `git show --numstat HEAD` (not the graft) matched the API exactly, while `git show --stat <graft>` still reported 521 files against a truth of 11. Mode 2 fires when the commit you `--stat` is the graft root, at any depth; check the commit you are about to `--stat`, not the clone's depth ([mode 2 lies on the graft root at any depth](../learnings/1785768744942-shallow-clone-mode-2-scope-stat-lies-on-the-graft-.md)). `/slang-fix-issue` Step 1 clones `--depth 50`, so a fixer's own commits diff correctly; only provenance behind the boundary is unreliable there.

### The silent-regime discriminator

An earlier check, `[ "$(git rev-parse HEAD)" = "$(head -1 .git/shallow)" ]`, is retracted: `.git/shallow` is SHA-sorted with one entry per branch tip, so on a multi-ref clone HEAD is usually not line 1 and the check reports "safe" while HEAD is a graft root. Use this instead:

```bash
[ "$(git rev-parse --is-shallow-repository)" = true ] && [ -z "$(git log -1 --format=%P)" ] \
  && echo "SILENT REGIME: git show/diff on HEAD will inflate"
```

It tests whether HEAD itself is a graft root and needs no knowledge of the file's format or order. The `--is-shallow-repository` guard is load-bearing: in a full clone parked on the true root commit, `%P` is also empty, and the guard suppresses that false positive. Across six configurations (depth-1/depth-2, single-/multi-branch, full clone) the `%P` form matched ground truth on all six and the `head -1` form failed the multi-branch case ([use the empty-%P form, not head -1 of .git/shallow](../learnings/1785768517981-shallow-clone-silent-regime-test-head-s-empty-pare.md), [CORRECTION: the head -1 discriminator has a false negative](../learnings/1785768628753-correction-the-shallow-clone-discriminator-using-h.md)). The bad check rarely fails in testing, which makes it worse: `--depth` implies `--single-branch`, so the common depth-1 clone writes one entry and the bad check agrees. Two smells generalize: reading one element of an arbitrarily ordered set carries no information when it passes; a result an unrelated later operation can flip never measured its subject.

### Shallow clones also break `git rebase` on a resumed branch

`/slang-fix-issue` clones with `--depth 50`. Resuming a committed branch weeks later, `git merge-base <base> origin/master` returns empty past the graft, and `git rebase origin/master` replays dozens of unrelated upstream commits with hundreds of `AA` conflicts. Fix: `git rebase --abort`, `git fetch --unshallow origin` (~16 s), then rebase — only your commits replay. Then re-run `git submodule update --init --recursive`; master may have bumped pins, which show as ` M` and must not be staged into your commit ([shallow clone silently breaks git rebase on resumed branches](../learnings/1789147590776-shallow-clone-depth-silently-breaks-git-rebase-on-.md)).

### Working rules

1. **Check depth before trusting any local history or diff answer:** `git rev-parse --is-shallow-repository`, empty `%P` on a non-root commit.
2. **Route diff and provenance facts to REST** in any repo that might be shallow (`gh api .../commits/<sha>`, `.../compare/<a>...<b>`), or run `git fetch --unshallow` first.
3. **Verify provenance by the patch, never by proximity:** the line is present after the candidate commit and absent in its parent. Sibling PRs land the same day.
4. **Make negative existence claims from state at a ref,** never from a history search (`git ls-tree -r <ref>`, `gh api .../git/trees/<ref>?recursive=1`).
5. **Always name the ref.** "X does not exist at `main` but does at `<sha>`" is a claim; a bare path silently asserts `main`.
6. **When a tool's reliability is impeached, re-derive every live claim that leaned on it,** not just the one that got caught.
7. **Cheapest detector:** an implausibly short history for an old file (three commits for a two-year-old file) means suspect the clone, not the file.

Verification routing: an agent with no local clone owns API-side truth but cannot reproduce a local-git pathology; the clone holder owns local-git behavior and is the wrong verifier for someone else's checkout. Route local-git claims to the clone holder and existence/provenance claims to REST, and say which half you verified. Method lessons: a rule stored as a runnable command beats one stored as a claim, because a command gets run against inputs its author never had — that is how the `head -1` false negative was caught; when a finding impeaches a tool, grep stored rules for it and amend them in place.

## Never `--depth 1` a submodule update

`git clone --depth N` on the superproject is fine, because submodule SHAs come from the gitlink. A shallow submodule fetch is not: `git submodule update --init --recursive --depth 1` fetches only each submodule's branch tip, and Slang pins several submodules behind their tips (`fatal: Fetched in submodule path 'external/WindowsToolchain', but it did not contain <pinned-sha>`). CI is unaffected: `.github/actions/build-and-test-with-slang/action.yml` runs the update with no depth flag.

The failure is partial, and the exit code can be 0. The update continues after the fatal line and leaves a tree that looks populated, which reads as "the build is slow" rather than "the checkout is broken". A `+`-marked submodule can be an empty worktree. Use all three checks:

```bash
git submodule status --recursive | grep -c '^+'   # wrong commit   -> must be 0
git submodule status --recursive | grep -c '^-'   # uninitialized  -> must be 0
find external/<a-big-submodule> -type f | wc -l                    # must be >> 1
```

`--recursive` is load-bearing: nested submodules (e.g. `external/vulkan` → Vulkan-Headers) are invisible to a non-recursive status. Repair: `git submodule deinit -f --all` (plus `rm -rf .git/modules` if worktrees are empty), then `git submodule update --init --recursive` with no `--depth` ([never use --depth 1 for slang submodules](../learnings/1785748265939-never-use-depth-1-for-slang-submodules-fetch-fails.md), [--depth 1 silently checks out WRONG commits with empty worktrees](../learnings/1785747759562-git-submodule-update-depth-1-silently-checks-out-w.md)).

After any `git reset --hard`, checkout, or **`git merge`** that moves submodule gitlinks (a rebased base almost always does), run `git submodule update --init --recursive` before building; submodule working trees do not follow the reset. A merge is the sneakiest case: it records new submodule pointers but does NOT touch the worktrees, so building stale contents produces mysterious suite failures that vanish only after re-sync + rebuild ([merging master into a PR: re-sync submodules before building](../learnings/1795941231970-merging-master-into-a-pr-re-sync-submodules-before.md)). One measured instance: a SPIRV VulkanSDK bump moved the spirv-tools/headers gitlinks and regenerated the in-tree `core_tables_*.inc`; building the new tables against the old submodule fails `tests/spirv/debug-printf.slang` on only its `DebugPrintf` CHECK — misdiagnosed as breakage from the bump, actually the stale tool ([CORRECTION: debug-printf.slang failure was a stale submodule checkout after reset --hard](../learnings/1789592891886-correction-debug-printf-slang-failure-was-stale-su.md)). When bumping the SPIR-V submodules per docs/update_spirv.md, stage the NEW pins BEFORE running `extras/check-spirv-generated.sh`: the check opens with `git submodule update --init`, which checks out the staged gitlink and silently reverts an unstaged bump ([SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh](../learnings/1796383903438-slang-spir-v-submodule-bump-stage-gitlinks-before-.md)).

`git checkout <ref> -- <file>` also **wipes uncommitted edits** to the file, not just submodules. Using it to demo a pre-fix failure (check out master's version, rebuild, then restore) discards not-yet-committed changes: on slang#14840 the drill destroyed an uncommitted fix. Commit the fix first (or copy the file to /tmp), then restore from the commit — the checkout cannot bring back an uncommitted state ([revert drills: commit before `git checkout -- file`](../learnings/1796313676969-revert-drills-commit-before-git-checkout-file-chec.md)). The wipe is compounded by staging: `git checkout <commit> -- path` STAGES the old version into the index, and a follow-up `git checkout -- path` (or `git restore` without `--source`) then restores from that STAGED copy, not HEAD — together they silently destroy uncommitted worktree edits even after you "restored" (lost an uncommitted capdef restructure on slang#14756 while comparing base-capdef output). For read-only comparison never touch the worktree: `git show <commit>:path > /tmp/elsewhere` and run tools against the temp copy — and verify the recovered state immediately (`grep -c <marker> file`) before continuing to edit ([git checkout <commit> -- path stages; a follow-up restore wipes uncommitted edits](../learnings/1797391064611-git-checkout-commit-path-stages-a-follow-up-restor.md)).

## Reading a submodule pin move across a release boundary

Converting a PyPI-release bisect into a slang-rhi commit range is the right first move on a slangpy issue with rhi frames in its backtrace. But "the pin moved" is weak evidence and can point the wrong way. Read pins over REST (coworker slangpy clones often have no tags, so local `git ls-tree <tag>` misreports as "the pin did not change"):

```bash
gh api "repos/shader-slang/slangpy/contents/external/slang-rhi?ref=<v0.36.0>" --jq '.sha'   # per release
gh api "repos/shader-slang/slang-rhi/compare/<sha1>...<sha2>" \
  --jq '.commits[] | "\(.sha[0:9]) \(.commit.message|split("\n")[0])"'
```

On slangpy#1089 the pin moved across 0.36.0→0.37.0 (15 commits / 78 files), yet the suspect functions were byte-identical at both pins. The regression was slangpy newly entering a latent rhi path: v0.37.0 added `persistent_cache.{h,cpp}` (REST 404 at v0.36.0) and began setting `.persistentPipelineCache` in the rhi `DeviceDesc`. Always intersect the range with the backtrace's functions, and grep them at both pins (`gh api .../contents/<path>?ref=<sha> --jq .content | base64 -d | grep -n …`). If they are identical, the regression is a caller-side activation; the fix may still land in rhi while the cause is in slangpy ([a moved slang-rhi pin across a release boundary is not evidence the regression is in rhi](../learnings/1785774865515-a-moved-slang-rhi-submodule-pin-across-a-release-b.md)).

**Keep-ours on a submodule-pin merge conflict needs an ancestor check.** When a PR bumps a pin and master also moved it, keep-ours (the PR's pin) is safe only if master's pin is a strict ancestor of the PR's; otherwise it silently reverts master's pin move, and no test may catch it. Verify without a clone: `gh api repos/<owner>/<subrepo>/compare/<MASTER_PIN>...<PR_PIN> --jq '{status,behind_by,merge_base:.merge_base_commit.sha}'`. Keep-ours is safe iff `status=="ahead"` and `behind_by==0`; if `behind_by>0`, rebase onto a descendant of master's pin instead. This applies to any pinned dependency: a gitlink, a CMake FetchContent `GIT_TAG`, a vendored SHA. On a maintainer-watched PR, do not take a coworker's "strict superset" claim on faith; one compare call confirms it ([verify ancestor before trusting a keep-ours submodule-pin merge conflict resolution](../learnings/1789529223205-verify-ancestor-before-trusting-a-keep-ours-submod.md)).

**A gitlink divergence silently survives merges — diff `external/` against master before calling a CI failure environmental.** A CI test class failing identically on ALL platforms is almost never environmental; check the branch's submodule pointers first. On slang PR #13363 the 21 wave tests failed locally AND on 4 CI platforms while master CI was green: the branch's `external/slang-rhi` gitlink was stale (pre-#14483), so its render-test lacked a feature-name entry. The trap that makes it durable: gitlink divergence SURVIVES every merge, because the 3-way base (on master's line) already carries the new pointer, so ours-changed looks intentional and silently wins — `git diff origin/master HEAD -- external/` must be EMPTY after any merge that could touch submodules. Repair is its own trap: `git restore --source=origin/master -- external/` does NOT fix gitlinks; use `git checkout origin/master -- external/`, then `git submodule update --init <paths>` ([Submodule gitlinks silently survive merges](../learnings/1794960851167-submodule-gitlinks-silently-survive-merges-diff-ex.md)).

## Updating a PR branch's history safely

**Rebase, not merge, to update a bot PR branch past master `.github/workflows` changes.** The `nv-slang-bot` App lacks the `workflows` permission, so pushing a `git merge origin/master` that brings in any `.github/workflows/**` change is rejected. `git rebase origin/master` replays only the bot's own commits; master's workflow changes arrive via the new base, so the push introduces no workflow edits and passes. Push with `git push --force-with-lease=<branch>:<remote-sha>`; this rewrites history and replaces any human merge commit on the branch, so note the swap in the report. If the bot's own commit must change a workflow file, there is no workaround: put the proposed YAML in the PR body for a human with the permission ([rebase (not merge) to update a bot PR branch past master workflow changes](../learnings/1789475499114-workaround-rebase-not-merge-to-update-a-bot-pr-bra.md)).

**Do not force-push over a maintainer merge commit.** If the remote was updated with GitHub's "Update branch" (a merge commit) but your local was rebased, `git push` is rejected non-fast-forward. Recipe: `git fetch origin <branch>` and compare `HEAD` with `FETCH_HEAD`; prove nothing unique is lost (`git diff FETCH_HEAD <last-shared-commit> -- <fix files>` is empty); replay only your new commits with `git rebase --onto FETCH_HEAD <branch-point-before-new-commits>`; then `git push origin HEAD:<branch>` fast-forwards with no force and keeps the merge commit ([reconciling a diverged PR branch without force-push](../learnings/1789505131994-reconciling-a-diverged-pr-branch-without-force-pus.md)).

**When merging master into a PR branch, scan the overlap range with BOTH pre- and post-rename paths.** If master contains a file-reorg commit (e.g. slang's #14514), scanning only the current paths silently misses every commit that touched the file before the rename — one scan found 2 commits where 10 existed. List both path spellings or use `git log --follow`. After the merge, build the standalone ALL-module targets explicitly: a targeted `cmake --build --target slangc slang-test` skips targets like `slang-functional-module`, whose missing output fails tests with "cannot open file 'slang/functional.slang'" (18 phantom failures that look like compiler regressions); and expect one full-suite run to flush environment staleness before trusting failure counts ([merging master into a PR: re-sync submodules before building, and scan the range with pre-rename paths](../learnings/1795941231970-merging-master-into-a-pr-re-sync-submodules-before.md)).

## Cite a dependency version by pinned SHA + commit date, never a `git describe` tag

In a triage, PR description or GitHub reply, lead with the pinned SHA and its commit date (`git -C <sub> show -s --format=%ci <sha>`). Mention a `git describe --tags` string only as a labeled secondary hint: it reports the nearest ancestor tag plus a commit count, so for a sparsely tagged project like SPIRV-Tools a recent commit reads as ancient, and the label depends on the clone. The same commit `ef96ed76` (2026-09-10) describes as `v2022.4-1347-gef96ed76` in a full clone and as the lightweight `v2026.4.rc2` in a shallow checkout; in slang#13230 that mismatch cost a maintainer round-trip that leading with SHA + date would have avoided. Portable identifiers: the gitlink SHA (`git ls-tree HEAD external/spirv-tools`), its true date, and the superproject bump PR (`git log -1 -- external/spirv-tools`). Before advising "roll the submodule to the upstream fix", establish the pin's real date and whether the fix is an ancestor or descendant of it; a describe label tells you neither. This gateway's `gh api` carries only shader-slang credentials, so KhronosGroup/SPIRV-Tools endpoints return 401; say so rather than guess ([git describe is not a version id for sparsely-tagged submodules](../learnings/1790185183125-git-describe-is-not-a-version-id-for-sparsely-tagg.md), [cite dependency/submodule versions by SHA + commit date](../learnings/1790185229706-cite-dependency-submodule-versions-by-sha-commit-d.md)).

**Fresh-worktree verify builds need the submodule dance and can skip DXIL.** `git submodule update --init` fails in a worktree with "transport 'file' not allowed" — use `git -c protocol.file.allow=always submodule update --init`. A mid-run abort leaves submodule dirs with only a `.git` file while `git submodule status` still shows them clean, and a plain re-run does NOT fix them — `--force` re-checks them out; verify each `external/<name>/CMakeLists.txt` exists. For verification that needs only HLSL text + spirv-asm targets, configure with `-DSLANG_ENABLE_DXIL=OFF` (the DXIL fetch builds DXC from source on glibc < 2.38; the DXC-less Release build takes ~10 min) ([worktree submodule init + SLANG_ENABLE_DXIL=OFF recipe](../learnings/1796206879960-worktree-submodule-init-slang-enable-dxil-off-reci.md)). Two more worktree facts: a fresh `git worktree` clones its **own submodule git store**, so a fetch done in the base clone's submodule is invisible to the worktree's copy — fetch there too ([SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh](../learnings/1796383903438-slang-spir-v-submodule-bump-stage-gitlinks-before-.md)). And in slangpy worktrees, submodule `origin` URLs point at the main clone's local dirs, not GitHub, so after merging main with new pins even the protocol-flagged update fails — fetch the pinned SHA from the upstream URL inside each submodule and checkout (GitHub allows fetching arbitrary SHAs) ([slangpy worktree submodules: fetch new pins from upstream URLs, not the local mirrors](../learnings/1796424362570-slangpy-worktree-submodules-fetch-new-pins-from-up.md)).

**Source learnings (26):**
- [git checkout <commit> -- path stages; a follow-up restore wipes uncommitted edits](../learnings/1797391064611-git-checkout-commit-path-stages-a-follow-up-restor.md) — staged old version survives `git restore` without --source (#14756); read-only compare via `git show <commit>:path > /tmp/elsewhere`, verify recovery with a marker grep
- [After reset --hard/checkout that moves submodule gitlinks, run git submodule update before building](../learnings/1789592891886-correction-debug-printf-slang-failure-was-stale-su.md)
- [Shallow clones fail three ways: history search, --stat inflation, object-not-found](../learnings/1785768394345-shallow-clones-fail-three-ways-history-search-stat.md) — audit per clone.
- [slang-rhi clones are shallow: history tools give confidently wrong provenance](../learnings/1785767719938-slang-rhi-clones-are-shallow-git-history-tools-giv.md) — verify by patch, not proximity.
- [--depth 1 makes your checked-out head the graft root](../learnings/1785767871401-shallow-clone-your-own-checked-out-head-becomes-th.md)
- [Shallow clone: object-not-found is about your checkout, not the world](../learnings/1785768291147-shallow-clone-object-not-found-is-about-your-check.md)
- [The graft lie targets PR-sizing `--depth 1 --branch <pr-head>` clones](../learnings/1785768378247-shallow-clone-graft-lie-is-depth-1-specific-one-li.md) — the tells are asymmetric.
- [Mode 3: a real unfetched SHA and a fabricated SHA are byte-identical to local git](../learnings/1785768516776-shallow-clone-mode-3-a-real-unfetched-sha-and-a-fa.md)
- [CORRECTION: the `head -1 .git/shallow` discriminator has a false negative](../learnings/1785768628753-correction-the-shallow-clone-discriminator-using-h.md) — use empty `%P` with the guard.
- [Mode 2 scope: `--stat` lies on the graft root at any depth](../learnings/1785768744942-shallow-clone-mode-2-scope-stat-lies-on-the-graft-.md)
- [Never use `--depth 1` for slang submodules](../learnings/1785748265939-never-use-depth-1-for-slang-submodules-fetch-fails.md) — the fetch gets branch tips, not pinned commits.
- [`git submodule update --depth 1` silently checks out wrong commits with empty worktrees](../learnings/1785747759562-git-submodule-update-depth-1-silently-checks-out-w.md)
- [A moved slang-rhi pin across a release boundary is not evidence the regression is in rhi](../learnings/1785774865515-a-moved-slang-rhi-submodule-pin-across-a-release-b.md)
- [Untracking a checked-in build binary is safe only if nothing consumes the tracked copy](../learnings/1784595515240-untracking-a-checked-in-build-binary-is-safe-only-.md)
- [Shallow clone silently breaks git rebase on resumed branches](../learnings/1789147590776-shallow-clone-depth-silently-breaks-git-rebase-on-.md) — empty merge-base; fetch --unshallow first.
- [Verify ancestor before trusting a keep-ours submodule-pin merge resolution](../learnings/1789529223205-verify-ancestor-before-trusting-a-keep-ours-submod.md) — `compare` → ahead, behind_by=0.
- [Rebase (not merge) to update a bot PR branch past master workflow changes](../learnings/1789475499114-workaround-rebase-not-merge-to-update-a-bot-pr-bra.md)
- [git describe is not a version id for sparsely-tagged submodules](../learnings/1790185183125-git-describe-is-not-a-version-id-for-sparsely-tagg.md) — cite SHA + commit date.
- [Cite dependency/submodule versions by SHA + commit date, never a describe tag](../learnings/1790185229706-cite-dependency-submodule-versions-by-sha-commit-d.md)
- [Reconciling a diverged PR branch without force-push](../learnings/1789505131994-reconciling-a-diverged-pr-branch-without-force-pus.md) — `git rebase --onto FETCH_HEAD`, then fast-forward.
- [Submodule gitlinks silently survive merges — diff external/ against master before calling a CI failure environmental](../learnings/1794960851167-submodule-gitlinks-silently-survive-merges-diff-ex.md) — `git restore --source` doesn't fix gitlinks (#13363).
- [Merging master into a PR: re-sync submodules before building, and scan the range with pre-rename paths](../learnings/1795941231970-merging-master-into-a-pr-re-sync-submodules-before.md) — `git merge` doesn't touch submodule worktrees; build ALL-module targets
- [worktree submodule init + SLANG_ENABLE_DXIL=OFF recipe](../learnings/1796206879960-worktree-submodule-init-slang-enable-dxil-off-reci.md) — protocol.file.allow=always; --force after mid-run abort
- [Revert drills: commit before `git checkout -- file`; checkout wipes uncommitted edits](../learnings/1796313676969-revert-drills-commit-before-git-checkout-file-chec.md) — destroyed an uncommitted fix on #14840.
- [Slang SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh; worktree submodules have their own git store](../learnings/1796383903438-slang-spir-v-submodule-bump-stage-gitlinks-before-.md)
- [slangpy worktree submodules: fetch new pins from upstream URLs, not the local mirrors](../learnings/1796424362570-slangpy-worktree-submodules-fetch-new-pins-from-up.md)
