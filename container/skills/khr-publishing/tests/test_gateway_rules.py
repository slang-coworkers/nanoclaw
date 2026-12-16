"""The onecli-khr rule spec (container/spines/khr/gateway-rules.json).

A port of the gateway matcher runs the spec's own verification checklist for every
stage, and checks that the spec and publish.py's write allowlist agree. The port
follows onecli-khr's build: OneCLI v1.42.0 (first match wins; ``inject::path_matches``,
whose ``*`` stays inside one path segment unless it is the whole last segment; the
query string is never part of a path match; a receive-pack rule also matches the
push discovery GET) with scripts/onecli-cost-capture/gateway-model-rule-v1.42.0.patch
(each path is matched as sent, decoded once and decoded until stable, each cleaned;
body conditions). ``MatcherTest`` pins the port to OneCLI's own test vectors.
"""

from __future__ import annotations

import json
import re
import string
import sys
import unittest
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import write_policy

SPEC_PATH = HERE.parents[2] / "spines" / "khr" / "gateway-rules.json"
SPEC = json.loads(SPEC_PATH.read_text())
STAGES = tuple(SPEC["stages"])
WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
GITLAB = "${GITLAB_HOST}"
STATUS = (
    "khrbot accepted this request as `p7-i5-note-9`.\n\nJob status: running\n\n"
    "<!-- khrbot:ack:khrbot-production:p7:issue-note:9 -->"
)


def host_matches(host: str, pattern: str) -> bool:
    """OneCLI v1.42.0 ``connect::host_matches``: one '*', ASCII case ignored."""
    prefix, star, suffix = pattern.partition("*")
    if not star:
        return host.lower() == pattern.lower()
    return (
        len(host) >= len(prefix) + len(suffix)
        and host[: len(prefix)].lower() == prefix.lower()
        and host[len(host) - len(suffix) :].lower() == suffix.lower()
    )


def glob(pattern: str, text: str) -> bool:
    """Condition globs: ``*`` matches any run of characters."""
    rx = "".join(".*" if c == "*" else re.escape(c) for c in pattern)
    return re.fullmatch(rx, text, re.DOTALL) is not None


def _segment_matches(segment: str, pattern: str) -> bool:
    # inject::segment_matches: only the first '*' of a segment is a wildcard.
    pos = pattern.find("*")
    if pos < 0:
        return segment == pattern
    prefix, suffix = pattern[:pos], pattern[pos + 1 :]
    return (
        segment.startswith(prefix)
        and segment.endswith(suffix)
        and len(segment) >= len(prefix) + len(suffix)
    )


def path_matches(path: str, pattern: str) -> bool:
    """OneCLI v1.42.0 ``inject::path_matches``, byte for byte."""
    path = path.split("?", 1)[0]
    if pattern == "*":
        return True
    if len(pattern) > 1 and "*" in pattern[:-1]:
        # A '*' before the last character: segment by segment, no '/' crossing,
        # except a whole last segment '*', which takes one or more segments.
        segs, pats = path.split("/"), pattern.split("/")
        if pats[-1] == "*":
            pats = pats[:-1]
            if len(segs) < len(pats) + 1:
                return False
        elif len(segs) != len(pats):
            return False
        return all(_segment_matches(g, p) for p, g in zip(pats, segs))
    if pattern.endswith("/*"):
        prefix = pattern[:-2]
        return path == prefix or path.startswith(prefix + "/")
    if pattern.endswith("*"):
        return path.startswith(pattern[:-1])
    return path == pattern


