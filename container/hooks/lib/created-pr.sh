# shellcheck shell=bash
# The one place that decides that a Bash command created a pull request, and which one.
# Sourced by pr-auto-map.sh (PR mapping and the explanation reminder) and gate-pr-size.sh
# (the size warning), so both hooks act on the same PRs.

# is_pr_create COMMAND: succeed when COMMAND creates a PR: `gh pr create`, or a POST to the
# bare /pulls route (`/pulls/<n>/…` is a comment or review on an existing PR, not a creation).
is_pr_create() {
  case "$1" in *"gh pr create"*) return 0 ;; esac
  grep -qE '(POST|post).*(/repos/|api\.github).*/pulls([^/[:alnum:]]|$)' <<< "$1" \
    || grep -qE '(/repos/|api\.github).*/pulls([^/[:alnum:]]|$).*(POST|post)' <<< "$1"
}

# created_pr_url RESPONSE: print the PR URL (https://github.com/<owner>/<repo>/pull/<n>) in
# RESPONSE, the tool response as text: the first such URL (gh prints it), else the
# `.html_url` of the JSON a curl POST prints. Prints nothing when there is none.
created_pr_url() {
  local url
  url=$(grep -oE 'https://github\.com/[^/"]+/[^/"]+/pull/[0-9]+' <<< "$1" | head -n 1 || true)
  if [ -z "$url" ]; then
    url=$(jq -r '.html_url // empty' <<< "$1" 2>/dev/null | grep -oE 'https://github\.com/[^/]+/[^/]+/pull/[0-9]+' | head -n 1 || true)
  fi
  printf '%s' "$url"
}
