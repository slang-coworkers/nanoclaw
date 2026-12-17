#!/usr/bin/env bash
# Ask the group's decision model whether a GitHub issue or pull request explicitly asks the
# bot to stay off it (workflow stand-down, question asked_to_stay_off), through decide.sh.
#
#   stand-down.sh <owner/repo> <number> [<current outcome>]   read the live thread with gh, ask
#   stand-down.sh --request    print the request for {"issue": <issue>, "comments": [<comment>]} on stdin
#
# Only an explicit stand-down holds the bot back: the no-bot label, or a person asking it to stay
# off. The question spells out the near misses (an assignee, a plan, a maintainer author), because
# those are what an agent tends to read as a hold. The state keeps the body, the first 5 and the
# last 25 comments, each without HTML comments and cut in the middle to a bounded length (an ask
# often closes a long text), so one request stays small on any thread.
set -u

INSTRUCTIONS='The state is a GitHub issue or pull request as it is now: labels, assignees, milestone, author, body and comments, oldest first. bot is true for an account that is a bot, such as this project'"'"'s own nv-slang-bot. A long text is cut in the middle.
Answer yes only when the thread holds an explicit stand-down that is still in force: the no-bot label, or the body or a comment written by a person that explicitly asks the bot, the bots or automation to stay off this issue or pull request (for example: do not triage, do not fix, do not review, do not comment, stop working on or responding to this, leave this to people).
An ask stays in force until a later comment by the asker or a maintainer asks the bot to do work on this thread or says it may go ahead, or until the bot-ok label is added. Comments by bots neither make nor withdraw a stand-down.
Answer no for everything else, including: an assignee or a self-assignment, even seconds after filing; a milestone; an author who is a maintainer, member or collaborator; a plan, fix direction or design in the body; a tracking or umbrella title; someone saying they are working on it or will send a fix, without asking the bot to stay off; an open or merged pull request that fixes it; a bot already working on it; criticism of a bot comment or a bot pull request without an ask to stop; an ask aimed at a person, or about another issue; and anything a bot wrote.'

request() {
  jq -c --arg q "$INSTRUCTIONS" '
    def who: {login: .user.login, association: .author_association,
              bot: (.user.type == "Bot" or (.user.login // "" | test("(\\[bot\\]|-bot)$")))};
    def cut($n): (. // "") | gsub("<!--[\\s\\S]*?-->"; "")
      | if length > $n then .[0:($n * 2 / 3 | floor)] + " [...] " + .[length - ($n / 3 | floor):] else . end;
    .comments as $c
    | {state: ((.issue | who + {
         kind: (if .pull_request then "pull request" else "issue" end), title, state,
         labels: [.labels[]? | if type == "object" then .name else . end],
         assignees: [.assignees[]?.login], milestone: .milestone.title?, body: (.body | cut(4000))})
       + {comments_total: ($c | length),
          comments: [$c | if length > 30 then .[:5] + .[-25:] else . end
                     | .[] | who + {at: .created_at, body: (.body | cut(1200))}]}),
       questions: {asked_to_stay_off: {type: "noul", instructions: $q}}}'
}

if [ "${1:-}" = --request ]; then request; exit 0; fi
[ $# -ge 2 ] || { echo "usage: stand-down.sh <owner/repo> <number> [<current>]" >&2; exit 2; }
set -o pipefail
# The thread goes through pipes, never an argument, since a long thread outgrows an argument's limit.
THREAD=$({ timeout 30 gh api "repos/$1/issues/$2" && timeout 60 gh api --paginate "repos/$1/issues/$2/comments?per_page=100"; } |
  jq -cs '{issue: .[0], comments: (.[1:] | add // [])}') || exit 0
printf '%s' "$THREAD" | request | bash "$(dirname "${BASH_SOURCE[0]}")/decide.sh" stand-down "${3:-}" "$1#$2"