def _decode(text: str) -> str:
    # condition_match::percent_decode: each well-formed %xx once; others stay.
    raw, out, i = text.encode(), bytearray(), 0
    while i < len(raw):
        pair = raw[i + 1 : i + 3]
        if (
            raw[i] == 0x25
            and len(pair) == 2
            and all(chr(c) in string.hexdigits for c in pair)
        ):
            out.append(int(pair, 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return out.decode("utf-8", "replace")


def _decode_fully(text: str) -> str:
    for _ in range(4):
        nxt = _decode(text)
        if nxt == text:
            break
        text = nxt
    return text


def _clean(decoded: str, query: str | None) -> str:
    segs: list[str] = []
    for seg in decoded.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if segs:
                segs.pop()
        else:
            segs.append(seg)
    out = "/" + "/".join(segs)
    if decoded.endswith("/") and segs:
        out += "/"
    return out if query is None else f"{out}?{query}"


def views(path: str) -> list[str]:
    """condition_match::path_views: as sent, decoded once and until stable, each cleaned."""
    raw, sep, query = path.partition("?")
    out: list[str] = []
    for form in (raw, _decode(raw), _decode_fully(raw)):
        view = _clean(form, query if sep else None)
        if view not in out:
            out.append(view)
    return out


def _push_discovery(view: str) -> bool:
    base, _, query = view.partition("?")
    return base.endswith("/info/refs") and "service=git-receive-pack" in query.split(
        "&"
    )


#: OneCLI v1.42.0's own ``path_matches`` test cases (apps/gateway/src/inject.rs), as
#: (path, pattern, matches). ``MatcherTest`` runs them through the port above.
ONECLI_PATH_VECTORS = (
    ("/v1/messages", "*", True),
    ("/", "*", True),
    ("/any/path/here", "*", True),
    ("/v1/messages", "/v1/*", True),
    ("/v1/", "/v1/*", True),
    ("/v1/completions/stream", "/v1/*", True),
    ("/v1", "/v1/*", True),
    ("/v2/messages", "/v1/*", False),
    ("/", "/v1/*", False),
    ("/v1beta/foo", "/v1/*", False),
    ("/v1/messages", "/v1/messages", True),
    ("/v1/messages/", "/v1/messages", False),
    ("/v1/other", "/v1/messages", False),
    ("/v1.0/me/messages", "/v1.0/me/messages*", True),
    ("/v1.0/me/messages/123", "/v1.0/me/messages*", True),
    ("/v1.0/me/messages/123/attachments", "/v1.0/me/messages*", True),
    ("/v1.0/me/mailFolders", "/v1.0/me/messages*", False),
    ("/v1.0/me/", "/v1.0/me/messages*", False),
    ("/v1.0/me/messages?$top=10&$select=subject", "/v1.0/me/messages*", True),
    ("/repos/myrepo/issues", "/repos/*/issues", True),
    ("/repos/other-repo/issues", "/repos/*/issues", True),
    ("/repos/myrepo/pulls", "/repos/*/issues", False),
    ("/repos/issues", "/repos/*/issues", False),
    ("/repos/myrepo/sub/issues", "/repos/*/issues", False),
    ("/repos/myrepo/issues/123/comments", "/repos/*/issues/*/comments", True),
    ("/repos/myrepo/issues/comments", "/repos/*/issues/*/comments", False),
    ("/repos/myrepo/pulls/123/comments", "/repos/*/issues/*/comments", False),
    ("/repos/myrepo/issues?state=open", "/repos/*/issues", True),
    ("/gmail/v1/users/me/messages/abc123", "/gmail/v1/users/*/messages/*", True),
    ("/gmail/v1/users/me/messages", "/gmail/v1/users/*/messages/*", False),
    ("/gmail/v1/users/me/threads/abc123", "/gmail/v1/users/*/messages/*", False),
    ("/v1/documents/doc123:batchUpdate", "/v1/documents/*:batchUpdate", True),
    ("/v1/documents/doc123:getContent", "/v1/documents/*:batchUpdate", False),
    ("/v1/documents/doc123", "/v1/documents/*:batchUpdate", False),
    (
        "/v1/projects/my-proj/locations/us-central1/endpoints/ep123:predict",
        "/v1/projects/*/locations/*/endpoints/*:predict",
        True,
    ),
    (
        "/v1/projects/my-proj/locations/us-central1/endpoints/ep123:explain",
        "/v1/projects/*/locations/*/endpoints/*:predict",
        False,
    ),
    ("/repos/octocat/hello/pulls", "/repos/*/*/pulls", True),
    ("/repos/octocat/hello/issues", "/repos/*/*/issues", True),
    ("/repos/octocat/hello/issues/42/comments", "/repos/*/*/issues/*/comments", True),
    ("/repos/octocat/hello/git/refs/heads/main", "/repos/*/*/git/refs/*", True),
    ("/repos/octocat/hello/pulls", "/repos/*/pulls", False),
    ("/repos/octocat/hello/issues", "/repos/*/issues", False),
    ("/octocat/hello.git/git-upload-pack", "/*/*/git-upload-pack", True),
    (
        "/ex/confluence/abc123/wiki/api/v2/pages/77",
        "/ex/confluence/*/wiki/api/v2/pages/*",
        True,
    ),
    (
        "/ex/confluence/abc123/wiki/rest/api/search",
        "/ex/confluence/*/wiki/rest/api/search",
        True,
    ),
    ("/ex/confluence/abc123/wiki/api/v2/pages/77", "/wiki/api/v2/pages/*", False),
    ("/ex/jira/abc123/rest/api/3/search/jql", "/ex/jira/*/rest/api/3/search/jql", True),
    ("/api/0/projects/acme/web/issues/", "/api/0/projects/*/*/issues/", True),
    ("/api/0/projects/acme/web/issues/", "/api/0/projects/*/issues/", False),
    ("/v2/repositories/acme/app/", "/v2/repositories/*/*", True),
    ("/v2/repositories/acme/app/tags/latest/", "/v2/repositories/*/*/tags/*", True),
    ("/upload/drive/v3/files/file123", "/upload/drive/v3/files/*", True),
    ("/upload/youtube/v3/videos", "/upload/youtube/v3/videos", True),
    ("/api/v1/tasks/abc/close", "/api/v1/tasks/*/close", True),
    (
        "/v1.0/me/events/evt1/tentativelyAccept",
        "/v1.0/me/events/*/tentativelyAccept",
        True,
    ),
    ("/v1/messages?api_key=sk-123", "/v1/messages", True),
    ("/v1/messages?api_key=sk-123", "/v1/*", True),
    ("/v1/messages?api_key=sk-123", "*", True),
    ("/v2/messages?api_key=sk-123", "/v1/*", False),
    ("/v1/messages?api_key=sk-123", "/v1/other", False),
    ("/calendar/v3/calendars/primary/events", "/calendar/v3/calendars/*/events", True),
    ("/calendar/v3/calendars/abc123/events", "/calendar/v3/calendars/*/events", True),
    (
        "/calendar/v3/calendars/primary/settings",
        "/calendar/v3/calendars/*/events",
        False,
    ),
    ("/calendar/v3/calendars/events", "/calendar/v3/calendars/*/events", False),
    (
        "/calendar/v3/calendars/primary/events/extra",
        "/calendar/v3/calendars/*/events",
        False,
    ),
    (
        "/calendar/v3/calendars/primary/events/eventId123",
        "/calendar/v3/calendars/*/events/*",
        True,
    ),
    (
        "/calendar/v3/calendars/primary/events/eventId123/instances",
        "/calendar/v3/calendars/*/events/*",
        True,
    ),
    (
        "/calendar/v3/calendars/primary/events",
        "/calendar/v3/calendars/*/events/*",
        False,
    ),
    ("/api/v1/orgs/myorg/repos/myrepo/issues", "/api/v1/orgs/*/repos/*/issues", True),
    ("/api/v1/orgs/myorg/repos/myrepo/pulls", "/api/v1/orgs/*/repos/*/issues", False),
)

#: The model-rule patch's ``canonical_path_is_one_spelling_of_each_route`` cases: each
#: spells ``/model/info``, so one of its views must be that path.
ONECLI_MODEL_INFO_SPELLINGS = (
    "/model/info",
    "/%6Dodel/info",
    "/%6dodel/info",
    "/model%2Finfo",
    "/model%2finfo",
    "//model/info",
    "///model//info",
    "/./model/info",
    "/model/./info",
    "/v1/../model/info",
    "/a/b/../../model/info",
    "/%256Dodel/info",
    "/%25256Dodel/info",
    "/%2e/model/info",
    "/v1/%2e%2e/model/info",
)


#: Path placeholders take a value of their real shape: the scratch path is
#: ``<namespace>/<name>``, two segments, which a segment matcher must see.
PATH_VALUES = {
    "${SCRATCH_PROJECT_PATH}": "scratch-ns/scratch",
    "${SCRATCH_PROJECT_ID}": "99",
}


def fill(path: str) -> str:
    for name, value in PATH_VALUES.items():
        path = path.replace(name, value)
    return path


def expand(rule: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    return [
        (t["host"], m, p)
        for t in rule["targets"]
        for m in t.get("methods", [None])
        for p in t.get("paths", [None])
    ]


def target_matches(host: str, method: str, path: str, t: tuple) -> bool:
    t_host, t_method, t_path = t
    if not host_matches(host, t_host):
        return False
    t_path = fill(t_path or "*")
    if (t_method is None or t_method.upper() == method.upper()) and any(
        path_matches(v, t_path) for v in views(path)
    ):
        return True
    # policy::matches_request: a receive-pack rule also matches the push discovery
    # GET of ANY repository, whatever the rule's method.
    return (
        t_path.endswith("/git-receive-pack")
        and method.upper() == "GET"
        and any(_push_discovery(v) for v in views(path))
    )


def conditions_hold(rule: dict[str, Any], body: dict[str, Any] | None) -> bool:
    for cond in rule.get("conditions", []):
        if cond["target"] != "body":
            raise NotImplementedError("model a non-body condition before using one")
        value = (body or {}).get(cond["key"])
        listed = isinstance(value, str) and any(
            glob(g.strip(), value) for g in cond["value"].split(",")
        )
        if (cond["operator"] == "in") != listed:
            return False
    return True


def decide(stage: str, agent: str, method: str, host: str, path: str, body=None):
    path = fill(path)
    for rule in SPEC["rules"]:
        if stage not in rule["stages"] or agent not in rule["agents"]:
            continue
        if not any(target_matches(host, method, path, t) for t in expand(rule)):
            continue
        if not conditions_hold(rule, body):
            continue
        if rule["action"] == "block":
            return "block", rule["name"]
        return ("approve" if rule.get("requireApproval") else "allow"), rule["name"]
    return "unmatched", None


def rules_in(stage: str) -> list[dict[str, Any]]:
    return [r for r in SPEC["rules"] if stage in r["stages"]]


class SpecShapeTest(unittest.TestCase):
    def test_names_actions_agents(self) -> None:
        names = [r["name"] for r in SPEC["rules"]]
        self.assertEqual(len(names), len(set(names)))
        for r in SPEC["rules"]:
            self.assertIn(r["action"], ("allow", "block"), r["name"])
            self.assertTrue(set(r["agents"]) <= set(SPEC["agents"]), r["name"])
            self.assertTrue(set(r["stages"]) <= set(STAGES), r["name"])
            for _, m, _ in expand(r):
                self.assertIn(m, (None, "GET", *WRITE_METHODS), r["name"])

    def test_every_stage_starts_with_never_approve_and_ends_with_deny(self) -> None:
        for stage in STAGES:
            rules = rules_in(stage)
            self.assertEqual(rules[0]["name"], "khr-never-approve-merge")
            self.assertEqual(rules[-1]["name"], "khr-deny-rest")
            self.assertEqual(set(rules[-1]["agents"]), set(SPEC["agents"]))
            self.assertEqual(set(rules[0]["agents"]), set(SPEC["agents"]))

    def test_allow_rules_have_no_conditions(self) -> None:
        # An unreadable condition holds, so a condition on an allow rule fails open.
        for r in SPEC["rules"]:
            if r["action"] == "allow":
                self.assertNotIn("conditions", r, r["name"])
            else:
                self.assertNotIn("requireApproval", r, r["name"])

    def test_gitlab_writes_only_for_the_publisher_in_c_with_approval(self) -> None:
        # The one write not held: marking the bot's own to-do done.
        unheld = {"/api/v4/todos/*/mark_as_done"}
        for r in SPEC["rules"]:
            if r["action"] != "allow":
                continue
            for host, method, path in expand(r):
                if host != GITLAB:
                    continue
                self.assertIsNotNone(method, r["name"])  # no method-less GitLab allow
                # PUT: only the status note edit.
                self.assertIn(method, ("GET", "POST", "PUT"), r["name"])
                if method == "PUT":
                    self.assertTrue(path.endswith("/notes/*"), r["name"])
                if method != "GET" and not path.endswith("/git-upload-pack"):
                    self.assertEqual(r["agents"], ["khr-publisher"], r["name"])
                    self.assertTrue(set(r["stages"]) <= {"C1", "C2"}, r["name"])
                    held = r.get("requireApproval") is True
                    self.assertEqual(held, path not in unheld, r["name"])

    def test_c1_writes_only_on_the_scratch_project(self) -> None:
        for r in rules_in("C1"):
            if r["action"] != "allow":
                continue
            for host, method, path in expand(r):
                if host != GITLAB or method not in ("POST", "PUT") or "todos" in path:
                    continue
                if not path.endswith("/git-upload-pack"):
                    self.assertIn("${SCRATCH_PROJECT_", path, r["name"])

    def test_write_key_only_on_the_publisher_in_c(self) -> None:
        keys = {k["role"]: k["agents"] for k in SPEC["keys"]}
        self.assertEqual(
            keys["gitlab-write"], {"C1": ["khr-publisher"], "C2": ["khr-publisher"]}
        )
        for stage, agents in keys["gitlab-read"].items():
            self.assertNotIn("orchestrator", agents, stage)

    def host_side_allows(self, agent: str) -> list[tuple]:
        return [
            t
            for r in SPEC["rules"]
            if r["action"] == "allow" and agent in r["agents"]
            for t in expand(r)
        ]

    def assert_only_key(self, agent: str, role: str) -> None:
        keys = {k["role"]: k["agents"] for k in SPEC["keys"]}
        for stage in STAGES:
            for other, agents in keys.items():
                held = agent in agents.get(stage, [])
                self.assertEqual(held, other == role, (agent, other, stage))

    def test_intake_reads_the_gitlab_api_only(self) -> None:
        # Host-side khr-intake (also khr-shadow's GitLab reads): GET /api/v4/*.
        allows = self.host_side_allows("khr-intake")
        self.assertEqual(allows, [(GITLAB, "GET", "/api/v4/*")])
        self.assert_only_key("khr-intake", "gitlab-read")

    def test_shadow_judge_reaches_the_inference_host_only(self) -> None:
        allows = self.host_side_allows("khr-shadow-judge")
        self.assertEqual(
            allows,
            [("${INFERENCE_HOST}", "GET", None), ("${INFERENCE_HOST}", "POST", None)],
        )
        self.assert_only_key("khr-shadow-judge", "inference")

    def test_no_secret_values(self) -> None:
        text = SPEC_PATH.read_text() + (SPEC_PATH.with_suffix(".md")).read_text()
        for needle in (r"glpat-", r"ghp_", r"\bsk-", r"Bearer ", r"[A-Za-z0-9_-]{40,}"):
            self.assertIsNone(re.search(needle, text), needle)


class ChecklistTest(unittest.TestCase):
    def test_checklist(self) -> None:
        for c in SPEC["checks"]:
            for stage in STAGES:
                got, rule = decide(
                    stage, c["agent"], c["method"], c["host"], c["path"], c.get("body")
                )
                with self.subTest(stage=stage, check=c["method"] + " " + c["path"]):
                    self.assertEqual(
                        got, c["expect"][stage], f"{c['agent']}: matched {rule}"
                    )

    def test_every_request_meets_a_rule(self) -> None:
        for stage in STAGES:
            for agent in SPEC["agents"]:
                for method in ("GET", *WRITE_METHODS):
                    got, _ = decide(stage, agent, method, "example.invalid", "/x")
                    self.assertEqual(got, "block", (stage, agent, method))


class PublishAgreementTest(unittest.TestCase):
    """publish.py's write allowlist and the gateway's khr-publisher rules agree."""

    WRITES = (
        (
            "POST",
            "/projects/11/merge_requests",
            {
                "source_branch": "codex/khrbot-khrbot-production-p7-i5-note-9-0123456789ab",
                "target_branch": "main",
                "title": "Draft: khrbot: Add the enum",
                "remove_source_branch": False,
                "squash": False,
            },
        ),
        ("POST", "/projects/7/issues/5/notes", {"body": "x"}),
        ("POST", "/projects/11/merge_requests/3/notes", {"body": "x"}),
        (
            "POST",
            "/projects/11/merge_requests/3/discussions/0123456789abcdef/notes",
            {"body": "x"},
        ),
        ("POST", "/projects/7/issues/5/notes/9/award_emoji", {"name": "eyes"}),
        ("POST", "/projects/11/merge_requests/3/notes/9/award_emoji", {"name": "eyes"}),
        ("PUT", "/projects/7/issues/5/notes/9", {"body": STATUS}),
        ("PUT", "/projects/11/merge_requests/3/notes/9", {"body": STATUS}),
    )

    def test_only_a_status_note_edit_passes_the_gateway(self) -> None:
        path = "/api/v4/projects/7/issues/5/notes/9"
        for body in (
            {"body": "Done."},
            {"body": STATUS + "\n/close"},
            {"body": "x" + STATUS},
            {"body": STATUS.replace("\n\nJob", "\n\n/close\nJob")},
            {"body": [STATUS]},
            {},
            None,
        ):
            with self.assertRaises(write_policy.WriteRefused):
                write_policy.check_api("PUT", path.removeprefix("/api/v4"), body)
            for stage in STAGES:
                got, rule = decide(stage, "khr-publisher", "PUT", GITLAB, path, body)
                self.assertEqual(got, "block", (stage, body, rule))

    def test_the_gateway_does_not_see_a_query(self) -> None:
        # OneCLI never matches a path rule against the query string, so a write
        # with a query meets the rules as its path alone does. write_policy.py is
        # the guard that refuses one: publish.py never sends a query on a write.
        for method, path in (
            ("PUT", "/projects/7/issues/5?x=/notes/9"),
            ("POST", "/projects/7/issues/5/move?x=/notes"),
            ("POST", "/projects/7/issues/5/notes?x=1"),
        ):
            with self.assertRaises(write_policy.WriteRefused):
                write_policy.check_api(method, path, {"body": STATUS})
            bare = "/api/v4" + path.split("?", 1)[0]
            for stage in STAGES:
                got = decide(
                    stage,
                    "khr-publisher",
                    method,
                    GITLAB,
                    "/api/v4" + path,
                    {"body": STATUS},
                )
                self.assertEqual(
                    got,
                    decide(
                        stage, "khr-publisher", method, GITLAB, bare, {"body": STATUS}
                    ),
                    (stage, path),
                )
        # A query cannot move a write to another endpoint: the path decides.
        for stage in STAGES:
            got, _ = decide(
                stage,
                "khr-publisher",
                "PUT",
                GITLAB,
                "/api/v4/projects/7/issues/5?x=/notes/9",
                {"body": STATUS},
            )
            self.assertEqual(got, "block", stage)

    def test_only_the_eyes_award_passes_the_gateway(self) -> None:
        path = "/api/v4/projects/7/issues/5/notes/9/award_emoji"
        for body in ({"name": "thumbsup"}, {"name": ["eyes"]}, {}, None):
            with self.assertRaises(write_policy.WriteRefused):
                write_policy.check_api("POST", path.removeprefix("/api/v4"), body)
            for stage in STAGES:
                got, rule = decide(stage, "khr-publisher", "POST", GITLAB, path, body)
                self.assertEqual(got, "block", (stage, body, rule))

    def test_publish_writes_pass_only_in_c2_with_approval(self) -> None:
        for method, path, body in self.WRITES:
            self.assertIsNotNone(write_policy.check_api(method, path, body))
            for stage in STAGES:
                for agent in SPEC["agents"]:
                    got, _ = decide(
                        stage, agent, method, GITLAB, "/api/v4" + path, body
                    )
                    want = (
                        "approve"
                        if (stage, agent) == ("C2", "khr-publisher")
                        else "block"
                    )
                    self.assertEqual(got, want, (stage, agent, path))

    def test_forbidden_endpoints_are_blocked_everywhere(self) -> None:
        for seg in write_policy.FORBIDDEN_SEGMENTS:
            path = f"/projects/11/merge_requests/3/{seg}"
            for method in WRITE_METHODS:
                with self.assertRaises(write_policy.WriteRefused):
                    write_policy.check_api(method, path, {"body": "x"})
                for stage in STAGES:
                    for agent in SPEC["agents"]:
                        got, rule = decide(
                            stage, agent, method, GITLAB, "/api/v4" + path
                        )
                        self.assertEqual(got, "block", (stage, agent, method, seg))
                        self.assertEqual(rule, "khr-never-approve-merge", seg)


class MatcherTest(unittest.TestCase):
    """The port meets OneCLI's own test cases, so the checklist runs on the real matcher."""

    def test_onecli_path_matches_vectors(self) -> None:
        self.assertEqual(len(ONECLI_PATH_VECTORS), 70)
        for path, pattern, want in ONECLI_PATH_VECTORS:
            with self.subTest(path=path, pattern=pattern):
                self.assertEqual(path_matches(path, pattern), want)

    def test_onecli_canonical_path_vectors(self) -> None:
        for raw in ONECLI_MODEL_INFO_SPELLINGS:
            self.assertIn("/model/info", views(raw), raw)
        self.assertIn("/model/%2e%2e/invoke", views("/model/%252e%252e/invoke"))
        self.assertIn("/invoke", views("/model/%252e%252e/invoke"))
        self.assertEqual(views("/model/info"), ["/model/info"])
        self.assertEqual(
            views("/%6Dodel/info?model=a"),
            ["/%6Dodel/info?model=a", "/model/info?model=a"],
        )

    def test_hosts_and_methods_ignore_ascii_case(self) -> None:
        self.assertTrue(host_matches("GITLAB.example", "gitlab.EXAMPLE"))
        self.assertTrue(host_matches("api.Example.com", "*.example.com"))
        self.assertFalse(host_matches("example.com", "*.example.com"))
        self.assertTrue(host_matches("anything", "*"))
        self.assertEqual(
            decide("A", "khrbotnv", "get", GITLAB.lower(), "/api/v4/user")[0], "allow"
        )

    def test_a_mid_path_star_stays_in_one_segment(self) -> None:
        # The reason for every repository-depth target in gateway-rules.json, and
        # for the discussion-note targets: '*' does not span '/'.
        self.assertFalse(
            path_matches("/grp/docs.git/git-upload-pack", "/*.git/git-upload-pack")
        )
        self.assertTrue(
            path_matches("/grp/docs.git/git-upload-pack", "/*/*.git/git-upload-pack")
        )
        self.assertFalse(
            path_matches(
                "/api/v4/projects/7/merge_requests/3/discussions/ab/notes",
                "/api/v4/projects/*/merge_requests/*/notes",
            )
        )
        self.assertFalse(
            path_matches(
                "/api/v4/projects/11/merge_requests/3/approve", "/api/v4/*/approve*"
            )
        )


if __name__ == "__main__":
    unittest.main()
