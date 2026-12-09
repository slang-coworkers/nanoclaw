---
title: "Slang formatting.sh: false-greens, tool install, and safe scoping"
type: concept
group: slang-tooling
tags: [formatting, clang-format, gersemi, shfmt, prettier, ci, false-green, worktree]
source_count: 27
---

## TL;DR

`extras/formatting.sh` is the gate for every Slang PR and is the single most trap-laden tool in the repo. The recurring failure is a **false green**: a caller reads `0` (or misses a diff it never saw) in exactly the states where nothing was verified.

- **A missing formatter → exit 1, formatted nothing.** `require_bin` prints `This script needs <tool>, but it isn't in $PATH` on stderr and the script exits 1 before formatting (re-measured 2026-11-03). Earlier "exit 0" reports were a pipe stage's status, not the script's. Still assert the tools ran: that stderr line is the only record of which.
- **Bare `./extras/formatting.sh` (no args) prints usage and exits 0** — a real vacuous pass (again on 2026-11-10, where it was read as "tools missing"). Always pass `--since <base>`, `--check-only` or file arguments, and read what the tool printed — a check that cannot fail is not a check. Where the helpers are absent, the real C++ evidence is `git diff -U0 HEAD -- <file> | clang-format-diff-17 -p1`; for `.slang` test files, upstream CI's format job is the authority (clang-format reflows `//TEST` directive lines the repo keeps single-line).
- **Never discard its output.** `formatting.sh >/dev/null 2>&1` hides the missing-tool line, which is the only evidence C++ was skipped (#13880 shipped an over-long line this way). Before committing, diff each touched file: `clang-format <file> | diff <file> -`.
- **A type flag or explicit `.slang` paths are NOT a missing-tool bypass.** After `--modified` aborts on absent gersemi/clang-format/shfmt, a chained `--yaml -- <four .slang files>` ran prettier across the tree and dirtied 453 files/submodules (2026-12-08). Provision the tools, or stop before committing.
- **A pipe masks the real exit.** `formatting.sh ... | tail -3; echo $?` reports `tail`'s exit, not the script's. Capture the exit directly, or use `set -o pipefail`.
- **A broken pre-installed wrapper aborts before formatting** (e.g. `/workspace/agent/bin/gersemi` can't import its module → misleading "version too old"). Reinstall the tool.
- **clang-format must be 17.x, not "17-18".** `require_bin "clang-format" "17" "18"` treats the max as exclusive: `[17, 18)`. The repo/copilot docs saying "17-18" are wrong; 18.x fails. Install `clang-format==17.0.6` via pip/venv; the npm package ships v15 (rejects the repo `.clang-format`) — never use it.
- **clang-format is present only as `clang-format-17`, unsymlinked** (the fleet container shape). `formatting.sh` looks up bare `clang-format`, so it fails `require_bin` and exits 1 without formatting C++; a "fmt=0" read through a pipe proves nothing. Shim it: `ln -sf /usr/bin/clang-format-17 /tmp/cf17/clang-format`, then `PATH=/tmp/cf17:$PATH ./extras/formatting.sh --check-only --cpp`, or run `clang-format-17 -i` / `--dry-run --Werror` directly. With the shim, a full `--check-only` still exits 1 if gersemi/shfmt are absent; for C++ diff `clang-format-17 --style=file $f` per changed file. Guard an empty file list: `clang-format --dry-run $(git diff …)` with no files (tests-only commit) reads stdin forever.
- **An edit after a critique approve needs a fresh `mcp__codex__codex` round.** A `codex-reply` follow-up carries no developer-instructions, so the gate does not record it.
- **pip-installed tools vanish across a container restart** (`~/.local/bin` can be wiped). An earlier real green does not survive; after a restart run `clang-format --version` and an un-redirected `--check-only` before pushing.
- **Local gersemi/clang-format can flag pristine master.** A version/lark mismatch with CI makes `--check` a false positive; normalize-and-diff (format both master and head copies, diff the results) to isolate the PR's true delta. Never commit an `--in-place` reflow from a mismatched local tool — CI may reject it.
- **Never check one CMake file in isolation.** `formatting.sh --check-only --cmake -- <file>` hides the custom commands from gersemi and reports false diffs; run the whole-tree `--check-only --cmake` that CI runs.
- **A backup taken before a format run is stale.** Restore from the git index (`git checkout -- <path>`), not from `/tmp`.
- **In a shared base clone, scope everything.** Unscoped `formatting.sh --cpp` + `git add -A` absorbs sibling PRs' files; verify commit contents with `git diff --name-only HEAD^..HEAD`.

## The core failure mode: a green that measured nothing

When one of its four tools (`clang-format`, `gersemi`, `shfmt`, `prettier`) is absent or
out of range, `require_bin` prints one `This script needs <tool>, but it isn't in $PATH`
line per tool **on stderr**, sets `missing_bin`, and the script **exits 1** at the
`if [ "$missing_bin" ]` gate before formatting anything. We confirmed this by running
`--check-only --cpp` at `76a45e10c1` with only `clang-format-17` installed (rc=1), and the
gate is present at every commit back to 2026-08-04 ([re-measured 2026-11-03](../learnings/1793688350274-correction-slang-formatting-sh-exits-1-not-0-when-.md)). The earlier reports of
"exit 0 while checking nothing"
[on two containers](../learnings/1786424384200-slang-formatting-sh-check-only-exits-0-while-check.md)
and [on slang#12454](../learnings/1786424195348-formatting-sh-check-only-exits-0-when-its-tools-ar.md)
printed `exit=$?` after a pipe, which is the last stage's status — the plausible-negative
was the measurement, not the script. The durable rule is unchanged: a missing-tool line
means nothing was checked, so the gate requires **both** exit 0 **and** zero missing-tool
lines, with the script's status captured outside any pipe:

```bash
OUT=$(./extras/formatting.sh --check-only 2>&1); EXIT=$?
MISSING=$(printf '%s' "$OUT" | grep -c "but it isn't in \$PATH")
[ "$EXIT" -eq 0 ] && [ "$MISSING" -eq 0 ] && echo "green is real" || echo "inert or failing"
```

A stronger positive control is to confirm the `found clang-format <version>, required [17,
18)` line actually appears — its presence proves the version check ran, which proves the
tool was found
[per the two-container measurement](../learnings/1786424384200-slang-formatting-sh-check-only-exits-0-while-check.md).
This is the same "plausible-negative instrument" class as `xxd`-missing trailing-newline
probes and priority-yield CI conclusions; the generalization is: *before banking a green,
ask what the command prints in the state where it cannot work, and gate on a control that
must fire.*

A related but distinct false-green is the **broken wrapper abort**. On worktree containers a
pre-installed `/workspace/agent/bin/gersemi` shim whose Python can't `import gersemi` makes
the version gate print `found gersemi , required [0.21, 0.22)` / `gersemi version is too
old` and `exit 1` — a misleading exit code that reads like a format violation but means the
script *never ran a single formatter*
[reinstall gersemi](../learnings/1788370836461-formatting-sh-aborts-when-gersemi-wrapper-is-broke.md):

```bash
python3 -m pip install --break-system-packages "gersemi==0.21.0"   # → /home/node/.local/bin
export PATH="/home/node/.local/bin:$PATH"
```

Finally, the exit code can be masked by the *shell*, not the tool. Running
`./extras/formatting.sh --cpp --check-only 2>&1 | tail -3; echo "exit=$?"` reports `tail`'s
exit (0), not the script's — a real clang-format diff (a hand-wrapped `//` comment reflowed
to the `ColumnLimit`) slipped through a local pre-push check this way
[pipe masks exit](../learnings/1788327088692-formatting-sh-check-only-exit-code-is-masked-when-.md).
Capture the script's own exit directly (`> /tmp/fmt.log 2>&1; echo exit=$?`), or use
`set -o pipefail`. Both the gersemi and the pipe atoms independently converge on the same
rule: **never read `$?` after a pipe to judge `formatting.sh`.**

The bare no-args call is the cleanest instance of the whole class: `./extras/formatting.sh` with NO
arguments prints usage help and exits 0 (`if [ "$#" -eq 0 ]`), and "FMT=0, formatting clean" was
recorded several times across one fix chain while the script had checked nothing — a codex
CODE_REVIEW round caught it from the log contents. A check that cannot fail is not a check: read
what the tool actually printed before claiming it verified anything. In the fixer container the
formatting helpers are absent anyway (`--check-only --modified` exits 1 with "needs
clang-format/shfmt"), so the real evidence for C++ formatting is
`git diff -U0 HEAD -- <file> | clang-format-diff-17 -p1` (the diff driver is installed as
`clang-format-diff-17`); for `.slang` test files under `tests/`, clang-format naively reflows
`//DIAGNOSTIC_TEST`/`//TEST` directive lines that the repo convention keeps single-line and over
100 columns, so upstream CI's format job is the authority for those files
([formatting.sh no-args is a silent no-op — verify the detector, not the exit code](../learnings/1795183540075-formatting-sh-no-args-is-a-silent-no-op-verify-the.md)).

**Never chain a narrower invocation as a missing-tool bypass.** When `--modified` aborts on missing gersemi/clang-format/shfmt, the remedy is provisioning, not a type flag: on 2026-12-08 in wt-slang-14912, `./extras/formatting.sh --yaml -- <four .slang files>` unexpectedly ran prettier across the tree and dirtied 453 files/submodules (no tool in the script formats `.slang`, so the explicit paths selected nothing the run could usefully format). Provision the required tools in an isolated environment and run the normal `./extras/formatting.sh --modified`; if they are unavailable, stop before committing rather than chaining another formatter invocation. For cleanup in an isolated worktree with a known-clean pre-format HEAD, preserve the intentional commit and restore only the accidental uncommitted edits ([formatting.sh is not safe as a missing-tool bypass](../learnings/1796707252256-slang-formatting-sh-is-not-safe-as-a-missing-tool-.md)).

## The clang-format version and delivery footguns

The version constraint is **17.x only**. `formatting.sh:203` calls
`require_bin "clang-format" "17" "18"` where `require_bin <name> <min> <max>` treats the max
as *exclusive* — it errors "version is too new" at anything ≥ 18, so the
`.github/copilot-instructions.md` phrasing "clang-format 17-18" is wrong and 18.x fails
[the version bound](../learnings/1786381193362-clang-format-for-slang-17-x-only-repo-docs-say-17-.md).
The reason 17.x specifically is required is that the repo `.clang-format` uses
`PackConstructorInitializers: NextLineOnly`, which older binaries cannot parse — the npm
`clang-format@1.8.0` package bundles clang-format **15.0.0** and errors on that option, so
it is worse than none
[reject the npm route](../learnings/1786540878336-clang-format-17-via-pip-when-absent-from-container.md).
The working install is the PyPI wheel, which bundles a real pinned LLVM binary. On a
PEP-668 system a venv or `pip --target` sidesteps `externally-managed-environment` without
`--break-system-packages`:

```bash
python3 -m venv /workspace/agent/.fmt-venv
/workspace/agent/.fmt-venv/bin/pip install 'clang-format==17.0.6'
export PATH="/workspace/agent/.fmt-venv/bin:$PATH"
```

Two caveats compound this. First, **these installs do not survive a container restart** — on
two containers the binary and the `clang_format` module were simply gone later the same day,
so an earlier real verification does not license a later citation; re-verify with the gate
every fresh session
[install vanishes across restart](../learnings/1786424384200-slang-formatting-sh-check-only-exits-0-while-check.md). The pip `--user` installs land in `~/.local/bin`, which a restart may wipe, and the
missing-tool line is the only signal: `./extras/formatting.sh --cpp --since origin/master >/dev/null 2>&1`
returns quietly, so commits made after a restart can go out unformatted with nothing seen. Before
committing, run `export PATH=$HOME/.local/bin:$PATH; clang-format --version` (reinstall with
`pip install clang-format==17.0.6 --break-system-packages`), and before pushing run
`./extras/formatting.sh --cpp --since origin/master --check-only` with its output NOT redirected. The
same applies to other `/tmp` scratch (benchmarks, explanation sources), which does not survive a
week; keep anything needed again under `/workspace/agent/reports/`
[After a container restart, pip-installed clang-format can be gone and `formatting.sh >/dev/null 2>&1` silently formats nothing](../learnings/1794012449331-after-a-container-restart-pip-installed-clang-form.md).
Second, clang-format is frequently **already present but unsymlinked** — the binary lives at
`/usr/bin/clang-format-17` (and `/usr/lib/llvm-17/bin/clang-format`) but not as bare
`clang-format`, so `formatting.sh` skips C++ and prints a false "needs clang-format". Don't
conclude formatting is impossible; shim it into a writable dir (`/usr/local/bin` is not
writable and sudo is blocked) so the script itself runs, or run the binary directly
[clang-format-17 present, unsymlinked](../learnings/1788909076727-clang-format-17-present-but-not-symlinked-delivery.md),
[shim clang-format-17 as `clang-format`](../learnings/1790692417192-formatting-sh-needs-a-clang-format-binary-name-shi.md):

```bash
mkdir -p /tmp/cf17 && ln -sf /usr/bin/clang-format-17 /tmp/cf17/clang-format
PATH=/tmp/cf17:$PATH ./extras/formatting.sh --check-only --cpp       # the script, unmodified
/usr/bin/clang-format-17 -i source/slang/foo.cpp                    # or: reflow in place
/usr/bin/clang-format-17 --dry-run --Werror source/slang/foo.cpp    # or: exit 0 = clean
```

This unsymlinked-`clang-format-17` state has now been measured on multiple prod containers (again on
the `slang-fixer` container: bare `clang-format` absent from `$PATH`, `/usr/bin/clang-format-17` =
v17.0.6 present, matching the pinned 17.x) — treat it as the *expected* container shape, not a one-off,
and run `clang-format-17 -i --style=file <file>` / `clang-format-17 --style=file --dry-run -Werror
<file>` directly. Two adjacent no-op traps travel with it: bare `./extras/formatting.sh` with no args
prints usage and no-ops, and `gersemi`/`shfmt` are typically absent too (so CMake/shell formatting is
silently skipped — only touch those files if you can format them), while `prettier` IS present for
md/yaml/json
([clang-format-17 present but bare clang-format absent — `formatting.sh` silently skips C++](../learnings/1788947866097-clang-format-absent-but-clang-format-17-present-ba.md)).
It recurred on the `slang-fixer` container for #13332: `formatting.sh; echo $?` returned 0 having
formatted nothing (a bare call takes the usage path, which exits 0 before any tool check), and a peer reviewer caught a line that `clang-format-17` would have joined. Two
refinements follow. With the shim in place, `--check-only` still returns rc 1 because gersemi and
shfmt are missing, so for C++ use a direct per-file diff, which needs no shim at all; and a `/tmp`
shim dir vanishes on container restart, so keep it under `/workspace/agent/`
[formatting.sh exits 0 without formatting when only clang-format-17 is installed](../learnings/1790719063408-extras-formatting-sh-exits-0-without-formatting-wh.md),
[bare formatting.sh prints usage and exits 0](../learnings/1790714053699-slang-test-from-a-bindir-binary-copy-fails-31-cuda.md).
The same container shape recurred in the prod fixer container on 2026-11-10 (only `/usr/bin/clang-format-17`, no gersemi or shfmt): a bare run printed usage and exited **0** with nothing formatted, which reads like a pass. The run that worked was `mkdir -p /tmp/fmtbin && ln -sf /usr/bin/clang-format-17 /tmp/fmtbin/clang-format && PATH=/tmp/fmtbin:$PATH ./extras/formatting.sh --cpp --since origin/master`, which prints `found clang-format 17.0.6` and then `Formatting cpp files...`; without `--cpp` the run stops at the missing gersemi/shfmt. Gate on those lines, not the exit code, and on `found clang-format` above all, since [[wiki/concepts/slang-tooling-formatting-lint.md]] records `Formatting cpp files...` printing with clang-format absent [formatting.sh exits 0 and formats nothing when tools are missing](../learnings/1794280804308-extras-formatting-sh-exits-0-and-formats-nothing-w.md).
The trap keeps shipping defects: on #13654 a doc comment over 100 columns passed the silent run,
on #13679 an unformatted hunk was committed after a plain "fmt=0" check, and on #13880 (at
`9d73660`) one over-long line reached CI's check-formatting job because the script had been run as
`./extras/formatting.sh >/dev/null 2>&1`, which discards the only signal that C++ was skipped.
It happened again on 2026-10-28: a full run sent to /dev/null left `slang-lower-to-ir.cpp` with
lines over 100 columns in a commit (a `/code-review` pass caught them), while `--cpp`, or
`--check-only` with its exit code checked, did format the file. So diff every touched file before
committing (`clang-format <file> | diff <file> -`). The pinned tools need the workspace tool shims ahead of the wrapper dir on PATH —
`PATH=/workspace/agent/.fmt-venv/bin:/workspace/agent/bin:$PATH ./extras/formatting.sh --check-only`
— because gersemi imports only from a venv `bin` (`/workspace/agent/.fmt-venv/bin`; the copy in
`bin/` lacks its module; an earlier container shape used `/workspace/agent/tools/gersemi-venv/bin`),
and without the PATH the script dies on "needs shfmt/gersemi, but it isn't in $PATH" before checking
anything. Two adjacent rules from the same measurement: `/tmp/opencode` can be permission-denied
mid-session, so put temp outputs under `/workspace/agent/scratch/`; and codex-reply follow-up
rounds do NOT record toward the critique gate — every gate-required stage needs a fresh
`mcp__codex__codex` call
([formatting.sh tool PATH in slang-fixer container](../learnings/1795192291256-formatting-sh-tool-path-in-slang-fixer-container.md),
[full formatting.sh run left a committed C++ file unformatted](../learnings/1793207048530-slang-formatting-sh-full-run-can-leave-a-committed.md)).
The CMake arm has a scoping trap of its own: `--cmake --since master` passes only the changed files
to gersemi `--definitions`, which can reformat unrelated files differently, so run `--cmake` on
the full tree [formatting.sh --cmake --since master](../learnings/1793228740752-cmake-detect-a-dependency-s-transitive-link-via-in.md).
The build-log advice to redirect output to `/dev/null` does not apply here: **never discard
formatting.sh output**, because the missing-tool line is the whole verdict. Gate on the shimmed
`--cpp` run (e.g. `PATH=/tmp/fmtbin:$PATH ./extras/formatting.sh --cpp --modified`) or on a direct
`clang-format-17 --dry-run --Werror` over the changed `.cpp`/`.h` files, and check that file list
is non-empty first: with no file arguments (a tests-only commit) clang-format reads stdin and never
returns
([formatting.sh silently skips clang-format when only clang-format-17 is on PATH](../learnings/1793115298801-slang-formatting-sh-silently-skips-clang-format-wh.md),
[.hlsl tests gitignored; formatting.sh shim with `--cpp --modified`](../learnings/1793143062366-slang-tests-hlsl-files-are-gitignored-diagnostic-c.md)):

```bash
for f in $(git diff --name-only BASE..HEAD -- '*.cpp' '*.h'); do
  clang-format-17 --style=file "$f" | diff -q - "$f"; done
```

The same atoms record a coworker-runtime interaction worth knowing: after a codex OUTPUT_REVIEW
`approve`, **any** further edit — even a comment-only clang-format reflow — invalidates the
`### Attested` hashes and the `gate-critique-on-deliver` hook blocks the report send
[delivery-gate re-hash](../learnings/1788909076727-clang-format-17-present-but-not-symlinked-delivery.md).
The re-attest must be a **fresh `mcp__codex__codex` call with the canonical `/codex-critique`
block**: a `codex-reply` on the same threadId carries no developer-instructions, so the gate
prints "Critique round NOT recorded" and the block stands (this supersedes the older atom's
"`codex-reply` to re-attest" step). The working sequence is: edit → fresh codex OUTPUT_REVIEW →
commit and push so HEAD matches the reviewed worktree → then send
[codex-reply is not recorded](../learnings/1790692417192-formatting-sh-needs-a-clang-format-binary-name-shi.md).

## Distinguishing PR drift from pre-existing drift (version mismatch)

A locally pip-installed formatter can disagree with CI's pinned version and flag *unmodified
master* files. `gersemi==0.21.0` reports "would be reformatted" on pristine
`source/standard-modules/{neural,experimental}/CMakeLists.txt` — unchanged on master, and
master CI is green — because the local gersemi's lark version differs from CI's. A bare
`gersemi --check` verdict is therefore a false positive
[gersemi flags pristine master](../learnings/1788904511298-gersemi-0-21-0-flags-pristine-slang-master-normali.md).
Two things matter: invoke gersemi *faithfully* (the way `formatting.sh` does —
`--no-warn-about-unknown-commands --definitions <all cmake files>`, since without
`--definitions` it warns `unknown command 'glob_append'` from `cmake/Glob.cmake` and
misformats); and **normalize-and-diff** — `gersemi --in-place` a copy of the master version
and a copy of the head version with the same definitions, then `diff` the results. If the
only difference is the PR's intended additions, the PR introduces no drift of its own.
`formatting.sh` itself produces the same false positive when given one file:
`./extras/formatting.sh --check-only --cmake -- source/slang-core-module/CMakeLists.txt`
flagged 27 "would be reformatted" lines outside the PR's hunk, and the same lines show on
unmodified master. The script passes `--definitions "${files[@]}"`, so with a single file
gersemi never sees the custom commands in `cmake/*.cmake` (`slang_add_target` and others) and
reformats their calls as generic ones. The whole-tree `./extras/formatting.sh --check-only
--cmake` is what CI's `check-formatting.yml` runs, and it exits 0. So check CMake formatting
with the whole-tree run, or compare a single-file result against master
[single-file gersemi false diffs](../learnings/1791784450911-slang-formatting-sh-on-a-single-cmake-file-reports.md).
The same atom records an unrelated build trap: in a Linux ASan build
(`SLANG_ENABLE_ASAN=ON`) the ASan-built `slang-fiddle` fails the `.fiddle.stamp` step on
LeakSanitizer leaks, and `slang-capability-generator` can spin on
`AddressSanitizer:DEADLYSIGNAL` (ninja grew to about 9 GB). Build with
`ASAN_OPTIONS=detect_leaks=0`, as `ci-slang-sanitizer.yml:144` does, and with a timeout. The
same pattern applies to clang-format: pip `clang-format==17.0.6` reported a pre-existing
`#include`-order "violation" on `slang-end-to-end-request.cpp` that is identical on master.
**Never** run `formatting.sh --cmake --in-place` with a mismatched local gersemi and commit
it — it re-wraps pre-existing lines CI leaves alone and can make CI reject the result; let
CI's pinned formatter arbitrate. (For markdown/prettier, the analogous drift and its
scope-your-delta remedy are covered in the markdown/generated-docs page.)

## Backups and shared-clone scoping

Two more footguns bite during the mechanical work of formatting. First, the classic
revert-drill (`cp file /tmp/backup` → mutate → measure → `cp /tmp/backup file`) is **unsafe
once clang-format has run between the backup and the restore**: the backup holds the
pre-format text, so restoring it silently reintroduces unformatted code that `--check-only`
rejects — after you have "restored and verified". Restore from the git index instead
(`git checkout -- <path>`), and require an empty `git diff -- <path>` as proof the restore
was byte-exact
[stale backup, restore from index](../learnings/1786451954550-after-formatting-an-earlier-file-backup-is-stale-r.md).
That atom also flags a companion trap: a bare occurrence count (`grep -c isBeingChecked`
gave 2 vs 3) conflates your edits with the file's pre-existing content — locate occurrences
with `grep -n` before concluding a count difference means a lost edit.

Second, in a **shared base clone** where many fixers hold sibling in-flight work, an unscoped
`./extras/formatting.sh --cpp` reformats *every* changed C++ file in the worktree — pulling a
sibling's uncommitted edit under your name — and `git add -A` then stages it into your amend.
On slang#12633 this absorbed `prelude/slang-cuda-prelude.h` and a `tests/cuda/*` file from an
unrelated PR
[unscoped formatting + git add -A](../learnings/1787313410877-shared-base-clone-unscoped-formatting-sh-git-add-a.md).
The dangerous part is that the *wrong verification masks it*: a two-dot
`git diff --name-only origin/master..HEAD` can cancel the stray files out, showing a clean
4-file list while the commit actually holds 6. The authoritative checks are
`git diff --name-only HEAD^..HEAD` (the commit's true contents) and the three-dot
`origin/master...HEAD` (what GitHub's "Files changed" shows). Scope formatting to your own
files (run clang-format directly on them, or only touch what `--check-only` flags among
yours), avoid bare `git add -A`, and evict a stray file by restoring it to the commit's
parent (`git restore --source=HEAD^ ...`), never `git checkout origin/master -- <file>`
(origin/master may have advanced, reintroducing it as a spurious modification).

**`extras/formatting.sh` is inert inside coworker containers** — clang-format, gersemi and shfmt are absent from PATH and the script exits 0 without erroring, so a pre-commit formatting run is theater: a 101-column line passed exactly this way and reddened the check-formatting CI job (caught by a codex critique round, not by the script). Verify column compliance with `awk 'length > 100' <changed-files>` before every push from a container; the CI check-formatting job is the only real gate (scope: confirmed in the slang-fixer container, unverified elsewhere) ([formatting.sh is inert in this container](../learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md), [extras/formatting.sh is inert in coworker containers — CI check-formatting is the real gate](../learnings/1796268306671-extras-formatting-sh-is-inert-in-coworker-containe.md)).

**Source learnings (27):**
- [formatting.sh no-args is a silent no-op — verify the detector, not the exit code](../learnings/1795183540075-formatting-sh-no-args-is-a-silent-no-op-verify-the.md) — repeated "FMT=0" false greens caught only by codex CODE_REVIEW; evidence = `git diff -U0 | clang-format-diff-17 -p1`; CI format job is authority for `.slang` directive lines
- [formatting.sh tool PATH in slang-fixer container](../learnings/1795192291256-formatting-sh-tool-path-in-slang-fixer-container.md) — `PATH=/workspace/agent/.fmt-venv/bin:/workspace/agent/bin` (gersemi imports only from the venv bin); `/tmp/opencode` can deny — use `/workspace/agent/scratch/`; codex-reply rounds don't record toward the critique gate
- [Correction: formatting.sh exits 1 (not 0) when a required formatter is missing](../learnings/1793688350274-correction-slang-formatting-sh-exits-1-not-0-when-.md) — measured rc=1 at 76a45e10c1; bare call is the exit-0 case; earlier exit-0 reads were pipe status
- [clang-format for slang: 17.x ONLY (repo docs say 17-18 and are wrong) — install via venv](../learnings/1786381193362-clang-format-for-slang-17-x-only-repo-docs-say-17-.md) — The `[17,18)` bound, the PEP-668 venv install, and two positive-control traps (`--check-only` exit 0 masks a silent no-op; type flags narrow the file set to 5 extensions).
- [formatting.sh --check-only exits 0 when its tools are missing — a green that checked nothing](../learnings/1786424195348-formatting-sh-check-only-exits-0-when-its-tools-ar.md) — On slang#12454 all four formatters were absent; the grep-for-missing-tool-lines gate, plus the same-session `xxd`-missing false negative.
- [slang formatting.sh --check-only EXITS 0 WHILE CHECKING NOTHING — and pip clang-format vanishes across a restart](../learnings/1786424384200-slang-formatting-sh-check-only-exits-0-while-check.md) — Two-container measurement; the require-both-exit-0-and-zero-missing gate; the `[17,18)` bound; the install disappearing later the same day.
- [After formatting, an earlier file backup is STALE — restore from the git index, not /tmp](../learnings/1786451954550-after-formatting-an-earlier-file-backup-is-stale-r.md) — The revert-drill breaks once clang-format runs between backup and restore; use `git checkout --` + empty-diff proof; bare occurrence counts conflate your edits with existing code.
- [clang-format 17 via pip when absent from container](../learnings/1786540878336-clang-format-17-via-pip-when-absent-from-container.md) — PyPI wheel is a real LLVM binary; npm package ships v15 which rejects the repo `.clang-format` (`PackConstructorInitializers: NextLineOnly`); `pip --target` keeps it workspace-local.
- [Shared base clone: unscoped formatting.sh + git add -A absorbs sibling files](../learnings/1787313410877-shared-base-clone-unscoped-formatting-sh-git-add-a.md) — Two-dot diff masks stray files; verify with `HEAD^..HEAD` / three-dot; evict via `git restore --source=HEAD^`, never `git checkout origin/master --`.
- [formatting.sh --check-only exit code is masked when piped to tail/head](../learnings/1788327088692-formatting-sh-check-only-exit-code-is-masked-when-.md) — `$?` after a pipe is the last stage's; a real clang-format comment-reflow diff slipped through; capture exit directly or `set -o pipefail`.
- [formatting.sh aborts when gersemi wrapper is broken — reinstall it](../learnings/1788370836461-formatting-sh-aborts-when-gersemi-wrapper-is-broke.md) — A broken `/workspace/agent/bin/gersemi` shim gives a misleading exit-1; reinstall via pip; symlink `clang-format-17`; a `.slang`-only change needs no formatter but still a clean exit.
- [gersemi 0.21.0 flags pristine slang master — normalize-and-diff to isolate the PR's true CMake delta](../learnings/1788904511298-gersemi-0-21-0-flags-pristine-slang-master-normali.md) — Local lark mismatch flags unchanged master; pass full `--definitions`; format-both-and-diff; don't commit an `--in-place` reflow from a mismatched tool.
- [clang-format-17 present but not symlinked; delivery-gate re-hashes after comment reflow](../learnings/1788909076727-clang-format-17-present-but-not-symlinked-delivery.md) — Binary at `/usr/bin/clang-format-17` unsymlinked → false "needs clang-format"; run directly; a comment >100 cols fails CI; a post-approve edit re-arms the codex attest gate.
- [clang-format-17 present but bare clang-format absent — formatting.sh silently skips C++ (slang-fixer container)](../learnings/1788947866097-clang-format-absent-but-clang-format-17-present-ba.md) — recurs across prod containers; run `clang-format-17 -i --style=file`; bare no-args no-ops; gersemi/shfmt also absent, prettier present.
- [formatting.sh needs a bare `clang-format` name — shim clang-format-17 via a /tmp symlink; codex-reply rounds are not recorded by the critique gate](../learnings/1790692417192-formatting-sh-needs-a-clang-format-binary-name-shi.md)
- [extras/formatting.sh exits 0 without formatting when only clang-format-17 is installed (#13332)](../learnings/1790719063408-extras-formatting-sh-exits-0-without-formatting-wh.md) — shim or per-file `clang-format-17 --style=file | diff -q`; `--check-only` rc 1 from missing gersemi/shfmt
- [slang-test from a -bindir binary copy fails ~31 CUDA/OptiX tests](../learnings/1790714053699-slang-test-from-a-bindir-binary-copy-fails-31-cuda.md) — formatting aside: bare `formatting.sh` prints usage and exits 0; keep scratch out of `/tmp`
- [slang formatting.sh on a single CMake file reports false gersemi diffs; use the whole-tree --cmake run](../learnings/1791784450911-slang-formatting-sh-on-a-single-cmake-file-reports.md) — `--definitions` gets only the one file; ASan builds need `ASAN_OPTIONS=detect_leaks=0`
- [slang formatting.sh silently skips clang-format when only clang-format-17 is on PATH](../learnings/1793115298801-slang-formatting-sh-silently-skips-clang-format-wh.md) — exits 0 anyway; `>/dev/null 2>&1` hid the skip; #13679 committed an unformatted hunk, #13880 failed check-formatting; shim or `clang-format-17 --dry-run --Werror`; guard an empty file list (stdin hang)
- [Slang tests: .hlsl files are gitignored; diagnostic carets align to the call paren](../learnings/1793143062366-slang-tests-hlsl-files-are-gitignored-diagnostic-c.md) — formatting aside: shim then `formatting.sh --cpp --modified`
- [Slang formatting.sh full run can leave a committed C++ file unformatted — diff-check per file](../learnings/1793207048530-slang-formatting-sh-full-run-can-leave-a-committed.md) — `clang-format <file> | diff <file> -`; pinned-tool PATH with the gersemi venv
- [CMake: detect a dependency's transitive link via INTERFACE_LINK_LIBRARIES (also: `--cmake --since master` trap)](../learnings/1793228740752-cmake-detect-a-dependency-s-transitive-link-via-in.md) — gersemi `--definitions` sees only changed files; run `--cmake` on the full tree
- [restart wipes ~/.local/bin clang-format; a redirected formatting.sh then formats nothing silently; check `clang-format --version` + un-redirected --check-only](../learnings/1794012449331-after-a-container-restart-pip-installed-clang-form.md)
- [extras/formatting.sh exits 0 and formats nothing when tools are missing](../learnings/1794280804308-extras-formatting-sh-exits-0-and-formats-nothing-w.md) — prod fixer 2026-11-10: bare run = usage + exit 0; shim + `--cpp --since origin/master`; check `found clang-format 17.0.6` / `Formatting cpp files...`
- [formatting.sh is inert in this container](../learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md) — tools absent from PATH, exit 0 theater; awk length check before push
- [extras/formatting.sh is inert in coworker containers — CI check-formatting is the real gate](../learnings/1796268306671-extras-formatting-sh-is-inert-in-coworker-containe.md) — #14220: 101-col line cost a fix round (6462af1 wraps only)
- [Slang formatting.sh is not safe as a missing-tool bypass](../learnings/1796707252256-slang-formatting-sh-is-not-safe-as-a-missing-tool-.md) — `--yaml -- <.slang files>` after a missing-tool abort ran prettier tree-wide (453 files dirtied); provision the tools or stop
