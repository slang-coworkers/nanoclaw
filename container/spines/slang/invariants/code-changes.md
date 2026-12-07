### Code-change rules

- **Work from a current checkout:** confirm the worktree is at the PR branch / `origin` HEAD (`git fetch && git log -1`, rebase if behind) and read files at their present state; a stale copy is the most common source of wrong claims.
- **Tests are contract:** never delete or silence a failing `tests/` test without evidence it was wrong. Every fix or feature ships with a `.slang` test file under `tests/`.
- **Per-commit hygiene:** run `./extras/formatting.sh` before every commit. Never include "Claude" or AI-tool attribution in commit messages or PR bodies — upstream policy.
- **One PR, one problem:** a fix, a new restriction and an extension are separate PRs. A breaking change waits for a maintainer decision; it then carries `pr: breaking change`, every other PR `pr: non-breaking` (the repository's exact label names; the fix workflow applies them).
- **Replies to reviewers:** state only what you tested or read at the current head. Do what the reviewer asked and what the reply promises. Asked to split or re-stage a PR, push the staged PRs or report the blocker.
