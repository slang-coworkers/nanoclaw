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

# created_pr_url RESPONSE [COMMAND] [CWD]: print the URL (https://github.com/<owner>/<repo>/pull/<n>)
# of the PR that COMMAND created. RESPONSE is the tool response as text: its first such URL (gh
# prints it), else the `.html_url` of the JSON a curl POST prints, else, for a `gh pr create`,
# the PR that GitHub lists for its head branch (created_pr_lookup). Prints nothing when there is none.
created_pr_url() {
  local url
  url=$(grep -oE 'https://github\.com/[^/"]+/[^/"]+/pull/[0-9]+' <<< "$1" | head -n 1 || true)
  if [ -z "$url" ]; then
    url=$(jq -r '.html_url // empty' <<< "$1" 2>/dev/null | grep -oE 'https://github\.com/[^/]+/[^/]+/pull/[0-9]+' | head -n 1 || true)
  fi
  if [ -z "$url" ] && [ -n "${2:-}" ]; then
    url=$(created_pr_lookup "$2" "${3:-}")
  fi
  printf '%s' "$url"
}

# created_pr_lookup COMMAND [CWD]: print the URL of the open PR on the head branch of a
# `gh pr create` COMMAND. It serves a create whose output never reached the tool response: in
# `gh pr create … 2>&1 | tail -2` the last two lines can be a gh notice instead of the URL.
# The head is the command's `--head [owner:]branch`, else the branch checked out where the
# command ran (its last `cd DIR`, else CWD); the repo is `-R/--repo`, else the one gh resolves
# there, as for the create. Only literal values count: a shell expansion, a gh failure or the
# 4 s cap prints nothing. The cap keeps pr-auto-map.sh inside its 5 s hook timeout.
created_pr_lookup() {
  local cmd="$1" dir="${2:-.}" args head="" repo="" owner="" branch cd_to re
  local q="[\"']?" v="([^\"'[:space:];&|)]+)"
  case "$cmd" in *"gh pr create"*) ;; *) return 0 ;; esac
  args=" ${cmd#*gh pr create}"
  re="[[:space:]](--head|-H)[[:space:]=]+$q$v"
  if [[ $args =~ $re ]]; then head="${BASH_REMATCH[2]}"; fi
  re="[[:space:]](--repo|-R)[[:space:]=]+$q$v"
  if [[ $args =~ $re ]]; then repo="${BASH_REMATCH[2]}"; fi
  cd_to=$(grep -oE "(^|[;&|(])[[:space:]]*cd[[:space:]]+$q[^\"';&|()[:space:]]+" <<< "${cmd%%gh pr create*}" \
    | tail -n 1 | sed -E "s/^.*cd[[:space:]]+[\"']?//" || true)
  case "$head$repo$cd_to" in *'$'* | *'`'*) return 0 ;; esac
  case "$cd_to" in '') ;; '~'*) dir="$HOME${cd_to#\~}" ;; /*) dir="$cd_to" ;; *) dir="$dir/$cd_to" ;; esac
  case "$head" in *:*) owner="${head%%:*}" ;; esac
  branch="${head#*:}"
  [ -n "$branch" ] || branch=$(git -C "$dir" branch --show-current 2>/dev/null || true)
  [ -n "$branch" ] || return 0
  # Without -R, gh reads the repo from the git remotes of the directory it runs in.
  (cd "$dir" 2>/dev/null || [ -n "$repo" ] || exit 0
    timeout 4 gh pr list --head "$branch" ${repo:+--repo "$repo"} --json url,headRepositoryOwner) 2>/dev/null \
    | jq -r --arg o "$owner" '[.[] | select($o == "" or ((.headRepositoryOwner.login // "")
        | ascii_downcase) == ($o | ascii_downcase))][0].url // empty' 2>/dev/null \
    | grep -oE '^https://github\.com/[^/]+/[^/]+/pull/[0-9]+$' | head -n 1 || true
}
