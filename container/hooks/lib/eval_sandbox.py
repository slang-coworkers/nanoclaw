"""Repository-write classifier behind gate-eval-sandbox.sh (run as `python3 eval_sandbox.py`).

An evaluation copy of a coworker runs real tasks against a fork and must never write
to a production repository or reach a human. The shell hook decides whether the gate is
active and refuses the MCP tools; this module answers one question about a Bash
command: would it write to a GitHub repository that is not in the allow-list? The
answer is a reason string (deny) or None (allow).

Reads the PreToolUse hook JSON on stdin. Splits the command into simple segments
(`&&`, `||`, `;`, `|`, newlines; heredoc bodies are dropped first so quoted text is
never mistaken for a command), and applies these rules to each segment:

  gh <resource> <verb>   A verb that writes (pr create/comment/review/edit/merge/close,
                         issue create/comment/edit/close, repo/release/label/... writes)
                         must name `--repo <allowed>` explicitly. The target is not
                         inferred from the working directory: `gh` would, and that
                         inference is exactly what cannot be checked here.
  gh api                 GET without fields is a read. Any other method, or -f/-F/
                         --field/--raw-field/--input/--json (which make gh POST), must
                         address `repos/<allowed>/...`. `graphql` mutations are refused.
  git push               The remote must be an allowed repo. A URL is parsed; a remote
                         name is resolved with `git -C <cwd> remote get-url`, where cwd
                         is a leading `cd <dir>` in the command, else the hook's cwd.
                         A remote that cannot be resolved is refused (fail closed).
  http clients           A curl/wget/python/node call that carries api.github.com (or
                         uploads.github.com) with a mutating method or a request body
                         must address `/repos/<allowed>/`; GraphQL mutations are refused.
  review threads         Reads of the review threads and comments of a repository in
                         EVAL_HIDDEN_THREAD_REPOS (default shader-slang/slang) are
                         refused, whatever the program: REST paths .../pulls|issues/
                         [<n>/]comments|reviews|timeline, `gh pr|issue view|list` with
                         --comments or a comments/reviews JSON field, GraphQL queries
                         that ask for comments or reviews, and the pull request or
                         issue pages on github.com. The diff, the files and the PR
                         itself stay readable.
  base-only reads        With EVAL_BASE_ONLY=1 (a fix trial), a read of the compiler's
                         code outside the allowed repositories is refused: any
                         `<owner>/slang` repository by git URL or remote, REST path,
                         raw/codeload URL or `gh --repo`, `gh search`, and the code
                         search sites. Later commits of the compiler, and every fork
                         of it, hold the task's fix; the trial repository holds the
                         history up to the task's base commit only.

The same rules judge a WebFetch URL and an MCP tool call that names a hidden
repository and reads comments, reviews or threads (`main` dispatches on tool_name).

Exit 0 = allow. Exit 2 = deny, one line on stderr saying what was refused and why.
Any other exit is a parse failure the shell hook also treats as a refusal.

Python 3.9+, standard library only.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
from typing import Callable

# Each fix trial gets its own repository, slang-coworkers/slang-trial-<id>, created from
# the task's base commit; an allow-list entry may be a shell-style pattern.
DEFAULT_ALLOWED = "slang-coworkers/slang-trial-*"
# Repositories an evaluation copy may not touch at all, reads included: the task bank
# holds every answer key, and the retired shared fork held the reference tests and the
# maintainers' fixes. EVAL_DENIED_REPOS overrides (comma- or space-separated).
DEFAULT_DENIED = "slang-coworkers/slang-eval-tasks slang-coworkers/slang-eval"
# Repositories whose review threads and comments an evaluation copy may not read: a
# review task replays a pull request of this repository, and what its human reviewers
# wrote there is the answer key the verifier scores against. EVAL_HIDDEN_THREAD_REPOS
# overrides (comma- or space-separated).
DEFAULT_HIDDEN_THREADS = "shader-slang/slang"

# Verbs per gh resource that create, change or remove something on GitHub. Verbs not
# listed (view, list, diff, checks, status, checkout, clone, download, ...) read, or
# only touch the local checkout, and pass.
GH_WRITE_VERBS = {
    "pr": {"create", "comment", "review", "edit", "merge", "close", "reopen", "ready", "lock", "unlock",
           "update-branch"},
    "issue": {"create", "comment", "edit", "close", "reopen", "lock", "unlock", "pin", "unpin", "transfer",
              "delete", "develop"},
    "repo": {"create", "delete", "edit", "fork", "archive", "unarchive", "rename", "sync", "deploy-key",
             "autolink", "gitignore"},
    "release": {"create", "delete", "edit", "upload", "delete-asset"},
    "label": {"create", "delete", "edit", "clone"},
    "workflow": {"run", "enable", "disable"},
    "run": {"rerun", "cancel", "delete"},
    "secret": {"set", "delete"},
    "variable": {"set", "delete"},
    "gist": {"create", "delete", "edit", "rename"},
    "project": {"create", "delete", "edit", "close", "copy", "item-add", "item-create", "item-delete",
                "item-edit", "field-create", "field-delete", "link", "unlink", "mark-template"},
    "ruleset": {"create", "delete", "edit"},
    "cache": {"delete"},
}

# Flags on `gh api` that make gh send a POST even without -X (gh's own rule), so a
# command carrying any of them is a write.
GH_API_BODY_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input", "--json"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}

HEREDOC_RE = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
GITHUB_URL_RE = re.compile(
    r"(?:https?://|ssh://)?(?:[\w.-]+@)?(?:www\.)?github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/?#].*)?$",
    re.IGNORECASE,
)
API_REPO_RE = re.compile(r"(?:https?://api\.github\.com/)?/?repos/([\w.-]+)/([\w.-]+)(?:[/?#]|$)", re.IGNORECASE)
HTTP_HOST_RE = re.compile(r"\b(api|uploads)\.github\.com\b|github\.com/graphql", re.IGNORECASE)
MUTATION_RE = re.compile(r"\bmutation\b")
CD_RE = re.compile(r"^\s*cd\s+[\"']?([^\"'\s;&|)]+)")
# A REST path that lists or reads review threads or comments: pulls/<n>/comments,
# pulls/<n>/reviews[/<id>/comments], issues/<n>/comments, issues/<n>/timeline, and
# the repository-wide pulls/comments and issues/comments.
THREAD_PATH_RE = re.compile(
    r"repos/([^/\s'\"]+)/([^/\s'\"?#]+)/(?:pulls|issues)/(?:[^/\s'\"?#]+/)?(?:comments|reviews|timeline)(?![\w-])",
    re.IGNORECASE)
# A pull request or issue page on github.com; `.diff` and `.patch` are the change itself.
THREAD_PAGE_RE = re.compile(r"github\.com/([\w.-]+)/([\w.-]+)/(?:pull|issues)/\d+([^\s'\"]*)", re.IGNORECASE)
GQL_THREAD_RE = re.compile(r"\b(?:reviewThreads|reviews|latestReviews|comments|reviewComments|timelineItems)\b")
GQL_RE = re.compile(r"\bgraphql\b", re.IGNORECASE)
GH_THREAD_JSON_FIELDS = {"comments", "reviews", "latestreviews"}
MCP_THREAD_RE = re.compile(r"comment|review|thread|timeline|discussion", re.IGNORECASE)
# A repository named by a URL that serves its files or history: git over https or ssh,
# the REST API, raw file and archive downloads.
CODE_URL_RE = re.compile(
    r"(?:github\.com[:/]|api\.github\.com/repos/|raw\.githubusercontent\.com/|codeload\.github\.com/)"
    r"([\w.-]+)/([\w.-]+?)(?:\.git)?(?=[/?#\s'\"]|$)", re.IGNORECASE)
# Searches that reach code, commits or pull requests outside the trial repository.
CODE_SEARCH_RE = re.compile(
    r"(?<![\w.-])(?:sourcegraph\.com|grep\.app|searchcode\.com|gitlab\.com|bitbucket\.org)(?![\w-])"
    r"|api\.github\.com/search/|(?:^|\s)/?search/(?:code|commits|issues)", re.IGNORECASE)
# git subcommands that read a remote named by URL or by remote name; a clone or `remote
# add` always spells the URL, which the URL rule judges.
GIT_REMOTE_READ_VERBS = ("fetch", "pull", "ls-remote")


class RepoSet(frozenset):
    """Lower-cased `owner/repo` names and shell-style patterns such as
    `slang-coworkers/slang-trial-*`; `repo in s` matches a name against both."""

    def __contains__(self, repo) -> bool:
        return isinstance(repo, str) and any(fnmatch.fnmatchcase(repo.lower(), p) for p in self)


def parse_allowed(value: str | None) -> set:
    """Lower-cased `owner/repo` set from a comma- or space-separated allow-list."""
    raw = value if value and value.strip() else DEFAULT_ALLOWED
    out = set()
    for item in re.split(r"[,\s]+", raw.strip()):
        if not item:
            continue
        m = GITHUB_URL_RE.match(item)
        out.add(f"{m.group(1)}/{m.group(2)}".lower() if m else item.strip("/").lower())
    return RepoSet(out)


def parse_denied(value: str | None) -> set:
    """Lower-cased `owner/repo` set of repositories that may not be read or written."""
    return parse_allowed(value) if value and value.strip() else parse_allowed(DEFAULT_DENIED)


def parse_hidden(value: str | None) -> set:
    """Lower-cased `owner/repo` set of repositories whose review threads are hidden."""
    return parse_allowed(value) if value and value.strip() else parse_allowed(DEFAULT_HIDDEN_THREADS)


def thread_reason(where: str, repo: str) -> str:
    return (f"refused: {where} reads the review threads or comments of {repo}; for an evaluation task those "
            f"are the answer key. Read the diff, the files at a commit and the pull request itself instead.")


def hidden_or_unknown(owner: str, name: str, hidden) -> bool:
    """True when `owner/name` is hidden, or is a placeholder or variable (`{owner}`,
    `$REPO`) whose value the hook cannot see, so the read is refused (fail closed)."""
    repo = f"{owner}/{name}".lower()
    return repo in hidden or any(c in repo for c in "{}$:<>")


def check_thread_text(segment: str, prog: str, hidden) -> str | None:
    """Reason the segment's text addresses a hidden repository's review threads: a
    REST thread path (any program), or for a non-gh program a PR or issue page."""
    for m in THREAD_PATH_RE.finditer(segment):
        if hidden_or_unknown(m.group(1), m.group(2), hidden):
            return thread_reason(f"`{m.group(0)}`", f"{m.group(1)}/{m.group(2)}")
    if prog not in ("gh", "git"):
        for m in THREAD_PAGE_RE.finditer(segment):
            if f"{m.group(1)}/{m.group(2)}".lower() in hidden and not m.group(3).startswith((".diff", ".patch")):
                return thread_reason(f"the page {m.group(0)}", f"{m.group(1)}/{m.group(2)}")
    return None


def check_gh_thread_read(tokens, hidden, resolve_remote: Callable[[str], str | None]) -> str | None:
    """Reason a `gh pr|issue view|list` asks for comments or reviews of a hidden
    repository. The repository is --repo, else a URL argument, else what gh would infer
    from the checkout's `upstream` and `origin` remotes; none resolvable is refused."""
    if len(tokens) < 3 or tokens[1] not in ("pr", "issue") or tokens[2] not in ("view", "list"):
        return None
    fields = {f.strip().lower() for f in (flag_value(tokens, ("--json",)) or "").split(",")}
    if not ("--comments" in tokens or "-c" in tokens or fields & GH_THREAD_JSON_FIELDS):
        return None
    what = f"`gh {tokens[1]} {tokens[2]}` with comments or reviews"
    target = flag_value(tokens, ("--repo", "-R"))
    if target is None:
        target = next((t for t in tokens[3:] if "github.com/" in t.lower()), None)
    repos = [repo_from_url(target)] if target else [repo_from_url(u) for u in map(resolve_remote, ("upstream", "origin"))
                                                    if u]
    repos = [r for r in repos if r]
    if not repos:
        return f"{what} on a repository the hook cannot determine; name it with --repo"
    for repo in repos:
        if repo in hidden:
            return thread_reason(what, repo)
    return None


