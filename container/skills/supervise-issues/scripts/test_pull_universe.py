#!/usr/bin/env python3
"""Tests for pull-universe.sh's GraphQL salvage logic.

The enrichment step lives inside a bash heredoc, so we can't import it. Instead
we extract the `gh_graphql` function body from the script and exercise it with a
mocked `subprocess.run`, pinning the exact bug that caused the "1/147 PRs"
enrichment collapse: `gh api graphql` exits non-zero on GraphQL *partial
success* (HTTP 200 with a valid `data` object AND an `errors` array, e.g. when a
few aliased numbers don't resolve). The old code treated rc!=0 as total failure
and discarded the whole batch. gh_graphql must now SALVAGE the data.

Run: python3 test_pull_universe.py
"""

import json
import os
import re
import subprocess
import sys
import types
import unittest
from pathlib import Path
from typing import ClassVar

SCRIPT = Path(__file__).resolve().parent / "pull-universe.sh"


def load_gh_graphql():
    """Extract the gh_graphql def from the shell script and compile it into a
    module with a controllable `subprocess` and `sys` (for stderr capture)."""
    src = SCRIPT.read_text()
    m = re.search(r"^def gh_graphql\(query\):.*?(?=\n^def )", src,
                  re.DOTALL | re.MULTILINE)
    assert m, "could not locate gh_graphql() in pull-universe.sh"
    mod = types.ModuleType("pu_graphql")
    # json is a real import the function relies on.
    import json as _json
    mod.json = _json
    mod.sys = sys
    # The function under test lives inside pull-universe.sh and has no importable
    # form. Executing the extracted source is the only way to test the real thing
    # rather than a copy that can drift from it.
    exec(compile(m.group(0), "gh_graphql", "exec"), mod.__dict__)  # noqa: S102
    return mod


def load_stopped_session_ids():
    """Extract stopped_session_ids() from pull-universe.sh's Step 1b heredoc (the
    cost-cap stamping step) into a module with a controllable `subprocess`,
    mirroring load_gh_graphql()'s extraction style."""
    src = SCRIPT.read_text()
    start = src.index("def stopped_session_ids():")
    end = src.index("stopped_ids = stopped_session_ids()")
    mod = types.ModuleType("pu_cost_status")
    # json is a real import the function relies on.
    import json as _json
    mod.json = _json
    exec(compile(src[start:end], "stopped_session_ids", "exec"), mod.__dict__)  # noqa: S102
    return mod


def load_classify_error_text():
    """Extract classify_error_text() (+ its signature-list module globals) from
    the Step-4b heredoc and compile it standalone."""
    src = SCRIPT.read_text()
    start = src.index("_PERMANENT_SIGNATURES")
    end = src.index("def ncl_last_outbound")
    mod = types.ModuleType("pu_classify")
    exec(compile(src[start:end], "classify_error_text", "exec"), mod.__dict__)  # noqa: S102
    return mod.classify_error_text


