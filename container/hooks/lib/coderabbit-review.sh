#!/usr/bin/env bash
# Request one CodeRabbit review of a PR the agent just created, by posting the comment
# `@coderabbitai review` on it. CodeRabbit skips PRs that a bot opens ("Review skipped. Bot
# user detected.") and names this command as the way to request a single review.
#
# Usage: coderabbit-review.sh OWNER/REPO NUMBER. pr-auto-map.sh starts it in the background
# with every stream on /dev/null, because the GitHub calls can take longer than the hook's
# timeout. It posts nothing in an evaluation group (overlay `eval-sandbox`), whose PRs go to
# an evaluation fork; on a repo without .coderabbit.yaml on its default branch, the sign that
# CodeRabbit reviews it; and on a PR that already has the comment, because the hook can see
# the same PR twice (`gh pr create` reports an existing PR's URL). A failure ends it unposted.
set -uo pipefail

REPO="$1" NUM="$2"
export CODERABBIT_COMMAND='@coderabbitai review'
[ "${EVAL_SANDBOX_ACTIVE:-}" = 1 ] && exit 0
[ -f "${OVERLAY_MARKER_DIR:-/workspace/agent}/.overlay-eval-sandbox" ] && exit 0

gh_api() { timeout 20 gh api "$@"; }

gh_api "repos/$REPO/contents/.coderabbit.yaml" --silent || exit 0
# shellcheck disable=SC2016  # $ENV is jq's environment object
POSTED=$(gh_api --paginate "repos/$REPO/issues/$NUM/comments" \
  --jq '.[] | select((.body | ascii_downcase | gsub("^\\s+|\\s+$"; "")) == $ENV.CODERABBIT_COMMAND) | .id') || exit 0
[ -z "$POSTED" ] || exit 0
gh_api "repos/$REPO/issues/$NUM/comments" -f body="$CODERABBIT_COMMAND" --silent
exit 0