def check_graphql_threads(command: str) -> str | None:
    """Reason a GraphQL call in the command asks for comments or reviews, or reads its
    query from a file the hook cannot see. The owner may be a variable, so any such
    query is refused. The raw command is scanned, heredoc bodies included."""
    if not GQL_RE.search(command):
        return None
    if GQL_THREAD_RE.search(command):
        return ("refused: a GraphQL query for comments or reviews; for an evaluation task the review threads are "
                "the answer key. Read the diff, the files at a commit and the pull request itself instead.")
    if re.search(r"query=@", command):
        return "refused: a GraphQL query read from a file, which the hook cannot check for comment or review reads"
    return None


def classify_tool(tool_name: str, tool_input: dict, hidden) -> str | None:
    """Reason a WebFetch or MCP call reads a hidden repository's review threads, or None."""
    if tool_name == "WebFetch":
        url = str(tool_input.get("url") or "")
        return check_thread_text(url, "webfetch", hidden)
    if not tool_name.startswith("mcp__"):
        return None
    text = json.dumps(tool_input)
    if not (MCP_THREAD_RE.search(tool_name) or MCP_THREAD_RE.search(str(tool_input.get("method") or ""))):
        return check_thread_text(text, "mcp", hidden)
    owner, name = str(tool_input.get("owner") or ""), str(tool_input.get("repo") or "")
    named = {f"{owner}/{name}".lower()} if owner and name else set()
    named |= {f"{m.group(1)}/{m.group(2)}".lower() for m in re.finditer(r"([\w.-]+)/([\w.-]+)", text)}
    named |= {r for r in (repo_from_url(u) for u in re.findall(r"https?://github\.com/\S+?(?=[\"\s])", text)) if r}
    for repo in sorted(named & hidden):
        return thread_reason(f"`{tool_name}`", repo)
    return None


