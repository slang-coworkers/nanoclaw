#!/usr/bin/env bash
# Ask the group's decision model how severe a GitHub issue is, as its reporter filed it (workflow
# issue-severity, score question severity: 0 no defect, 1 minor, 2 defect, 3 critical), through
# decide.sh.
#
#   issue-severity.sh <owner/repo> <number> [<current outcome>]   read the issue with gh, ask
#   issue-severity.sh --request    print the request for an issue object ({title, body}) on stdin
#
# The state is the title and the body, without HTML comments and cut in the middle to 4000
# characters. Labels, Issue Type and comments stay out, so the answer reads the report alone. The
# levels follow the repository's labels: regression marks critical; Missing Diagnostic, Diagnostic
# Output, UX and perf mark minor. The question was measured on shader-slang/slang issues only, so
# only those are asked; another project needs its own criteria and measurement. An issue with an
# empty body is not asked either, since the title alone was not measured.
set -u

INSTRUCTIONS='The state is a GitHub issue on the Slang shading-language compiler as its reporter filed it: title and body, a long body cut in the middle. Score how severe the problem it reports is for people who use Slang. Judge the behaviour the issue describes, not the tone of the report or how much work a fix takes.'

CRITERIA=$(cat <<'EOF'
["No defect in Slang: a feature request, enhancement, proposal, question, documentation, test, CI, build or cleanup task, or a problem in a GPU driver, a downstream tool or the reporter's own code.",
"Minor defect: an error or warning message that is missing, unclear or wrong; a crash or bad output only on invalid code; a usability, tooling or performance problem. Valid code still compiles to correct output.",
"Defect: valid code fails to compile, crashes the compiler, or compiles to wrong or invalid output on some feature, target or API, and no earlier Slang release handled it correctly.",
"Critical: a regression, where code that worked with an earlier Slang release or commit now fails, crashes or gives wrong output; or a defect that blocks a named product, client or release with no workaround."]
EOF
)

request() {
  jq -c --arg q "$INSTRUCTIONS" --argjson criteria "$CRITERIA" '
    def cut($n): if length > $n then .[0:($n * 2 / 3 | floor)] + " [...] " + .[length - ($n / 3 | floor):] else . end;
    {state: {title, body: (.body // "" | gsub("<!--[\\s\\S]*?-->"; "") | sub("^\\s+"; "") | sub("\\s+$"; "") | cut(4000))},
     questions: {severity: {type: "score", instructions: $q, criteria: $criteria}}}'
}

if [ "${1:-}" = --request ]; then request; exit 0; fi
[ $# -ge 2 ] || { echo "usage: issue-severity.sh <owner/repo> <number> [<current>]" >&2; exit 2; }
[ "$1" = shader-slang/slang ] || exit 0
set -o pipefail
REQUEST=$(timeout 30 gh api "repos/$1/issues/$2" | request) || exit 0
[ -n "$(jq -r '.state.body' <<< "$REQUEST")" ] || exit 0
bash "$(dirname "${BASH_SOURCE[0]}")/decide.sh" issue-severity "${3:-}" "$1#$2" <<< "$REQUEST"
