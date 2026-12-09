"""The onecli-khr rule spec (container/spines/khr/gateway-rules.json).

A small model of the gateway matcher (first match wins; '*' spans '/'; paths are
matched as sent and decoded; a receive-pack rule also matches its discovery GET;
body conditions on block rules) runs the spec's own verification checklist for
every stage, and checks that the spec and publish.py's write allowlist agree.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
import urllib.parse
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


def glob(pattern: str, text: str) -> bool:
    rx = "".join(".*" if c == "*" else re.escape(c) for c in pattern)
    return re.fullmatch(rx, text, re.DOTALL) is not None


def views(path: str) -> list[str]:
    """As sent, decoded once and fully, each dot-resolved; with and without query."""
    raw, _, query = path.partition("?")
    forms = [raw]
    for _ in range(4):
        nxt = urllib.parse.unquote(forms[-1])
        if nxt == forms[-1]:
            break
        forms.append(nxt)
    out = []
    for form in forms:
        segs: list[str] = []
        for seg in form.split("/"):
            if seg in ("", "."):
                continue
            if seg == "..":
                if segs:
                    segs.pop()
            else:
                segs.append(seg)
        clean = "/" + "/".join(segs)
        out += [clean, f"{clean}?{query}"] if query else [clean]
    return out


def expand(rule: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    return [
        (t["host"], m, p)
        for t in rule["targets"]
        for m in t.get("methods", [None])
        for p in t.get("paths", [None])
    ]


def target_matches(host: str, method: str, path: str, t: tuple) -> bool:
    t_host, t_method, t_path = t
    if not glob(t_host, host):
        return False
    if t_path is None:
        return t_method is None or t_method == method
    if (t_method is None or t_method == method) and any(
        glob(t_path, v) for v in views(path)
    ):
        return True
    # A receive-pack rule also matches the push discovery GET, whatever its method.
    return (
        t_path.endswith("/git-receive-pack")
        and method == "GET"
        and any(v.endswith("/info/refs?service=git-receive-pack") for v in views(path))
    )


def conditions_hold(rule: dict[str, Any], body: dict[str, Any] | None) -> bool:
    for cond in rule.get("conditions", []):
        value = (body or {}).get(cond["key"])
        listed = isinstance(value, str) and any(
            glob(g.strip(), value) for g in cond["value"].split(",")
        )
        if (cond["operator"] == "in") != listed:
            return False
    return True


def decide(stage: str, agent: str, method: str, host: str, path: str, body=None):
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

    def test_a_write_with_a_query_is_blocked(self) -> None:
        for method, path in (
            ("PUT", "/projects/7/issues/5?x=/notes/9"),
            ("POST", "/projects/7/issues/5/move?x=/notes"),
            ("POST", "/projects/7/issues/5/notes?x=1"),
        ):
            with self.assertRaises(write_policy.WriteRefused):
                write_policy.check_api(method, path, {"body": STATUS})
            for stage in STAGES:
                got, rule = decide(
                    stage,
                    "khr-publisher",
                    method,
                    GITLAB,
                    "/api/v4" + path,
                    {"body": STATUS},
                )
                self.assertEqual(got, "block", (stage, path, rule))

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


if __name__ == "__main__":
    unittest.main()