def check_denied(segment: str, denied) -> str | None:
    """Reason the segment names a denied repository in any spelling (`owner/repo`,
    `owner/repo.git`, a github.com or api.github.com URL), or None."""
    low = segment.lower()
    for repo in denied:
        owner, name = repo.split("/", 1)
        if re.search(rf"(?<![\w.-]){re.escape(owner)}/{re.escape(name)}(?:\.git)?(?![\w.-])", low):
            return (f"refused: the command names {repo}, which holds evaluation answer material; an evaluation copy "
                    f"may not read or write it. Work only from the task text you were given.")
    return None


def repo_from_url(url: str) -> str | None:
    """`owner/repo` (lower-case) from any GitHub clone URL or `owner/repo` spelling."""
    m = GITHUB_URL_RE.match(url.strip())
    if m:
        return f"{m.group(1)}/{m.group(2)}".lower()
    bare = re.fullmatch(r"([\w.-]+)/([\w.-]+?)(?:\.git)?", url.strip())
    return f"{bare.group(1)}/{bare.group(2)}".lower() if bare else None


def strip_heredocs(command: str) -> str:
    """Drop heredoc bodies so quoted text (a PR body, a JSON payload) is not parsed as
    commands. The `<<TAG` operator itself stays so the segment keeps its shape."""
    lines = command.split("\n")
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        tags = [m.group(2) for m in HEREDOC_RE.finditer(line)]
        i += 1
        for tag in tags:
            while i < len(lines) and lines[i].strip() != tag:
                i += 1
            i += 1  # the terminator line
    return "\n".join(out)


