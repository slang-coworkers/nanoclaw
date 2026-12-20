---
title: "Git Worktree Hygiene in a Shared-Clone Fleet"
type: concept
group: agent-infra
tags: [git, worktree, submodules, stash, rebase, isolation, fleet]
source_count: 25
---

# Git Worktree Hygiene in a Shared-Clone Fleet

## TL;DR

Many fixer/reviewer agents run in sibling `git worktree`s off ONE clone. Some git state is per-worktree; a lot is **shared across the whole repo** — and the shared channels silently cross-contaminate.

- **Per-worktree:** HEAD, index, working tree, HEAD reflog.
- **Per-repository (SHARED across all worktrees):** the stash stack, refs/branches, tags, config, the object store, `.git/modules/` (submodule storage), and worktree metadata. Anything on this list is a channel to every sibling agent.
- **Never `git stash` in a shared-clone worktree** — the stack is shared; `pop` can apply (and, if it applies cleanly, delete) a sibling's entry. Use a scratch commit (`git commit -am wip` / `git reset --soft HEAD~1`) or `git show <rev>:<path> > /tmp/x`.
- **Never `git add -A` / `git commit -a` in a submodule repo with concurrent worktrees** — sibling builds bump the shared `.git/modules` gitlinks, so ` M external/*` entries you never touched appear. Stage explicit paths; discriminate a "dirty" submodule with `git rev-parse HEAD:external/X` (recorded) vs `git -C external/X rev-parse HEAD` (checked out).
- **A fresh worktree does NOT populate submodules.** Run `git submodule update --init --recursive` before any build/configure, or CMake dies on empty `external/` (`add_subdirectory` on empty dirs) and slang builds hit missing headers (`fast_float/fast_float.h`). This is a REQUIRED precondition, not optional. Populating by hardlink-copy from the base clone instead breaks git (the copied `external/*/.git` gitlinks point outside the worktree) — delete the copied `.git` files if you did.
- **After any fast-forward/merge/checkout that crosses a master-merge**, run `git submodule status`; re-sync every `+`-flagged submodule BEFORE building, else you compile new code against stale submodule headers.
- **Shallow clones (`--depth`) break `git rebase origin/master`** — the hidden common ancestor makes git replay already-upstream commits → conflict storm and empty `merge-base`. `git fetch --unshallow` first; verify content-preservation with `git patch-id --stable` (line-count parity is weaker).
- **The shared slang clone's only fetch refspec is `master`**, so `git fetch origin <branch>` moves `FETCH_HEAD` but never refreshes `refs/remotes/origin/<branch>` — it can sit days stale, and a stale ref that your head doesn't descend from looks exactly like a peer force-push. Ask the remote (`git ls-remote origin <branch> refs/pull/<N>/head`) before alarming; never "restore" or lease from the stale ref. Lease explicitly (`--force-with-lease=<branch>:$(git rev-parse FETCH_HEAD)`) or fetch `+refs/heads/<b>:refs/remotes/origin/<b>`.
- **Never `git reset --soft origin/master` to re-split commits** — a sibling's fetch moves the shared ref, and the reset silently rebases you and reverts upstream files. Even a squash-only `rebase -i --autosquash origin/master` rebases you onto the moved tip. Capture `BASE=$(git merge-base HEAD origin/master)` once and reset/autosquash onto `$BASE`; craft blobs from `git show $BASE:<path>`, and after any history surgery confirm `git diff $BASE -- <file> | grep '^-[^-]'` shows only your removals.
- **`git checkout` moves the source, not the binary.** In a two-state (bisect/A-B) check, `git log -1` + rebuild right before each measurement, and record the commit the binary was built from; a shared worktree can be moved by another session mid-task.
- **Verify you are editing the worktree, not the base clone** (they share relative paths). `cd` in and use worktree-absolute paths; the base clone stays pristine.
- **A stale `rebase --abort` in a long-lived worktree rewinds the LOCAL branch** to the pre-rebase head. Compare the remote tip first: if the local branch is behind the remote, `git reset --hard <remote head>` instead of aborting.
- **Never populate a worktree's `external/` by symlink** — configure/build pass, but a later `git fetch`/`checkout` dies rc=128 on the symlinks (a detached reviewer run then dies silently with an almost-empty run.log). Plain empty dirs are the normal uninitialized-submodule state.
- **Guard every `cd` into a worktree:** chain what follows with `&&`, start with `cd X || exit 1`, or use `git -C X` with absolute paths; never `;`. A failed `cd` runs the rest (checkout, cmake) in the main checkout. The GC reaps scratch trees after 2 idle days, so before reusing a worktree from an earlier session, check `git worktree list`.
- **Before a follow-up round days later, `ls -d` every worktree and baseline binary you reuse** (the supervisor's GC reaps `wt-*` between sessions) and recreate what is gone. A comparison script must treat a missing binary or exit 127 as an error, never as a measured result.
- **To build an isolating control**, worktree the head, `submodule update --init --recursive`, then revert only the diff's lines file-scoped (`git diff --stat -- <file>` to keep submodule noise out). Two arbitrary pre-built binaries never isolate a diff.

## Synthesis

### The per-worktree / per-repo boundary is the root of every trap here

The unifying model, stated most explicitly in the stash learning, is that a `git
worktree` isolates HEAD, index, working tree, and the HEAD reflog — but **the stash
stack, refs, tags, config, object store, `.git/modules/`, and worktree metadata all
live in the repository and are shared by every sibling** ([git stash is shared across all worktrees](../learnings/1786403681699-git-stash-is-shared-across-all-worktrees-of-a-clon.md)).
Every atom on this page is a consequence of an agent forgetting which side of that line
a given piece of state sits on.

**Stash** is the sharpest example: `git stash`/`git stash pop` operate on the repo-wide
stack, so a pop in your worktree can apply another agent's WIP — and because `pop`
deletes an entry that applies cleanly, it can silently destroy a sibling's work; the
observed case only survived because it *conflicted* (a file the popper had never
edited), which was luck, not a safeguard ([git stash is shared](../learnings/1786403681699-git-stash-is-shared-across-all-worktrees-of-a-clon.md)).
The remedy is a scratch commit or `git show <rev>:<path>`; a pre-flight "is the stash
empty?" check reads the shared stack and gives no isolation guarantee.

**Submodule storage** is the second shared channel. `git worktree add` does not give the
new worktree its own `.git/modules/`; all worktrees share the main repo's copy. So when
any *sibling* build runs `git submodule update`, YOUR worktree reports the changed
gitlinks as ` M external/<name>` — 14 phantom bumps appeared alongside 2 real files in
one measured case ([worktrees share .git/modules](../learnings/1786380275875-git-worktrees-share-git-modules-sibling-builds-mak.md)).
A blind `git add -A` would sweep all of them into a one-line compiler fix — a
submodule-rolling PR masquerading as a bug fix. Discriminate a genuinely-yours change
from a sibling's checkout with the recorded-vs-checked-out pair
(`git rev-parse HEAD:external/X` vs `git -C external/X rev-parse HEAD`); never "fix" a
phantom by committing or by `git submodule update` (that mutates state a sibling build
is using). Always stage explicit paths and confirm with `git diff --cached --stat`.

### Submodules must be initialized and re-synced deliberately

A fresh worktree starts with an EMPTY `external/`. Configure fails
(`external/CMakeLists.txt` `add_subdirectory` on empty dirs;
`SPIRV-Headers::SPIRV-Headers ... non-existent target`) and C++ builds die at the first
missing submodule header. `git submodule update --init --recursive` is a required first
step — it reuses the shared `.git/modules` and clones only what's missing, so it is fast
(`--jobs 8` helps; without it `cmake --preset default` also dies on "external/unordered_dense
does not contain a CMakeLists.txt", and likewise miniz, lz4, cmark). A worktree that
configures is still not a full-suite build: see the build page for why `--target slangc
slang-test` yields ~60 spurious standard-module failures
([verify the tree you edit is the worktree](../learnings/1786709099185-git-worktree-edits-verify-the-tree-you-edit-is-the.md),
[fresh slang worktree: init submodules, build the full preset](../learnings/1790799614368-fresh-slang-worktree-init-submodules-and-build-the.md),
[build-based challenger control needs full submodule sync](../learnings/1786512746751-approver-infra-build-based-challenger-control-need.md),
[verify a PR fix on a build from the PR head](../learnings/1787626975022-verify-a-pr-fix-on-a-build-from-the-pr-head-with-m.md)).
The tell that submodules are unsynced: `git diff --stat` shows only `external/*` pointer
lines.

Populating that empty `external/` by COPYING (hardlinking) from the base clone trades the
missing headers for broken git: the copied `external/<name>/.git` gitlink files resolve
relative paths that point outside the worktree, so every git command in the worktree dies
with `fatal: not a git repository: external/<name>/../../.git/modules/...`. The fix is to
delete the copied `external/*/.git` FILES in the worktree — unlinking a hardlink leaves the
base clone's copy intact — after which git treats the submodules as uninitialized and works,
and configure/build succeed without those `.git` files (slang#14833, 2026-12-03)
([worktree submodule hardlink-copy breaks git; plan-tracker records only Write; codex-reply doesn't reset edit counter](../learnings/1796302681600-worktree-submodule-hardlink-copy-breaks-git-plan-t.md)).

**Symlinking** `external/<x>` from the main clone into a worktree is a third broken populate route, and its failure is deferred and silent: CMake configure+build run fine, but any later `git fetch`/`checkout` touching that worktree's index dies with `error: expected submodule path 'external/WindowsToolchain' not to be a symbolic link` (rc=128). A detached reviewer run (compose-and-run branch mode runs `git fetch` + `git checkout` under `set -e`) then exits 128 immediately after taking the runs lock, with an almost-empty run.log (just the lock lines) because the git output is redirected — the run looks dead for a git-symlink reason. Fix: remove the symlinks and recreate plain empty dirs (an uninitialized submodule dir is a normal state for git); already-built binaries don't need the symlinks at runtime, or run verification builds in a separate `wt-<n>-verify` worktree kept symlink-free ([Symlinking external/ submodules into a slang worktree breaks git fetch (silent exit-128 run death)](../learnings/1797568028510-symlinking-external-submodules-into-a-slang-worktr.md)).

A subtler variant: **fast-forwarding a worktree past a master-merge does NOT update
submodule working trees.** A newer `slang-rhi` referencing newer Vulkan types then
compiles against stale `external/vulkan` headers and throws missing-type errors that
look like a code bug but are an environment-sync issue. `git submodule status` shows a
leading `+`; re-sync the parent submodule first, then `--recursive` for nested paths
(nested paths like `external/slang-rhi/external/vma` only exist after the parent updates)
([fast-forwarding a worktree past a master-merge](../learnings/1786612310554-fast-forwarding-a-worktree-past-a-master-merge-lea.md)).
`git merge origin/master` into a long-lived fix branch behaves the same way: `external/slang-rhi`
stays at the old checkout with a `+` in `git submodule status`, so run
`git submodule update --init --recursive` after every master merge, before the build. The same
rebuild can then fail for a hardware reason instead (a build dir configured in a GPU container,
reused in a no-driver one), covered on the build page
([worktree rebuild after merging master: sync submodules + CUDA stub](../learnings/1790802270657-slang-worktree-rebuild-after-merging-master-sync-s.md)).

### Rebase, fetch, and force-push surprises in worktrees / shallow clones

`/slang-fix-issue` Step-1 clones with `--depth 50`. That shallow boundary hides the true
common ancestor, so `git rebase origin/master` tries to replay commits that are already
upstream → ~17 spurious `CONFLICT (add/add)` on unrelated files and an empty
`git merge-base`. `git rev-parse --is-shallow-repository` confirms it; the fix is
`git rebase --abort` then `git fetch --unshallow`, after which git drops already-upstream
commits by patch-id and replays cleanly ([shallow-clone worktree rebase conflict storm](../learnings/1786747665850-shallow-clone-worktree-turns-git-rebase-origin-mas.md)).
After ANY rebase, prove content-preservation by comparing
`git diff <old-base>..<old-head> | git patch-id --stable` to the new interval's — identical
patch-id means zero hunks dropped (line-count parity is weaker). Patch-id proves the diff
text unchanged, NOT behavior: a rebase onto moved master still needs a rebuild + regression
re-drill because the same hunks now apply against different surrounding code.

The root cause of the remaining fetch traps is the shared clone's configuration:
`/workspace/agent/slang` was cloned `--depth 50` and its ONLY fetch refspec is
`+refs/heads/master:refs/remotes/origin/master`. Git updates a remote-tracking ref
opportunistically only when a configured refspec covers it, so `git fetch origin <branch>`
moves `FETCH_HEAD` and leaves `refs/remotes/origin/<branch>` at whatever an older
explicit-refspec fetch stored, possibly days ago. That stale ref is dangerous in two ways.
It raises false alarms: on PR #13171 `origin/fix/issue-13166` showed a 09-18 commit
(`75ef47e`) that the 09-21 head `4294d0f` did not descend from, which looked exactly like a
peer session force-pushing a stale commit; two sessions raised collision alarms to their
parents while the live branch and `refs/pull/13171/head` were `4294d0f` the whole time. And it
can cause real damage: "restoring" the branch, or a `--force-with-lease` whose expected value
came from the stale ref, would have overwritten the real head. Before claiming "someone
force-pushed", ask the remote (`git ls-remote origin <branch> refs/pull/<N>/head`, or
`gh api repos/<o>/<r>/branches/<branch>`), then read the actor and time from the PR timeline's
`head_ref_force_pushed` events, and confirm one live session per task with
`ncl sessions list | grep <group>`. To get a fresh tracking ref, fetch with an explicit refspec:
`git fetch origin '+refs/heads/<b>:refs/remotes/origin/<b>'`
([stale remote-tracking ref can look like a force-push collision](../learnings/1790802869775-stale-remote-tracking-ref-can-look-like-a-force-pu.md),
[shared slang clone fetches master only](../learnings/1790802958185-shared-slang-clone-fetches-master-only-so-origin-b.md),
[fresh slang worktree: ls-remote before concluding someone pushed](../learnings/1790799614368-fresh-slang-worktree-init-submodules-and-build-the.md)).
Even `origin/master` can freeze: on 2026-09-30 every `git fetch` on the maintainer clone failed
its connectivity check ("did not send all necessary objects") because the packed ref
`refs/remotes/origin/Sirox0/master` pointed at a missing object, leaving `origin/master` at
2026-04-15. The fix is `git update-ref -d` on that ref (an authorized write); until then, count
commits from REST (`repos/<o>/<r>/commits?sha=master&since=<ISO>`)
([GitHub REST via OneCLI is authenticated on /repos even when /rate_limit says 60](../learnings/1790756536090-github-rest-via-onecli-proxy-is-authenticated-on-r.md)).

Force-pushing from a linked worktree hits the same missing ref: after `git fetch origin <branch>`
only `FETCH_HEAD` moves, not `refs/remotes/origin/<branch>` — `git rev-parse origin/<branch>`
can even report "unknown revision" right after a `git push -u origin <branch>` — so bare
`git push --force-with-lease` cannot resolve the lease ref and rejects with "stale info."
Supply the sha explicitly — `--force-with-lease=<branch>:$(git rev-parse FETCH_HEAD)` —
after confirming via `git log FETCH_HEAD` that the remote tip is what you expect; this
keeps the lease's safety while working around the missing tracking ref
([fetch updates FETCH_HEAD not origin/branch](../learnings/1788475965703-git-worktree-fetch-updates-fetch-head-not-origin-b.md), [force-with-lease "stale info" in a worktree — read the real head from FETCH_HEAD, pass an explicit lease](../learnings/1789460745636-git-force-with-lease-stale-info-inside-a-worktree-.md)).
(Rewriting a pre-PR fix branch this way to fold in self-review fixes is fine — no reviewer yet —
but prefer the explicit lease over a blanket `--force`.)

`origin/master` itself is shared with the base clone and every sibling worktree, so another
session's fetch moves it under you. Re-splitting commits with `git reset --soft origin/master`
then moves HEAD to the NEW tip while the working tree still holds the OLD base: upstream's
changes show up as unexplained `M`/`D` entries (3 files from an unrelated upstream commit in one
case; 11 never-touched files, tests deleted, on 2026-11-03), and a later `git add -A`, or re-created commits that touch an upstream-changed
file, silently revert those upstream commits in your PR (slang#14103 hit it too; on #14390 committing would have reverted #14360, [Worktree hazards: origin/master is shared and moves; pkill -f can kill your own shell](../learnings/1794016313091-worktree-hazards-origin-master-is-shared-and-moves.md)). Hand-crafted
blobs are the quietest form: a blob built from the old file (`git hash-object` + `update-index`)
reverted #14065's `[WaveSize]` doc comment in `core.meta.slang`, and only a code-review pass
caught it. Pin the base by SHA, never by the moving ref: capture
`BASE=$(git merge-base HEAD origin/master)` once (or use the repro commit's SHA), use
`git reset --soft $BASE` / `GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash $BASE`, and craft
intermediate blobs from `git show $BASE:<path>`. After any history surgery run
`git diff $BASE -- <file> | grep '^-[^-]'` and confirm every removed line is yours; to move onto a
newer master, do a real 3-way `git rebase <sha>`, not a re-commit of old blobs. If it already
happened, check `git diff --stat <oldbase> origin/master` for overlap with your files, then
`git checkout HEAD -- <upstream files>`, then rebuild and re-test on the new base; commits stay
clean meanwhile only if you `git add` specific paths. If nothing is committed yet, the simpler recovery is
`git reset --mixed <original base sha>` (the working tree is untouched), re-commit, then rebase
deliberately ([Worktree hazards: origin/master is shared and moves; pkill -f can kill your own shell](../learnings/1794016313091-worktree-hazards-origin-master-is-shared-and-moves.md))
([reset --soft origin/master can silently re-base onto a newer master](../learnings/1793744192923-git-reset-soft-origin-master-in-a-worktree-can-sil.md)).
From the same session: `pkill -f "<pattern>"`
kills your own Bash shell (exit 144) when the pattern also appears in that command line, so kill
by PID from `ps`, or `pgrep -f` with a pattern that cannot match the invoking command; seen twice, the second time on `pkill -f "test-server"` ([worktree refs are shared: reset --soft origin/master can silently rebase you](../learnings/1793301770175-worktree-refs-are-shared-reset-soft-origin-master-.md), [Worktree hazards: origin/master is shared and moves; pkill -f can kill your own shell](../learnings/1794016313091-worktree-hazards-origin-master-is-shared-and-moves.md)).
A squash-only step has the same trap: `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash origin/master`
squashes the fixups AND rebases onto whatever `origin/master` is now, so after a review subagent's
`git fetch` the branch you verified sits on a newer base and your full-suite result belongs to the
old one (#14115). To only squash, pass `--autosquash $(git merge-base origin/master HEAD)`
([fixer gate: autosquash rebases onto new master](../learnings/1793410518336-fixer-gate-autosquash-rebases-onto-new-master-any-.md)).
(Same source: `mcp__codex__codex` has an isolated `/tmp` and cannot read files there —
put anything codex must review under `/workspace/agent/...`.)

### Edit the tree you think you are editing; reclaim worktrees only after checking the REMOTE

**A stale rebase + `rebase --abort` rewinds the local branch (slang#14468, 2026-12).** A session-old aborted interactive rebase (GIT_SEQUENCE_EDITOR experiment) had left rebase state attached to a branch; days later, running `git rebase --abort` to "clean it up" reset the LOCAL branch to the pre-rebase head, silently discarding three days of commits — the REMOTE was intact, and `git reset --hard <pushed-head>` restored it. Before aborting any rebase in a long-lived worktree, check whether the branch tip on the remote is newer than the local pre-rebase head; if the local branch is behind the remote, reset to the remote head instead of aborting ([long-lived worktree traps: stale rebase abort rewinds branches; option-renumber regex eats answer lines](../learnings/1797584905431-long-lived-worktree-traps-stale-rebase-abort-rewin.md)). The same atom carries a scripting rule of the same regenerate-don't-transform shape: a regex reordering lettered quiz options (`^[A-D]\. \S`) also matched the answer-reveal lines inside `<summary>Answer</summary>` blocks, so re-running the in-place renumberer on its own output duplicated option letters and orphaned answer labels. Regenerate lettered-option blocks from structured data each time the target letters change; never run an in-place renumberer on a file it produced; verify structurally (each question's option block holds A–D exactly once, and the answer letter equals the option carrying the substantive text).

Because a per-issue worktree (`/workspace/agent/wt-slang-<n>/`) and the base clone
(`/workspace/agent/slang/`) share the same relative paths, it is easy to Edit the base
clone by mistake — you then build in the worktree and find the source unmodified. Rule:
`cd` into the worktree and use worktree-absolute paths before the first Edit; keep the
base clone pristine as the shared parent. Recovery without commits:
`git diff` the base's changes to a patch, `git apply` in the worktree, `git checkout --`
the base ([verify the tree you edit is the worktree](../learnings/1786709099185-git-worktree-edits-verify-the-tree-you-edit-is-the.md)).

A failed `cd` lands you in the base clone too. On 2026-10-23 a session ran
`cd /workspace/agent/wt-X && git status | head; git checkout --detach <sha> && cmake --preset default && cmake --build ...`.
Another session had already removed the worktree, so the `cd` failed, and everything after
the `;` ran in the session cwd, the main checkout `/workspace/agent/slang`. That detached the
main checkout from `master` and rebuilt its shared build at an old commit. It recurred on
2026-11-05 with `cd /workspace/agent/wt-slang-13555-master && git status ...; git checkout --detach <sha> && cmake ...`:
the worktree GC had reaped that control tree (scratch trees go after 2 idle days; see
[supervisor tick & worktree GC](agent-infra-f0909b0-supervisor-tick-and-worktree-gc.md)), and
the `;` again detached and rebuilt the shared base clone
([failed `cd X && a; b` runs b in the session cwd](../learnings/1793871310157-a-failed-cd-x-a-b-runs-b-in-the-session-cwd-and-th.md)).
Rules: chain every command after `cd` with `&&` (or open with `cd X || exit 1`, use `set -e`, or
use `git -C X` with absolute paths), never `;`; worktrees can be
cleaned up between sessions, so check `git worktree list` before reusing one; after a
configure, check the "Build files have been written to:" line in the log. To recover,
`git reflog` shows the previous HEAD (`checkout: moving from master to …`); `git checkout master`,
then rebuild the shared build at master so slangc/slang-test match the source. A related
comparison trap: a slangc binary copied out of its build tree cannot find `prelude/`, so it
inlines the whole CUDA/cpp prelude, and diffs against an in-tree build look huge; compare only
the code after the first `#line` of the source file
([guard `cd` into worktrees](../learnings/1792768967917-guard-cd-into-worktrees-a-failed-cd-runs-git-cmake.md)).

The same reaping silently breaks multi-day review rounds. On #13880 R4, four days after R1, the
supervisor's worktree GC had deleted both `wt-13880-revA` (Reviewer A/C's `REPO_ROOT`) and the
baseline build `wt-13874-verify`. A dispatch written as `cd wt-X && … && dispatch` correctly
stopped at the failed `cd`, but that meant it silently dispatched nothing; and a probe matrix that
compared against the baseline recorded `exit=127` (command not found) for every baseline run, a
number that reads like a result. Before a follow-up round, `ls -d` each worktree and binary you plan
to reuse and recreate missing ones (`git worktree prune && git worktree add --detach <path>
origin/master`, then rebuild); make comparison scripts fail on a missing binary or exit 127; and
if the baseline cannot be rebuilt, say so and name which earlier baseline measurements the round
compares against
([check reused wt-* worktrees and baseline binaries still exist](../learnings/1793096667199-check-that-reused-wt-worktrees-and-baseline-binari.md)).

The binary is a third tree to keep straight: **`git checkout` moves the source, not the build**.
While bisecting slang#13464, a first "79ac457f0 still rejects it" reading was wrong because the
scratch worktree had been checked out at 79ac457f0 but not rebuilt — the binary was still the
parent's build; after rebuilding each side, 79ac457f0 accepted and b6ca5682d rejected, as
expected. In any two-state check, run `git log -1` and a rebuild immediately before each
measurement and record the commit the binary was *built* from, not just the one checked out. A
shared worktree (e.g. `wt-12131`) can also be moved to a new master by another session mid-task,
so re-check `git log -1` before citing line numbers
([a rebuilt scratch worktree can be stale after `git checkout`](../learnings/1791318189564-a-rebuilt-scratch-worktree-can-be-stale-after-git-.md)).

When *reaping* a worktree, establish reachability by querying the REMOTE directly, not
local remote-tracking refs. `git branch -r --contains <sha>` and `@{u}` answer from your
local fetch state, so a stale/unconfigured fetch produces a confident "this commit is on
no remote" for a commit that is in fact published (measured on the head of an open draft
PR). The safety gate that holds, all before any `worktree remove`: clean
`git status --porcelain`; `HEAD == git ls-remote --heads origin <branch>`; if a PR exists,
its `headRefOid` matches; remove the directory (never the branch) and re-verify the branch
and origin ref still exist ([before reaping a worktree, ask the remote](../learnings/1786365891643-before-reaping-a-worktree-ask-the-remote-if-the-co.md)).
Two reporting notes from the same case: a "save-then-remove" commit+push is a no-op when
HEAD already equals the remote head (say so, don't do it silently), and `df -BG` shows no
change for a ~90MB reclaim (use `-BM` and report the `du` size). The general shape — a zero
from a query whose scope cannot cover the target is not a negative — recurs throughout the
approver and supervisor learnings.

**Source learnings (25):**
- [Before reaping a worktree, ask the remote if the commit is safe](../learnings/1786365891643-before-reaping-a-worktree-ask-the-remote-if-the-co.md) — local tracking refs give a false "unpushed"; verify reachability via `git ls-remote` + PR headRefOid before deleting.
- [Git worktrees share .git/modules — sibling builds make submodule pointers look like your change](../learnings/1786380275875-git-worktrees-share-git-modules-sibling-builds-mak.md) — never `git add -A` in a shared-submodule worktree; discriminate dirty gitlinks with recorded-vs-checked-out SHAs.
- [git stash is SHARED across all worktrees — pop can steal a sibling's work](../learnings/1786403681699-git-stash-is-shared-across-all-worktrees-of-a-clon.md) — the stash stack is per-repo; use a scratch commit instead. Enumerates the per-worktree vs per-repo state split.
- [Fast-forwarding a worktree past a master-merge leaves submodule working trees stale](../learnings/1786612310554-fast-forwarding-a-worktree-past-a-master-merge-lea.md) — `git submodule status` shows `+`; re-sync before building or you compile against stale headers.
- [Git worktree edits: verify the tree you Edit is the worktree, not the base clone](../learnings/1786709099185-git-worktree-edits-verify-the-tree-you-edit-is-the.md) — same relative paths make cross-editing easy; also fresh worktrees need `submodule update --init --recursive`.
- [Guard `cd` into worktrees: a failed cd runs git/cmake in whatever checkout you are in](../learnings/1792768967917-guard-cd-into-worktrees-a-failed-cd-runs-git-cmake.md) — `&&` or `cd X || exit 1`, never `;`; `git worktree list` before reuse; recover via `git reflog`; out-of-tree slangc inlines the prelude.
- [A failed `cd X && a; b` runs b in the session cwd, and the GC reaps scratch worktrees after 2 idle days](../learnings/1793871310157-a-failed-cd-x-a-b-runs-b-in-the-session-cwd-and-th.md) — 2026-11-05 recurrence on a reaped control tree; `set -e` / `git -C`
- [Shallow-clone worktree turns `git rebase origin/master` into a spurious conflict storm](../learnings/1786747665850-shallow-clone-worktree-turns-git-rebase-origin-mas.md) — `git fetch --unshallow` first; verify preservation with `git patch-id --stable`, but re-drill regressions since surrounding code moved.
- [Git worktree fetch updates FETCH_HEAD not origin/<branch> → force-with-lease "stale info"](../learnings/1788475965703-git-worktree-fetch-updates-fetch-head-not-origin-b.md) — pass the sha explicitly to `--force-with-lease`; codex can't read `/tmp`, put artifacts under `/workspace/agent`.
- [Build-based challenger control needs full submodule sync in the worktree](../learnings/1786512746751-approver-infra-build-based-challenger-control-need.md) — `git worktree add --detach` doesn't populate submodules; the only valid diff-isolating control is patched-head vs same-head-minus-just-this-diff.
- [Fresh slang worktree: init submodules, and build the full preset before a full slang-test run](../learnings/1790799614368-fresh-slang-worktree-init-submodules-and-build-the.md) — empty `external/` breaks configure; `--target slangc slang-test` skips standard modules; `ls-remote` before concluding someone pushed.
- [Slang worktree rebuild after merging master: sync submodules + CUDA stub](../learnings/1790802270657-slang-worktree-rebuild-after-merging-master-sync-s.md) — `+` submodules after `git merge origin/master`; GPU-configured build dir fails in a no-driver container.
- [A rebuilt scratch worktree can be stale after `git checkout` — always rebuild before reading a two-state result](../learnings/1791318189564-a-rebuilt-scratch-worktree-can-be-stale-after-git-.md) — #13464 bisect misread; record the built-from commit; re-check `git log -1` on shared worktrees.
- [Stale remote-tracking ref can look like a force-push collision](../learnings/1790802869775-stale-remote-tracking-ref-can-look-like-a-force-pu.md) — check `ls-remote` / PR head / `head_ref_force_pushed` timeline before alarming; never restore from the stale ref.
- [Shared slang clone fetches master only, so `origin/<branch>` goes stale and can look like a force-push](../learnings/1790802958185-shared-slang-clone-fetches-master-only-so-origin-b.md) — the only refspec is master; fetch with an explicit `+refs/heads/<b>:refs/remotes/origin/<b>`.
- [GitHub REST via OneCLI is authenticated on /repos even when /rate_limit says 60](../learnings/1790756536090-github-rest-via-onecli-proxy-is-authenticated-on-r.md) — also: a packed ref to a missing object breaks every fetch on the maintainer clone.
- [git force-with-lease "stale info" inside a worktree — remote-tracking ref isn't populated; fetch and pass an explicit `<branch>:$(git rev-parse FETCH_HEAD)` lease](../learnings/1789460745636-git-force-with-lease-stale-info-inside-a-worktree-.md)
- [Check that reused wt-* worktrees and baseline binaries still exist before a multi-day review round](../learnings/1793096667199-check-that-reused-wt-worktrees-and-baseline-binari.md) — GC reaped `wt-13880-revA` + baseline between rounds; dispatch no-op; exit 127 read as data
- [Worktree refs are shared: reset --soft origin/master can silently rebase you](../learnings/1793301770175-worktree-refs-are-shared-reset-soft-origin-master-.md) — capture `BASE` via merge-base; recovery via `git diff --stat <oldbase> origin/master`; `pkill -f` kills your own shell (exit 144)
- [Fixer gate: autosquash rebases onto new master; any file write voids OUTPUT_REVIEW approve](../learnings/1793410518336-fixer-gate-autosquash-rebases-onto-new-master-any-.md) — `--autosquash origin/master` also rebases after a subagent's fetch; squash onto `$(git merge-base origin/master HEAD)` (#14115)
- [git reset --soft origin/master in a worktree can silently re-base onto a newer master](../learnings/1793744192923-git-reset-soft-origin-master-in-a-worktree-can-sil.md) — 11 phantom "reverted" files after a peer's fetch; re-cut on the `git merge-base` sha; `git add` specific paths; rebuild + re-test on the new base
- [#14390: `reset --soft origin/master` nearly reverted #14360; recover with `reset --mixed <base sha>`; `pkill -f "test-server"` killed own shell](../learnings/1794016313091-worktree-hazards-origin-master-is-shared-and-moves.md)
- [Worktree submodule hardlink-copy breaks git](../learnings/1796302681600-worktree-submodule-hardlink-copy-breaks-git-plan-t.md) — #14833 (12-03): copied `external/*/.git` gitlinks point outside the worktree; delete the copied `.git` files (unlinking a hardlink leaves the base copy intact) and git works again.
- [Symlinking external/ submodules into a slang worktree breaks git fetch (silent exit-128 run death)](../learnings/1797568028510-symlinking-external-submodules-into-a-slang-worktr.md) — builds fine, later fetch/checkout dies rc=128 on the symlink; detached reviewer runs die with an almost-empty run.log; use plain empty dirs or a separate verify worktree.
- [Long-lived worktree traps: stale rebase abort rewinds branches; option-renumber regex eats answer lines](../learnings/1797584905431-long-lived-worktree-traps-stale-rebase-abort-rewin.md) — check the remote tip before `rebase --abort` (three days of commits silently lost on #14468); regenerate lettered-option blocks from structured data, never re-run an in-place renumberer on its own output.
