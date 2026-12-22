#!/usr/bin/env bash
# Ask the group's decision model what work a GitHub issue or pull request lets the bot do
# (workflow stand-down, choice question bot_work: stand_down, limit or go_ahead), through decide.sh.
#
#   stand-down.sh <owner/repo> <number> [<current outcome>]   read the live thread with gh, ask
#   stand-down.sh --request    print the request for {"issue": <issue>, "comments": [<comment>]} on stdin
#
# Only an explicit ask by a person, or the no-bot label, holds the bot back. A person can keep the
# bot off a thread (stand_down) or let it help while ruling out a kind of work, such as a fix pull
# request (limit). The question spells out the near misses (an assignee, a plan, a maintainer
# author), because those are what an agent tends to read as a hold. The state keeps the body, the
# first 5 and the last 25 comments, each without HTML comments and cut in the middle to a bounded
# length (an ask often closes a long text), so one request stays small on any thread.
set -u

INSTRUCTIONS='The state is a GitHub issue or pull request as it is now: labels, assignees, milestone, author, body and comments, oldest first. bot is true for an account that is a bot, such as this project'"'"'s own nv-slang-bot. A long text is cut in the middle.
Say what work the people on this thread let the bot do now. Only the no-bot label or an explicit ask written by a person about this thread holds the bot back. Read the comments in order: an ask stays in force until a later comment by the asker or a maintainer asks the bot to do work on this thread or says it may go ahead, or until the bot-fix label is added. Comments by bots neither make nor withdraw an ask, so a bot'"'"'s own note that it is standing down, holding or waiting is no ask. When a stand-down and a limit are both in force, answer stand_down.'

CRITERIA='{
"stand_down": "The no-bot label, or a person asks the bot, the bots or automation to stay off this issue or pull request: do not triage, fix, review or comment; stop working on or responding to it; put it on hold or hold off for now; leave it to people. Also a person who takes the work back from the bot: closes or drops the bot'"'"'s pull request to fix it by hand, or says they will do the work themselves because they do not want or trust the bot'"'"'s work on it.",
"limit": "A person lets the bot work on this thread but rules out a kind of work, for example: reproduce or analyse it but do not open a fix pull request; share thoughts but do not make a pull request; triage only, no fix yet; comment but do not push.",
"go_ahead": "No stand-down or limit is in force. This includes: an assignee, a reassignment or a self-assignment, even seconds after filing; a milestone; an author who is a maintainer, member or collaborator; a closed thread; a plan, fix direction or design in the body; a tracking or umbrella title; someone saying they are working on it, will look into it or will send a fix, without asking the bot to stay off; criticism of a bot comment or a bot pull request, or a person asking the bot to try another direction; an ask that was withdrawn; an open or merged pull request that fixes it; a bot already working on it or a bot'"'"'s note that it is standing down; a person asking the bot to do work; an ask aimed at a person, or about another issue; and anything a bot wrote."
}'

request() {
  jq -c --arg q "$INSTRUCTIONS" --argjson criteria "$CRITERIA" '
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
       questions: {bot_work: {type: "choice", instructions: $q, criteria: $criteria}}}'
}

if [ "${1:-}" = --request ]; then request; exit 0; fi
[ $# -ge 2 ] || { echo "usage: stand-down.sh <owner/repo> <number> [<current>]" >&2; exit 2; }
set -o pipefail
# The thread goes through pipes, never an argument, since a long thread outgrows an argument's limit.
THREAD=$({ timeout 30 gh api "repos/$1/issues/$2" && timeout 60 gh api --paginate "repos/$1/issues/$2/comments?per_page=100"; } |
  jq -cs '{issue: .[0], comments: (.[1:] | add // [])}') || exit 0
printf '%s' "$THREAD" | request | bash "$(dirname "${BASH_SOURCE[0]}")/decide.sh" stand-down "${3:-}" "$1#$2"