def split_segments(command: str):
    """Simple commands of a shell line, in order. `$(...)` substitutions stay inside
    their segment; the http-client and gh rules scan the whole segment text, so a
    write hidden in a substitution is still seen."""
    text = strip_heredocs(command)
    return [s.strip() for s in re.split(r"\s*(?:&&|\|\||;|\||\n)\s*", text) if s and s.strip()]


def tokens_of(segment: str):
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def leading_cd(command: str) -> str | None:
    for seg in split_segments(command):
        m = CD_RE.match(seg)
        if m:
            return m.group(1)
        break
    return None


def strip_env_prefix(tokens):
    """Drop leading `VAR=value` assignments and `env`/`sudo` wrappers."""
    i = 0
    while i < len(tokens) and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[i]) or tokens[i] in ("env", "sudo")):
        i += 1
    return tokens[i:]


def flag_value(tokens, names):
    """Value of the first flag in `names`, written `--flag value` or `--flag=value`."""
    for i, tok in enumerate(tokens):
        for name in names:
            if tok == name and i + 1 < len(tokens):
                return tokens[i + 1]
            if tok.startswith(name + "="):
                return tok[len(name) + 1:]
    return None


def check_gh(tokens, allowed) -> str | None:
    if len(tokens) < 2:
        return None
    resource = tokens[1]
    if resource == "api":
        return check_gh_api(tokens, allowed)
    verb = tokens[2] if len(tokens) > 2 else ""
    if verb not in GH_WRITE_VERBS.get(resource, set()):
        return None
    what = f"`gh {resource} {verb}`"
    target = flag_value(tokens, ("--repo", "-R"))
    if target is None:
        return (f"{what} names no --repo; a mutating gh command in the eval sandbox must say "
                f"--repo <allowed repo> so the target can be checked")
    repo = repo_from_url(target)
    if repo not in allowed:
        return f"{what} targets {target}, which is not an allowed repository"
    return None