class FakeCompleted:
    def __init__(self, returncode, stdout, stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class GraphqlSalvage(unittest.TestCase):
    def setUp(self):
        self.mod = load_gh_graphql()

    def _patch(self, completed):
        fake_sub = types.SimpleNamespace(run=lambda *a, **k: completed)
        self.mod.subprocess = fake_sub

    def test_clean_success(self):
        self._patch(FakeCompleted(0, '{"data": {"repository": {"i1": {"state": "OPEN"}}}}'))
        out = self.mod.gh_graphql("{ q }")
        self.assertIsNotNone(out)
        self.assertEqual(out["data"]["repository"]["i1"]["state"], "OPEN")

    def test_partial_success_is_salvaged(self):
        # THE #1/147 BUG: rc=1, but valid data present alongside NOT_FOUND errors.
        body = (
            '{"data": {"repository": {"i1": {"state": "OPEN"}, "i9085": null}},'
            ' "errors": [{"type": "NOT_FOUND", "path": ["repository", "i9085"],'
            ' "message": "Could not resolve to an Issue with the number of 9085."}]}'
        )
        self._patch(FakeCompleted(1, body, "gh: Could not resolve..."))
        out = self.mod.gh_graphql("{ q }")
        self.assertIsNotNone(out, "partial-success data must be salvaged, not discarded")
        self.assertEqual(out["data"]["repository"]["i1"]["state"], "OPEN")

    def test_total_failure_returns_none(self):
        # Genuine failure: non-zero exit AND no usable data -> None (REST fallback).
        self._patch(FakeCompleted(1, "", "some transport error"))
        self.assertIsNone(self.mod.gh_graphql("{ q }"))

    def test_unparseable_stdout_returns_none(self):
        self._patch(FakeCompleted(0, "not json at all"))
        self.assertIsNone(self.mod.gh_graphql("{ q }"))

    def test_data_null_returns_none(self):
        # data: null with only errors -> nothing to salvage.
        self._patch(FakeCompleted(1, '{"data": null, "errors": [{"message": "x"}]}'))
        self.assertIsNone(self.mod.gh_graphql("{ q }"))


class CostStatusStamping(unittest.TestCase):
    """Step 1b stamps `cost_status` onto every gh-issue session from ONE `ncl
    cost-cap stopped` call, so scan.py can distinguish a session that's merely
    idle from one deliberately `stopped` pending a human cost decision (see
    scan.py::any_session_cost_stopped). A per-session `ncl cost-cap status` loop
    costs one mailbox round-trip per session (over an hour on prod). These tests
    pin the parsing/fallback logic — every non-clean-success path must degrade
    to None (every session 'unknown'), never raise — plus the wiring order."""

    STOPPED = ('{"ok": true, "data": {"count": 2, "stopped": ['
               '{"session_id": "sess-1", "status": "stopped"},'
               '{"session_id": "sess-2", "status": "stopped"}]}}')

    def setUp(self):
        self.mod = load_stopped_session_ids()
        self.calls = []

    def _patch(self, completed=None, raises=None):
        def run(cmd, *_a, **_k):
            self.calls.append(cmd)
            if raises is not None:
                raise raises
            return completed
        self.mod.subprocess = types.SimpleNamespace(run=run)

    def test_stopped_set_is_read_from_one_call(self):
        self._patch(FakeCompleted(0, self.STOPPED))
        self.assertEqual(self.mod.stopped_session_ids(), {"sess-1", "sess-2"})
        self.assertEqual(self.calls, [["ncl", "cost-cap", "stopped", "--json"]])

    def test_empty_stopped_set(self):
        self._patch(FakeCompleted(0, '{"data": {"count": 0, "stopped": []}}'))
        self.assertEqual(self.mod.stopped_session_ids(), set())

    def test_nonzero_returncode_is_none(self):
        self._patch(FakeCompleted(1, ""))
        self.assertIsNone(self.mod.stopped_session_ids())

    def test_empty_stdout_is_none(self):
        self._patch(FakeCompleted(0, "   "))
        self.assertIsNone(self.mod.stopped_session_ids())

    def test_unparseable_json_is_none(self):
        self._patch(FakeCompleted(0, "not json"))
        self.assertIsNone(self.mod.stopped_session_ids())

    def test_missing_stopped_list_is_none(self):
        self._patch(FakeCompleted(0, '{"data": {}}'))
        self.assertIsNone(self.mod.stopped_session_ids())

    def test_subprocess_exception_is_none(self):
        # e.g. a subprocess.TimeoutExpired — must degrade, never crash the pull.
        self._patch(raises=RuntimeError("boom"))
        self.assertIsNone(self.mod.stopped_session_ids())

    def test_step1b_runs_before_thread_grouping_and_feeds_final_payload(self):
        # Structural assertion: Step 1b reassigns GH_SESSIONS with cost_status
        # BEFORE Step 2 groups sessions into THREADS, and the SAME (now
        # cost_status-enriched) variable is what Step 5 writes as the
        # payload's "sessions" field — i.e. scan.py actually receives it.
        src = SCRIPT.read_text()
        step1b = src.index('s["cost_status"] = status')
        step2 = src.index('THREADS=$(echo "$GH_SESSIONS"')
        final_write = src.index('> "$TMPD/gh_sessions.json"')
        self.assertLess(step1b, step2, "cost_status stamping must happen before Step 2 groups sessions")
        self.assertLess(step2, final_write)


class ErrorClassification(unittest.TestCase):
    """last_outbound_error_class feeds scan.py's stopped+errored bounce limb.
    Mirror of container/agent-runner/src/transient-error.ts — a bounced a2a
    handoff (the #12097 shape) must classify as transient; a genuine 403 as
    permanent; a novel error as unknown; and a NORMAL reply as None (no false
    positive that would trigger a spurious nudge)."""

    def setUp(self):
        self.cet = load_classify_error_text()

    def test_not_logged_in_is_transient(self):
        self.assertEqual(self.cet("Not logged in · Please run /login"), "transient")

    def test_wrapped_error_result_is_transient(self):
        self.assertEqual(
            self.cet("Error: Claude Code returned an error result: Not logged in · Please run /login"),
            "transient")

    def test_billing_403_is_permanent(self):
        self.assertEqual(self.cet("Error: 403 billing_error: credit balance too low"), "permanent")

    def test_novel_error_is_unknown(self):
        self.assertEqual(self.cet("Error: something totally novel happened"), "unknown")

    def test_normal_reply_mentioning_login_is_not_an_error(self):
        # The critical false-positive guard: a real reply that happens to say
        # "login" must NOT class as an error (would trigger a spurious nudge).
        self.assertIsNone(self.cet("Here is my normal reply about a login button"))

    def test_fix_report_is_not_an_error(self):
        self.assertIsNone(self.cet("[Fix Report] shader-slang/slang#12097: done"))

    def test_empty_is_none(self):
        self.assertIsNone(self.cet(""))
        self.assertIsNone(self.cet(None))


class DispositionRehydration(unittest.TestCase):
    """pull-universe.sh must rehydrate each chain's disposition from the prior
    supervisor-state before scan.py classifies it — without it the HUMAN_OWNED
    gate always sees None and over-flags (the Tick-86 105->1 reconciliation
    noise that gave the LLM license to park the real #12097 nudge). We pin the
    rehydration expression the Step-4b block uses."""

    def test_step4b_rehydrates_prior_disposition(self):
        # Structural assertion: the Step-4b heredoc reads prior_state and copies
        # a prior snapshot's disposition onto the chain. This guards the wiring
        # (the heavy end-to-end path needs live ncl/gh and is covered by the
        # skill's own smoke run).
        src = SCRIPT.read_text()
        self.assertIn("prior_state = json.load", src)
        self.assertIn('prior_snap.get("disposition")', src)
        self.assertIn('chain["disposition"] = prior_snap["disposition"]', src)
        # And the state file is written BEFORE Step 4b runs (not only at Step 5).
        step4b = src.index("INCLUDE_CLOSED=\"$INCLUDE_CLOSED\" python3")
        state_write = src.index('printf \'%s\' "$STATE" > "$TMPD/state.json"')
        self.assertLess(state_write, step4b,
                        "state.json must be written before Step 4b for rehydration")



class FailedTurnSessionFacts(unittest.TestCase):
    """scan.py skips the failed-turn nudge when the session that wrote the newest
    outbound is in a paused agent group, so the pull names that session and stamps
    every session with its group's paused flag."""

    def test_step1_stamps_group_paused(self):
        src = SCRIPT.read_text()
        head = "GH_SESSIONS=$(GROUPS_JSON=\"$ALL_GROUPS\" python3 -c '"
        start = src.index(head) + len(head)
        code = src[start:src.index("' <<<\"$ALL_SESSIONS\")", start)]
        groups = {"data": [{"id": "ag-approver", "folder": "slang-pr-approver", "paused": 1},
                           {"id": "ag-fixer", "folder": "slang-fixer", "paused": 0}]}
        sessions = {"data": [{"id": f"s-{g}", "thread_id": "gh-issue-o/r-1", "agent_group_id": g}
                             for g in ("ag-approver", "ag-fixer", "ag-gone")]}
        r = subprocess.run([sys.executable, "-c", code], input=json.dumps(sessions), text=True,
                           capture_output=True, env={**os.environ, "GROUPS_JSON": json.dumps(groups)},
                           check=True)
        stamped = {s["id"]: s["group_paused"] for s in json.loads(r.stdout)}
        self.assertEqual(stamped, {"s-ag-approver": True, "s-ag-fixer": False, "s-ag-gone": False})

    def _load(self, name, end, **globals_):
        src = SCRIPT.read_text()
        start = src.index(f"def {name}(")
        mod = types.ModuleType(name)
        mod.__dict__.update(globals_)
        exec(compile(src[start:src.index(end, start)], name, "exec"), mod.__dict__)  # noqa: S102
        return getattr(mod, name)

    READS: ClassVar = {"s-fixer": ("2026-09-18T02:11:13Z", "Confirmed both refs are live."),
                       "s-approver": ("2026-11-16T06:47:41Z", "Sorry, something went wrong")}

    def test_full_pull_names_the_newest_outbound_session(self):
        ncl_last_outbound = self._load(
            "ncl_last_outbound", "def session_last_outbound",
            session_last_outbound=lambda sid: (*self.READS[sid], "chat"))
        self.assertEqual(ncl_last_outbound(["s-fixer", "s-approver"]),
                         ("2026-11-16T06:47:41Z", "Sorry, something went wrong", "s-approver"))

    def test_cached_pull_names_the_newest_outbound_session(self):
        cache = types.SimpleNamespace(cached_outbound=self.READS.get, outbound_is_current=lambda s: True)
        cached_chain_outbound = self._load(
            "cached_chain_outbound", "# --- Step 4b", cache=cache, sessions_by_id={}, outbound_read=set())
        self.assertEqual(cached_chain_outbound(["s-approver", "s-fixer"]),
                         ("2026-11-16T06:47:41Z", "Sorry, something went wrong", "s-approver", False))


def load_chain_bot_pr():
    """Extract FIXES_REF, pr_closes_issue() and chain_bot_pr() from the Step-4
    heredoc, with the script's bot_logins."""
    src = SCRIPT.read_text()
    start = src.index("FIXES_REF = re.compile")
    end = src.index("# --- Step 4a")
    mod = types.ModuleType("pu_bot_pr")
    mod.re = re
    mod.bot_logins = {"nv-slang-bot[bot]", "nv-slang-bot"}
    exec(compile(src[start:end], "chain_bot_pr", "exec"), mod.__dict__)  # noqa: S102
    return mod


class BotPrBinding(unittest.TestCase):
    """A chain binds the live bot PR that closes it even when the PR's branch
    names another issue, so the gate's cached pull agrees with the tick's."""

    chain_bot_pr = staticmethod(load_chain_bot_pr().chain_bot_pr)

    @staticmethod
    def _pr(n, head="", body="", closes=(), state="OPEN", author="nv-slang-bot"):
        return {"number": n, "state": state, "isDraft": False, "body": body,
                "headRefName": head, "author": author, "closes": list(closes)}

    def test_fix_issue_branch_still_wins(self):
        a = self._pr(20, head="fix/issue-13061")
        b = self._pr(30, head="fix/issue-13011", body="Fixes #13061")
        self.assertIs(self.chain_bot_pr({"prs": [b, a]}, 13061), a)

    def test_body_fixes_on_another_issues_branch_binds(self):
        pr = self._pr(14096, head="fix/issue-13011", body="Fixes #13061")
        self.assertIs(self.chain_bot_pr({"prs": [pr]}, 13061), pr)

    def test_closing_reference_without_body_binds(self):
        pr = self._pr(1080, head="dev/slangpy-fixer/1079", closes=[1079])
        self.assertIs(self.chain_bot_pr({"prs": [pr]}, 1079), pr)

    def test_open_preferred_over_merged_then_newest(self):
        merged = self._pr(50, body="Fixes #7", state="MERGED")
        old = self._pr(60, body="Fixes #7")
        new = self._pr(70, body="Fixes #7")
        self.assertIs(self.chain_bot_pr({"prs": [merged, old, new]}, 7), new)

    def test_closed_human_or_unrelated_pr_does_not_bind(self):
        prs = [self._pr(1, body="Fixes #7", state="CLOSED"),
               self._pr(2, body="Fixes #7", author="someone"),
               self._pr(3, body="Fixes #77"),
               self._pr(4, body="see #7")]
        self.assertIsNone(self.chain_bot_pr({"prs": prs}, 7))

    def test_self_pr_wins(self):
        own = {"number": 9, "state": "OPEN", "body": "", "headRefName": "x"}
        other = self._pr(10, body="Fixes #9")
        self.assertIs(self.chain_bot_pr({"self_pr": own, "prs": [other]}, 9), own)


class LinkedPrs(unittest.TestCase):
    """Every chain, open or closed, carries the PRs that name its issue, each marked ours or
    not, so scan.py can tell that a PR that is not ours superseded our work."""

    linked_prs = staticmethod(load_chain_bot_pr().linked_prs)

    @staticmethod
    def _pr(n, state, head="", body="", author="nv-slang-bot", closes=()):
        return {"number": n, "state": state, "body": body, "headRefName": head,
                "author": author, "closes": list(closes), "closedAt": "2026-12-15T01:16:00Z"}

    def test_our_closed_pr_and_their_closing_pr(self):
        ours = self._pr(14874, "CLOSED", head="fix/issue-14872", body="Fixes #14872")
        theirs = self._pr(15154, "MERGED", author="maintainer", closes=[14872])
        unrelated = self._pr(9, "OPEN", author="someone", body="see #14872")
        got = self.linked_prs({"prs": [ours, theirs, unrelated, dict(ours)]}, 14872)
        self.assertEqual([(p["number"], p["state"], p["ours"], p["closes"]) for p in got],
                         [(14874, "CLOSED", True, True), (15154, "MERGED", False, True)])

    def test_our_branch_counts_even_without_a_closing_reference(self):
        got = self.linked_prs({"prs": [self._pr(5, "CLOSED", head="fix/issue-7", author="x")]}, 7)
        self.assertEqual([(p["ours"], p["closes"]) for p in got], [(True, False)])

    def test_closed_stub_and_open_chain_both_carry_linked_prs(self):
        src = SCRIPT.read_text()
        step4b = src[src.index("# --- Step 4b"):]
        stub = step4b.index("if not is_open and not include_closed:")
        self.assertLess(step4b.index('"linked_prs": linked_prs(idata, issue)'), stub)


if __name__ == "__main__":
    unittest.main(verbosity=2)