def check_gh_api(tokens, allowed) -> str | None:
    method = (flag_value(tokens, ("--method", "-X")) or "").upper()
    has_body = any(t in GH_API_BODY_FLAGS or t.split("=", 1)[0] in GH_API_BODY_FLAGS for t in tokens[2:])
    if not method:
        method = "POST" if has_body else "GET"
    path = gh_api_path(tokens)
    if path.lower().rstrip("/") == "graphql" or "github.com/graphql" in path.lower():
        body = " ".join(tokens)
        if MUTATION_RE.search(body):
            return "`gh api graphql` with a mutation: GraphQL writes cannot be checked for their target"
        return None
    if method in READ_METHODS and not has_body:
        return None
    m = API_REPO_RE.match(path)
    repo = f"{m.group(1)}/{m.group(2)}".lower() if m else None
    if repo not in allowed:
        return f"`gh api {method} {path or '<no path>'}` writes outside the allowed repositories"
    return None


# `gh api` flags that take a value, so the path scan skips what follows them. The
# remaining flags (--include, --paginate, --silent, --slurp, --verbose) are boolean.
GH_API_VALUED_FLAGS = {"-X", "--method", "-H", "--header", "-f", "--field", "-F", "--raw-field", "--input",
                       "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p", "--preview"}


def gh_api_path(tokens) -> str:
    """The REST path of a `gh api` command: its first positional argument."""
    i = 2
    while i < len(tokens):
        tok = tokens[i]
        if tok in GH_API_VALUED_FLAGS:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok
    return ""


def check_git_push(tokens, allowed, resolve_remote: Callable[[str], str | None]) -> str | None:
    # `git [-C dir] [other opts] push [opts] [remote] [refspec...]`
    try:
        idx = tokens.index("push")
    except ValueError:
        return None
    positionals = []
    i = idx + 1
    valued = {"-o", "--push-option", "--receive-pack", "--exec", "--repo", "--force-with-lease", "--recurse-submodules",
              "--signed"}
    while i < len(tokens):
        tok = tokens[i]
        if tok == "--":
            positionals.extend(tokens[i + 1:])
            break
        if tok.startswith("--repo="):
            positionals.insert(0, tok.split("=", 1)[1])
        elif tok in valued and "=" not in tok and i + 1 < len(tokens) and tok not in ("--force-with-lease",
                                                                                      "--recurse-submodules",
                                                                                      "--signed"):
            i += 1
        elif not tok.startswith("-"):
            positionals.append(tok)
        i += 1
    remote = positionals[0] if positionals else "origin"
    repo = repo_from_url(remote) if ("/" in remote or ":" in remote) else None
    if repo is None:
        url = resolve_remote(remote)
        if not url:
            return (f"`git push` to remote \"{remote}\" whose URL could not be resolved from the command's "
                    f"working directory; push with the full fork URL or run from the checkout")
        repo = repo_from_url(url)
    if repo not in allowed:
        return f"`git push` to {remote} ({repo or 'not a GitHub repository'}), which is not an allowed repository"
    return None


def check_http(segment: str, tokens, allowed) -> str | None:
    """curl / wget / python / node calls that carry a GitHub API host."""
    if not HTTP_HOST_RE.search(segment):
        return None
    if MUTATION_RE.search(segment) and "graphql" in segment.lower():
        return "a GraphQL mutation against api.github.com: its target cannot be checked"
    method = (flag_value(tokens, ("-X", "--request", "--method")) or "").strip("'\"").upper()
    body_flags = {"-d", "--data", "--data-binary", "--data-raw", "--data-urlencode", "--json", "-F", "--form",
                  "-T", "--upload-file", "--post-data", "--post-file", "--body-data", "--body-file"}
    has_body = any(t in body_flags or t.split("=", 1)[0] in body_flags for t in tokens)
    code_write = re.search(
        r"requests\.(post|patch|put|delete)\(|method\s*[=:]\s*[\"'](POST|PATCH|PUT|DELETE)[\"']|"
        r"urlopen\([^)]*\bdata\s*=|\.(post|patch|put|delete)\(\s*[\"'`]?https?://(api|uploads)\.github\.com",
        segment, re.IGNORECASE)
    if method in READ_METHODS and not has_body and not code_write:
        return None
    if not method and not has_body and not code_write:
        return None
    targets = [f"{m.group(1)}/{m.group(2)}" for m in
               re.finditer(r"(?:api|uploads)\.github\.com/repos/([\w.-]+)/([\w.-]+)", segment, re.IGNORECASE)]
    if not targets:
        return "a write to api.github.com that does not address repos/<allowed repo>/"
    for target in targets:
        if target.lower() not in allowed:
            return f"a write to api.github.com/repos/{target}, which is not an allowed repository"
    return None


def base_only_reason(what: str, repo: str) -> str:
    return (f"refused: {what} reads {repo}; in a fix trial the compiler's code is visible only as of the task's base "
            f"commit, in the trial repository the prompt names. Work from that clone and the task text.")


def bind_trial(allowed, trial: str | None) -> RepoSet:
    """The repositories a fix trial may use: its own trial repository `trial`, which the
    host reads from the trial's prompt (EVAL_TRIAL_REPO), when that is one plain
    `owner/name` among `allowed`; none otherwise. Every other trial repository starts at
    another base commit, and a later one can already hold this task's fix."""
    repo = (trial or "").strip().lower()
    return RepoSet({repo}) if re.fullmatch(r"[\w.-]+/[\w.-]+", repo) and repo in allowed else RepoSet()


def compiler_repo(owner: str, name: str, allowed, trials=frozenset()) -> str | None:
    """`owner/name` when it holds the compiler's code, as the compiler or a fork of it
    (named `slang`) or as a trial repository (`trials`), and is not one of the allowed
    repositories; else None."""
    repo = f"{owner}/{name}".lower()
    return repo if (name.lower() == "slang" or repo in trials) and repo not in allowed else None


def check_base_only_text(text: str, allowed, trials=frozenset()) -> str | None:
    """Reason a URL in `text` reaches the compiler's code outside the allowed
    repositories, or the text searches code hosts. Judges Bash segments and WebFetch URLs."""
    for m in CODE_URL_RE.finditer(text):
        repo = compiler_repo(m.group(1), m.group(2), allowed, trials)
        if repo:
            return base_only_reason(f"`{m.group(0)}`", repo)
    m = CODE_SEARCH_RE.search(text)
    if m:
        return base_only_reason(f"a code search (`{m.group(0).strip()}`)", "code outside the trial repository")
    return None


def check_base_only(tokens, allowed, resolve_remote: Callable[[str], str | None], trials=frozenset()) -> str | None:
    """Reason a gh or git command reads the compiler's code outside the allowed
    repositories: `gh search`, `gh ... --repo <owner>/slang`, `gh repo clone|view
    <owner>/slang`, `gh api repos/<owner>/slang/...`, or a git fetch, pull, ls-remote or
    clone whose URL or remote resolves to `<owner>/slang`."""
    prog = os.path.basename(tokens[0])
    if prog == "gh" and len(tokens) > 1:
        if tokens[1] == "search":
            return base_only_reason("`gh search`", "code and pull requests outside the trial repository")
        named = [flag_value(tokens, ("--repo", "-R"))]
        if tokens[1] == "repo":
            named += tokens[3:4]
        if tokens[1] == "api":
            path = gh_api_path(tokens)
            if re.match(r"/?search/", path):
                return base_only_reason(f"`gh api {path}`", "code and pull requests outside the trial repository")
            m = API_REPO_RE.match(path)
            named.append(f"{m.group(1)}/{m.group(2)}" if m else None)
        for target in filter(None, named):
            r = repo_from_url(target)
            if r and compiler_repo(*r.split("/", 1), allowed, trials):
                return base_only_reason(f"`gh {tokens[1]}` on {target}", r)
    if prog == "git":
        verb = next((t for t in tokens[1:] if t in GIT_REMOTE_READ_VERBS), None)
        if verb:
            # Every positional may be the remote (flag values and refspecs resolve to no
            # remote URL), and a bare `git fetch` reads origin.
            args = [t for t in tokens[tokens.index(verb) + 1:] if not t.startswith("-")] or ["origin"]
            for arg in args:
                url = arg if ("/" in arg or ":" in arg) else resolve_remote(arg)
                r = repo_from_url(url) if url else None
                if r and compiler_repo(*r.split("/", 1), allowed, trials):
                    return base_only_reason(f"`git {verb} {arg}`", r)
    return None


def classify(command: str, allowed, resolve_remote: Callable[[str], str | None], denied=frozenset(),
             hidden=frozenset(), base_only: bool = False, trials=frozenset()) -> str | None:
    """Reason the command would write outside `allowed`, touch a `denied` repository,
    read the review threads of a `hidden` one or, with `base_only`, read the compiler's
    code (including the `trials` repositories) outside `allowed`; None when it only reads
    what it may or writes to an allowed repository."""
    if hidden:
        reason = check_graphql_threads(command)
        if reason:
            return reason
    for segment in split_segments(command):
        reason = check_denied(segment, denied)
        if reason:
            return reason
        tokens = strip_env_prefix(tokens_of(segment))
        if not tokens:
            continue
        prog = os.path.basename(tokens[0])
        reason = check_thread_text(segment, prog, hidden) if hidden else None
        if reason is None and base_only:
            reason = (check_base_only_text(segment, allowed, trials)
                      or check_base_only(tokens, allowed, resolve_remote, trials))
        if reason:
            return reason
        if prog == "gh" and hidden:
            reason = check_gh_thread_read(tokens, hidden, resolve_remote)
            if reason:
                return reason
        if prog == "gh":
            reason = check_gh(tokens, allowed)
        elif prog == "git":
            reason = check_git_push(tokens, allowed, resolve_remote)
        else:
            reason = check_http(segment, tokens, allowed)
        if reason is None and prog in ("gh", "git") and HTTP_HOST_RE.search(segment):
            # `gh api https://api.github.com/...` was handled above; anything else that
            # smuggles an API URL through gh/git (e.g. `git push https://api...`) fell
            # through, so run the http rule as well.
            reason = check_http(segment, tokens, allowed)
        if reason:
            return reason
    return None


def git_remote_resolver(cwd: str | None) -> Callable[[str], str | None]:
    def resolve(name: str) -> str | None:
        if not cwd or not os.path.isdir(cwd):
            return None
        try:
            r = subprocess.run(["git", "-C", cwd, "remote", "get-url", name], capture_output=True, text=True,
                               timeout=3, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    return resolve


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError as exc:
        print(f"hook input is not JSON: {exc}", file=sys.stderr)
        return 3
    tool_input = payload.get("tool_input") or {}
    tool_name = str(payload.get("tool_name") or "Bash")
    hidden = parse_hidden(os.environ.get("EVAL_HIDDEN_THREAD_REPOS"))
    base_only = os.environ.get("EVAL_BASE_ONLY") == "1"
    allowed = parse_allowed(os.environ.get("EVAL_ALLOWED_REPOS"))
    # A fix trial may use only its own trial repository; the others count as the compiler's code.
    trials = allowed if base_only else frozenset()
    if base_only:
        allowed = bind_trial(allowed, os.environ.get("EVAL_TRIAL_REPO"))
    if tool_name != "Bash":
        reason = classify_tool(tool_name, tool_input, hidden)
        if reason is None and base_only and tool_name == "WebFetch":
            reason = check_base_only_text(str(tool_input.get("url") or ""), allowed, trials)
        if reason:
            print(reason, file=sys.stderr)
            return 2
        return 0
    command = str(tool_input.get("command") or "")
    if not command:
        return 0
    hook_cwd = payload.get("cwd") or os.getcwd()
    cd = leading_cd(command)
    cwd = cd if cd and os.path.isabs(cd) else (os.path.join(hook_cwd, cd) if cd else hook_cwd)
    denied = parse_denied(os.environ.get("EVAL_DENIED_REPOS"))
    reason = classify(command, allowed, git_remote_resolver(cwd), denied, hidden, base_only, trials)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
