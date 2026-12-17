"""Tests for eval_run.py and the nanoclaw_evals metric.

Every external effect is a fake: the dispatcher records the `ncl` argv it would run,
the cost reader answers from a dict, `gh` answers from canned JSON, the verifier is a
real `tests/test.sh` written into a temporary bank (following the slang-eval-tasks
contract: AGENT_OUTPUT in, $REWARD_DIR/reward.txt out, exit 0), and the clock is a
counter the fake `sleep` advances. No test spawns `ncl` or `gh`, opens a socket or
reads a production path.

Runs under both `python3 -m unittest discover -s container/skills/eval-runner/scripts -p 'test_*.py'`
(what CI runs) and `python3 -m pytest container/skills/eval-runner/scripts -q`.
"""

import collections
import datetime as dt
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))


def load_module(name, path, env=None):
    saved = {k: os.environ.get(k) for k in (env or {})}
    os.environ.update(env or {})
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        # Dataclasses with postponed annotations resolve their module through
        # sys.modules, so the module is registered before it executes.
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


er = load_module("eval_run_under_test", os.path.join(HERE, "eval_run.py"))


def read_text(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def read_json(*parts):
    return json.loads(read_text(*parts))


TRIAGE_TEST_SH = """#!/usr/bin/env bash
# Reward 1 when the answer names the expected subsystem, else 0. Follows the bank's
# contract: AGENT_OUTPUT in, $REWARD_DIR/reward.txt out, nothing on stdout, exit 0.
set -u
REWARD_DIR="${REWARD_DIR:-/logs/verifier}"
mkdir -p "$REWARD_DIR"
want=$(cat "$(dirname "$0")/expected")
got=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("subsystem",""))' "$AGENT_OUTPUT" 2>/dev/null)
if [ "$got" = "$want" ]; then echo 1.0 > "$REWARD_DIR/reward.txt"; else echo 0.0 > "$REWARD_DIR/reward.txt"; fi
exit 0
"""


def write_task(bank, task_id, kind, expected="parser", timeout=120, test_sh=TRIAGE_TEST_SH, base_commit=None):
    """A task directory in the bank's layout, tasks/<kind>/<id>/; returns its manifest row."""
    rel = os.path.join("tasks", kind, task_id)
    d = os.path.join(bank, rel)
    os.makedirs(os.path.join(d, "tests"))
    with open(os.path.join(d, "instruction.md"), "w") as fh:
        fh.write(f"# {task_id}\n\nTriage this issue: the {expected} crashes on empty input.\n")
    with open(os.path.join(d, "task.toml"), "w") as fh:
        fh.write(f'version = "1.0"\nname = "{task_id}"\n\n[agent]\ntimeout_sec = {timeout}.0\n\n[verifier]\n'
                 f'timeout_sec = 30.0\n\n[metadata]\nkind = "{kind}"\nexpected_subsystem = "{expected}"\n'
                 f'labels = ["cuda"]\nnext_step = "fix"\n')
    with open(os.path.join(d, "tests", "expected"), "w") as fh:
        fh.write(expected + "\n")
    if test_sh is not None:
        with open(os.path.join(d, "tests", "test.sh"), "w") as fh:
            fh.write(test_sh)
    return {"task_id": task_id, "kind": kind, "path": rel, "repo": "shader-slang/slang",
            "issue": int(task_id.split("-")[-1]) if task_id.split("-")[-1].isdigit() else 0,
            "base_commit": base_commit or ("c" * 40), "size": {}}


def write_manifest(bank, rows):
    with open(os.path.join(bank, "MANIFEST.json"), "w") as fh:
        json.dump(rows, fh)


class FakeClock:
    def __init__(self, start=1_000_000.0):
        self.t = start

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeDispatcher:
    """Records every dispatch; `on_dispatch(task, repeat)` lets a test react (write an
    answer, raise) when a trial is handed out."""

    def __init__(self, on_dispatch=None, fail_ids=()):
        self.calls = []
        self.on_dispatch = on_dispatch
        self.fail_ids = set(fail_ids)

    def dispatch(self, task, repeat, prompt):
        tid = er.trial_id(task.id, repeat)
        self.calls.append((tid, prompt))
        if tid in self.fail_ids or task.id in self.fail_ids:
            raise RuntimeError("ncl tasks create failed (exit 1): CLI access is scoped to this agent group.")
        if self.on_dispatch:
            self.on_dispatch(task, repeat)
        return er.Dispatched(session_id=f"sess-{tid}", series_id=f"eval-{task.kind}-{task.id}-r{repeat}-ab12")


class FakeGh:
    def __init__(self, pulls=None, checks=None, status=None):
        self.pulls = pulls or []
        self.checks = checks or {}
        self.status = status or {}
        self.paths = []

    def __call__(self, path):
        self.paths.append(path)
        if "/pulls?" in path:
            return self.pulls
        if "/check-runs" in path:
            sha = path.split("/commits/")[1].split("/")[0]
            return {"total_count": len(self.checks.get(sha, [])), "check_runs": self.checks.get(sha, [])}
        if path.endswith("/status"):
            sha = path.split("/commits/")[1].split("/")[0]
            return {"state": "pending", "statuses": self.status.get(sha, [])}
        raise RuntimeError(f"unexpected path {path}")


def pr(number, task_id, repeat, sha, job_id="job-1"):
    return {"number": number, "html_url": f"u{number}", "draft": True, "title": f"[{task_id}#r{repeat}] fix",
            "state": "open", "head": {"ref": er.fixer_branch(job_id, task_id, repeat), "sha": sha}}


class BankTest(unittest.TestCase):
    def setUp(self):
        self.bank = tempfile.mkdtemp(prefix="eval-bank.")

    def tearDown(self):
        shutil.rmtree(self.bank, ignore_errors=True)

    def test_manifest_drives_selection_order_kind_and_base_commit(self):
        r2 = write_task(self.bank, "slang-2", "triage", timeout=300, base_commit="b" * 40)
        r1 = write_task(self.bank, "slang-1", "triage", base_commit="a" * 40)
        f1 = write_task(self.bank, "slang-9", "fixer")
        write_task(self.bank, "slang-7", "triage")  # on disk but not in the manifest: not selected
        ghost = {"task_id": "slang-404", "kind": "triage", "path": "tasks/triage/slang-404", "base_commit": "d" * 40}
        write_manifest(self.bank, [r2, r1, f1, ghost])
        logs = []
        tasks = er.load_bank(self.bank, "triage", logs.append)
        self.assertEqual([t.id for t in tasks], ["slang-2", "slang-1"])  # manifest order, not sorted
        self.assertEqual(tasks[0].agent_timeout_sec, 300)
        self.assertEqual(tasks[0].base_commit, "b" * 40)
        self.assertEqual(tasks[1].manifest["path"], "tasks/triage/slang-1")
        self.assertEqual(tasks[0].metadata["expected_subsystem"], "parser")
        self.assertTrue(any("slang-404" in line and "skipped" in line for line in logs))
        self.assertEqual([t.id for t in er.load_bank(self.bank, "fixer")], ["slang-9"])

    def test_without_a_manifest_the_bank_is_walked_and_sorted(self):
        write_task(self.bank, "slang-2", "triage")
        write_task(self.bank, "slang-1", "triage")
        write_task(self.bank, "slang-3", "fixer")
        tasks = er.load_bank(self.bank, "triage")
        self.assertEqual([t.id for t in tasks], ["slang-1", "slang-2"])
        self.assertIsNone(tasks[0].base_commit)

    def test_kind_falls_back_to_tags_then_path(self):
        self.assertEqual(er.task_kind({"metadata": {"tags": ["x", "Fixer"]}}, "misc/a"), "fixer")
        self.assertEqual(er.task_kind({}, os.path.join("bank", "triage", "a")), "triage")
        self.assertEqual(er.task_kind({"metadata": {"category": "triage"}}, "a"), "triage")
        self.assertEqual(er.task_kind({}, "a"), "unknown")

    def test_prompt_carries_instruction_and_per_repeat_contract_but_not_metadata(self):
        write_task(self.bank, "slang-1", "triage")
        task = er.load_bank(self.bank, "triage")[0]
        prompt = er.build_prompt(task, 2, "slang-coworkers/slang-eval", "job-1")
        self.assertIn("Triage this issue", prompt)
        self.assertIn("trial id: slang-1#r2", prompt)
        self.assertIn("/workspace/agent/eval/slang-1/r2/answer.json", prompt)
        for key in ("subsystem", "severity", "next_step", "labels"):
            self.assertIn(key, prompt)
        for hidden in ("expected_subsystem", "cuda", '"fix"'):
            self.assertNotIn(hidden, prompt)
        write_task(self.bank, "slang-5", "fixer")
        fprompt = er.build_prompt(er.load_bank(self.bank, "fixer")[0], 1, "slang-coworkers/slang-trial-ab12", "job-1")
        self.assertIn("\nTrial repository: slang-coworkers/slang-trial-ab12\n", fprompt)
        self.assertIn("DRAFT pull request on slang-coworkers/slang-trial-ab12", fprompt)
        self.assertIn("its master branch is the commit the task starts from", fprompt)
        self.assertIn("do not read any other copy of the project's code", fprompt)
        self.assertIn('branch named exactly "eval/job-1/slang-5-r1"', fprompt)
        self.assertIn('"[slang-5#r1]"', fprompt)
        self.assertIn("Never push to or open anything on shader-slang/*", fprompt)

    def test_trial_repos_give_every_planned_trial_its_own_repository(self):
        write_task(self.bank, "slang-5", "fixer")
        task = er.load_bank(self.bank, "fixer")[0]
        path = os.path.join(self.bank, "repos.json")

        def load(doc, plan):
            with open(path, "w") as fh:
                json.dump(doc, fh)
            return er.load_trial_repos(path, plan)

        plan = [(task, 1), (task, 2)]
        doc = {"slang-5-r1": {"repo": "o/slang-trial-a", "base": "b" * 40, "master": None},
               "slang-5-r2": "o/slang-trial-b", "slang-9-r1": "o/slang-trial-c"}
        self.assertEqual(load(doc, plan), {"slang-5-r1": "o/slang-trial-a", "slang-5-r2": "o/slang-trial-b"})
        with self.assertRaisesRegex(ValueError, "slang-5-r2"):
            load({"slang-5-r1": "o/slang-trial-a"}, plan)
        with self.assertRaisesRegex(ValueError, "slang-5-r1"):
            load({"slang-5-r1": "not a repo", "slang-5-r2": "o/b"}, plan)
        with self.assertRaisesRegex(ValueError, "share"):
            load({"slang-5-r1": "o/slang-trial-a", "slang-5-r2": "o/slang-trial-a"}, plan)

    def test_toml_subset_parser_matches_tomllib_shape(self):
        doc = er.parse_toml('version = "1.0"\n[metadata]\nkind = "triage"\ntags = ["a", "b"]\nn = 3\nok = true\n'
                            '[agent]\ntimeout_sec = 600.0\n')
        self.assertEqual(doc["metadata"]["tags"], ["a", "b"])
        self.assertEqual(doc["metadata"]["n"], 3)
        self.assertIs(doc["metadata"]["ok"], True)
        self.assertEqual(doc["agent"]["timeout_sec"], 600.0)
        saved = sys.modules.pop("tomllib", None)
        sys.modules["tomllib"] = None  # makes `import tomllib` raise ImportError
        try:
            doc2 = er.parse_toml('[metadata]\nkind = "fixer" # comment\ntags = ["x", "y,z"]\n[verifier]\ntimeout_sec = 30\n')
        finally:
            if saved is not None:
                sys.modules["tomllib"] = saved
            else:
                sys.modules.pop("tomllib", None)
        self.assertEqual(doc2, {"metadata": {"kind": "fixer", "tags": ["x", "y,z"]}, "verifier": {"timeout_sec": 30}})


class DispatcherTest(unittest.TestCase):
    def test_ncl_command_is_a_one_shot_task_on_the_eval_group_with_an_iso_timestamp(self):
        now = dt.datetime(2026, 10, 16, 9, 30, 15, 123456, tzinfo=dt.timezone.utc)
        d = er.NclDispatcher("eval-slang-triage", now=lambda: now)
        task = er.Task("slang-1", "/bank/tasks/triage/slang-1", "triage", "x", {}, 100, 30)
        cmd = d.command(task, 2, "PROMPT")
        self.assertEqual(cmd[:4], ["tasks", "create", "--group", "eval-slang-triage"])
        self.assertEqual(cmd[cmd.index("--name") + 1], "eval-triage-slang-1-r2")
        self.assertEqual(cmd[cmd.index("--process-after") + 1], "2026-10-16T09:30:15Z")
        self.assertEqual(cmd[cmd.index("--prompt") + 1], "PROMPT")
        self.assertNotIn("--recurrence", cmd)

    def test_dispatch_parses_the_bridge_reply_and_fails_loudly_otherwise(self):
        seen = []

        def run(argv, timeout=None, **kw):
            seen.append(argv)
            out = json.dumps({"id": 1, "ok": True, "data": {"session_id": "s-1", "series_id": "eval-triage-slang-1-r1-9f3a"}})
            return subprocess.CompletedProcess(argv, 0, out, "")
        task = er.Task("slang-1", "/bank", "triage", "x", {}, 100, 30)
        got = er.NclDispatcher("g", run=run).dispatch(task, 1, "P")
        self.assertEqual((got.session_id, got.series_id), ("s-1", "eval-triage-slang-1-r1-9f3a"))
        self.assertEqual(seen[0][0], "ncl")
        self.assertEqual(seen[0][-1], "--json")

        def denied(argv, timeout=None, **kw):
            return subprocess.CompletedProcess(argv, 1, "", "CLI access is scoped to this agent group.")
        with self.assertRaises(RuntimeError) as ctx:
            er.NclDispatcher("g", run=denied).dispatch(task, 1, "P")
        self.assertIn("scoped to this agent group", str(ctx.exception))

    def test_cost_reader_reads_spent_usd_and_stops_after_a_scope_denial(self):
        def run(argv, timeout=None, **kw):
            out = json.dumps({"ok": True, "data": {"session_id": argv[4], "status": "ok", "spent_usd": 2.75}})
            return subprocess.CompletedProcess(argv, 0, out, "")
        self.assertEqual(er.NclCostReader(run)("s-1"), 2.75)

        calls = []

        def denied(argv, timeout=None, **kw):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 1, "", 'CLI access is scoped to this agent group. Cannot access "cost-cap".')
        reader = er.NclCostReader(denied)
        self.assertIsNone(reader("s-1"))
        self.assertIsNone(reader("s-2"))
        self.assertEqual(len(calls), 1, "a scope denial is remembered; the CLI is not asked again")

        def unknown(argv, timeout=None, **kw):
            return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": True, "data": {"status": "unknown"}}), "")
        self.assertIsNone(er.NclCostReader(unknown)("s-3"))

    def test_gh_get_pins_the_method(self):
        seen = []

        def run(argv, timeout=None, **kw):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, "[]", "")
        er.GhGet(run)("repos/slang-coworkers/slang-eval/pulls?state=all")
        self.assertEqual(seen[0][:4], ["gh", "api", "--method", "GET"])

    def test_a_timeout_is_a_failed_read_not_a_crash(self):
        waits = []

        def stalled(argv, timeout=None, **kw):
            waits.append(timeout)
            raise subprocess.TimeoutExpired(argv, timeout)
        reader = er.NclCostReader(stalled)
        self.assertIsNone(reader("s-1"))
        self.assertIsNone(reader("s-2"))
        self.assertEqual(waits, [90, 90], "a timeout is not a denial; the next read asks again")
        with self.assertRaisesRegex(RuntimeError, "timed out after 120s"):
            er.GhGet(stalled)("repos/slang-coworkers/slang-eval/pulls?state=all")


GROUP_ROWS = {"ok": True, "data": [{"id": "ag-1", "name": "Eval Slang Triage", "folder": "eval-slang-triage"},
                                   {"id": "ag-2", "name": "Eval Slang Reviewer", "folder": "eval-slang-reviewer"}]}


class ResolveGroupTest(unittest.TestCase):
    def run_ok(self, argv, timeout=None, **kw):
        self.calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(GROUP_ROWS), stderr="")

    def test_missing_ncl_is_a_runtime_error_the_cli_falls_back_from(self):
        def no_ncl(argv, timeout=None, **kw):
            raise FileNotFoundError("ncl")
        with self.assertRaises(RuntimeError):
            er.resolve_group("eval-slang-reviewer", no_ncl)

    def setUp(self):
        self.calls = []

    def test_folder_resolves_to_the_id_ncl_tasks_create_needs(self):
        self.assertEqual(er.resolve_group("eval-slang-reviewer", self.run_ok), ("ag-2", "eval-slang-reviewer"))
        self.assertEqual(self.calls[0][:3], ["ncl", "groups", "list"])

    def test_id_resolves_to_its_folder_for_the_answer_mount(self):
        self.assertEqual(er.resolve_group("ag-1", self.run_ok), ("ag-1", "eval-slang-triage"))

    def test_unknown_folder_is_an_error_before_anything_is_planned(self):
        with self.assertRaises(RuntimeError):
            er.resolve_group("eval-nowhere", self.run_ok)

    def test_unlisted_id_is_kept_as_both(self):
        self.assertEqual(er.resolve_group("ag-9", self.run_ok), ("ag-9", "ag-9"))


class JudgeEnvTest(unittest.TestCase):
    def test_verifier_gets_the_gateway_route_and_a_placeholder_token(self):
        env = er.judge_env({"ANTHROPIC_BASE_URL": "http://127.0.0.1:37469"})
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://inference-api.nvidia.com")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], er.JUDGE_PLACEHOLDER_TOKEN)

    def test_existing_credential_and_explicit_route_are_respected(self):
        env = er.judge_env({"EVAL_JUDGE_BASE_URL": "https://gw.example", "ANTHROPIC_API_KEY": "k"})
        self.assertEqual(env, {"ANTHROPIC_BASE_URL": "https://gw.example"})
        self.assertEqual(er.judge_env({"EVAL_JUDGE_BASE_URL": ""}), {})

    def test_a_pinned_judge_model_reaches_both_verifier_overrides(self):
        self.assertEqual(er.judge_env({"EVAL_JUDGE_BASE_URL": ""}, model="judge-1"),
                         {"REVIEW_JUDGE_MODEL": "judge-1", "REPLY_JUDGE_MODEL": "judge-1"})
        self.assertEqual(er.judge_env({"ANTHROPIC_API_KEY": "k"}, model="judge-1")["REVIEW_JUDGE_MODEL"], "judge-1")

    def test_the_judge_model_is_read_from_either_verifier_summary(self):
        d = tempfile.mkdtemp(prefix="eval-judge.")
        try:
            self.assertIsNone(er.verifier_judge_model(d))
            for doc, want in (({"judge": "sonnet-x"}, "sonnet-x"), ({"judge": {"model": "opus-y", "score": 1}}, "opus-y"),
                              ({"judge": None, "reason": "no judge endpoint"}, None)):
                with open(os.path.join(d, "summary.json"), "w") as fh:
                    json.dump(doc, fh)
                self.assertEqual(er.verifier_judge_model(d), want)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class FreezeTest(unittest.TestCase):
    def test_model_resolution_never_reports_an_alias_as_an_id(self):
        env = {"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-1-20250805", "ANTHROPIC_MODEL": "sonnet",
               "ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-4-5-20250929"}
        self.assertEqual(er.resolve_model("claude-fable-5-1", env)["model_id"], "claude-fable-5-1")
        r = er.resolve_model("opus", env)
        self.assertEqual((r["model_id"], r["alias"], r["source"]),
                         ("claude-opus-4-1-20250805", "opus", "ANTHROPIC_DEFAULT_OPUS_MODEL"))
        r = er.resolve_model(None, env)  # nothing configured → ANTHROPIC_MODEL, itself an alias
        self.assertEqual(r["model_id"], "claude-sonnet-4-5-20250929")
        r = er.resolve_model("haiku", {})
        self.assertIsNone(r["model_id"])
        self.assertEqual(r["alias"], "haiku")
        self.assertIn("unresolved", r["note"])
        self.assertIsNone(er.resolve_model("opus", {"ANTHROPIC_DEFAULT_OPUS_MODEL": "opus"})["model_id"])

    def test_freeze_group_reads_config_and_records_a_failure(self):
        def run(argv, timeout=None, **kw):
            self.assertEqual(argv[:6], ["ncl", "groups", "config", "get", "--id", "eval-slang-triage"])
            data = {"provider": "claude", "model": "opus", "effective_model": "opus", "effort": "high", "speed": "",
                    "image_tag": "v42", "cli_scope": "group", "agent_provider": "claude", "skills": ["a"]}
            return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": True, "data": data}), "")
        f = er.freeze_group("eval-slang-triage", run, {"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-4-1-20250805"})
        self.assertEqual(f["model"]["model_id"], "claude-opus-4-1-20250805")
        self.assertEqual((f["effort"], f["image_tag"], f["agent_provider"]), ("high", "v42", "claude"))

        def denied(argv, timeout=None, **kw):
            return subprocess.CompletedProcess(argv, 1, "", "CLI access is scoped to this agent group.")
        f = er.freeze_group("g", denied, {})
        self.assertIn("scoped", f["error"])
        self.assertIsNone(f["model"]["model_id"])

    def test_freeze_skills_reads_the_fetch_stamps(self):
        root = tempfile.mkdtemp(prefix="skills.")
        try:
            os.makedirs(os.path.join(root, "a", "ext"))
            os.makedirs(os.path.join(root, "a", "local"))
            with open(os.path.join(root, "a", "ext", "SKILL.md"), "w") as fh:
                fh.write("---\nname: ext\ngithub-ref: refs/heads/main\ngithub-tree-sha: abc123\n---\nbody\n")
            with open(os.path.join(root, "a", "local", "SKILL.md"), "w") as fh:
                fh.write("---\nname: local\n---\nbody\n")
            pin = er.freeze_skills((os.path.join(root, "a"), os.path.join(root, "missing")))
            self.assertEqual(pin["ext"]["tree_sha"], "abc123")
            self.assertEqual(pin["ext"]["ref"], "refs/heads/main")
            self.assertIsNone(pin["local"]["tree_sha"])
        finally:
            shutil.rmtree(root, ignore_errors=True)


class ScorerTest(unittest.TestCase):
    def setUp(self):
        self.bank = tempfile.mkdtemp(prefix="eval-bank.")
        self.out = tempfile.mkdtemp(prefix="eval-out.")

    def tearDown(self):
        shutil.rmtree(self.bank, ignore_errors=True)
        shutil.rmtree(self.out, ignore_errors=True)

    def _answer(self, doc):
        p = os.path.join(self.out, "answer.json")
        with open(p, "w") as fh:
            json.dump(doc, fh)
        return p

    def test_triage_reward_from_reward_dir(self):
        write_task(self.bank, "slang-1", "triage")
        task = er.load_bank(self.bank, "triage")[0]
        vdir = os.path.join(self.out, "verifier")
        reward, _ = er.score_triage(task, self._answer({"subsystem": "parser", "severity": "high",
                                                        "next_step": "repro", "labels": ["bug"]}), vdir)
        self.assertEqual(reward, 1.0)
        self.assertTrue(os.path.isfile(os.path.join(vdir, "reward.txt")))
        self.assertTrue(os.path.isfile(os.path.join(vdir, "test.log")))
        reward, _ = er.score_triage(task, self._answer({"subsystem": "emit"}), vdir)
        self.assertEqual(reward, 0.0)

    def test_triage_reward_from_stdout_and_unknown_when_absent(self):
        write_task(self.bank, "slang-2", "triage", test_sh="#!/usr/bin/env bash\necho scoring\necho 0.5\n")
        write_task(self.bank, "slang-3", "triage", test_sh="#!/usr/bin/env bash\necho nothing numeric\nexit 3\n")
        write_task(self.bank, "slang-4", "triage", test_sh=None)
        by = {t.id: t for t in er.load_bank(self.bank, "triage")}
        reward, _ = er.score_triage(by["slang-2"], self._answer({"subsystem": "x"}), os.path.join(self.out, "v"))
        self.assertEqual(reward, 0.5)
        reward, why = er.score_triage(by["slang-3"], self._answer({"subsystem": "x"}), os.path.join(self.out, "v3"))
        self.assertIsNone(reward)
        self.assertIn("wrote no reward", why)
        self.assertEqual(er.score_triage(by["slang-4"], "/nonexistent", self.out), (None, "task has no tests/test.sh"))

    def test_ci_verdict_mapping(self):
        def done(name, c):
            return {"name": name, "status": "completed", "conclusion": c}
        self.assertEqual(er.ci_verdict([done("build", "success"), done("test", "skipped")], [])[0], "green")
        self.assertEqual(er.ci_verdict([done("build", "success"), done("test", "failure")], [])[0], "red")
        self.assertEqual(er.ci_verdict([done("build", "success"), {"name": "t", "status": "in_progress"}], [])[0], "pending")
        self.assertEqual(er.ci_verdict([], [])[0], "none")
        self.assertEqual(er.ci_verdict([], [{"context": "ci/x", "state": "error"}])[0], "red")
        self.assertEqual(er.ci_verdict([], [{"context": "ci/x", "state": "success"}])[0], "green")
        self.assertEqual(er.ci_verdict([{"name": "a", "status": "queued"}, done("b", "timed_out")], [])[0], "red")
        # With a check name only that run counts: a failing label check and a pending
        # upstream job do not decide the verdict, and statuses are ignored.
        runs = [done("Verify PR Labels", "failure"), {"name": "build-windows", "status": "queued"}, done("eval-ci", "success")]
        self.assertEqual(er.ci_verdict(runs, [{"context": "ci/x", "state": "error"}], only="eval-ci")[0], "green")
        self.assertEqual(er.ci_verdict(runs[:2], [], only="eval-ci"), ("none", 'the repository reported no "eval-ci" check run for the PR head'))
        self.assertEqual(er.ci_verdict([done("eval-ci", "failure")], [], only="eval-ci")[0], "red")
        self.assertEqual(er.ci_verdict([{"name": "eval-ci", "status": "in_progress"}], [], only="eval-ci")[0], "pending")

    def test_fixer_poll_matches_the_repeat_not_just_the_task(self):
        gh = FakeGh(pulls=[pr(7, "slang-1", 1, "aaa"), pr(8, "slang-1", 2, "bbb"),
                           {"number": 9, "html_url": "u9", "draft": False, "title": "[slang-2#r1] by title only",
                            "state": "open", "head": {"ref": "fix/other", "sha": "ccc"}}])
        task = er.Task("slang-1", "/b", "fixer", "x", {}, 100, 30)
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 2, "job-1")["head_sha"], "bbb")
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-1")["number"], 7)
        self.assertIsNone(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 3, "job-1"))
        t2 = er.Task("slang-2", "/b", "fixer", "x", {}, 1, 1)
        self.assertIsNone(er.poll_fixer(gh, "slang-coworkers/slang-eval", t2, 1, "job-1"), "the title is not a key")
        self.assertTrue(gh.paths[0].startswith("repos/slang-coworkers/slang-eval/pulls?"))

    def test_fixer_poll_keeps_two_jobs_on_one_fork_apart(self):
        # Two jobs run the same task on the same fork at the same time: each trial takes
        # only the PR on its own job's branch, though both PRs carry the title tag
        # [slang-1#r1], and a job id that extends another's ("job-1" in "job-10") or a
        # longer repeat number ("-r1" in "-r10") does not match either.
        prs = [pr(21, "slang-1", 1, "b", job_id="job-k3"), pr(20, "slang-1", 1, "a", job_id="job-opus"),
               pr(22, "slang-1", 1, "c", job_id="job-10"), pr(23, "slang-1", 10, "d", job_id="job-1")]
        gh = FakeGh(pulls=prs)
        task = er.Task("slang-1", "/b", "fixer", "x", {}, 100, 30)
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-opus")["number"], 20)
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-k3")["number"], 21)
        self.assertIsNone(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-1"))
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 10, "job-1")["head_ref"],
                         "eval/job-1/slang-1-r10")

    def test_fixer_job_id_must_fit_in_a_branch_name(self):
        for bad in ("job one", "job/1", "-job", "job..1", "job.lock"):
            self.assertIsNone(er.FIXER_JOB_ID_RE.fullmatch(bad), bad)
        self.assertTrue(er.FIXER_JOB_ID_RE.fullmatch(er.make_job_id("fixer", "Kimi K3 arm", dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc))))
        with mock.patch.object(er, "resolve_group", side_effect=AssertionError("refused before any lookup")):
            self.assertEqual(er.main(["--bank", self.bank, "--kind", "fixer", "--group", "g", "--job-id", "k3/arm",
                                      "--variant", "k3", "--quiet"]), 2)

    def test_fixer_poll_ignores_pull_requests_from_before_the_dispatch(self):
        # A closed PR of an earlier job carries the same tag. With the dispatch time it is
        # skipped; a PR created after the dispatch is taken; one with no created_at (a stub) is accepted.
        old = dict(pr(3, "slang-1", 1, "old"), state="closed", created_at="2026-10-16T15:51:00Z")
        new = dict(pr(12, "slang-1", 1, "new"), created_at="2026-11-04T18:30:00Z")
        undated = pr(13, "slang-1", 2, "und")
        gh = FakeGh(pulls=[new, old, undated])
        task = er.Task("slang-1", "/b", "fixer", "x", {}, 100, 30)
        dispatch = er.pr_created_at({"created_at": "2026-11-04T18:00:00Z"})
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-1", not_before=dispatch)["number"], 12)
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 1, "job-1")["number"], 12)
        self.assertEqual(er.poll_fixer(gh, "slang-coworkers/slang-eval", task, 2, "job-1", not_before=dispatch)["number"], 13)
        gh_old_only = FakeGh(pulls=[old])
        self.assertIsNone(er.poll_fixer(gh_old_only, "slang-coworkers/slang-eval", task, 1, "job-1", not_before=dispatch))
        self.assertEqual(er.poll_fixer(gh_old_only, "slang-coworkers/slang-eval", task, 1, "job-1")["number"], 3)
        self.assertIsNone(er.pr_created_at({"created_at": "not a date"}))


class StatisticsTest(unittest.TestCase):
    def test_aggregate_tasks_mean_pass_at_k_min_max_and_low_signal(self):
        trials = [
            {"task_id": "a", "repeat": 1, "reward": 1.0, "base_commit": "x"}, {"task_id": "a", "repeat": 2, "reward": 0.0},
            {"task_id": "a", "repeat": 3, "reward": 1.0},
            {"task_id": "b", "repeat": 1, "reward": 0.5}, {"task_id": "b", "repeat": 2, "reward": 0.5},
            {"task_id": "c", "repeat": 1, "reward": None, "status": "timeout"},
        ]
        agg = er.aggregate_tasks(trials)
        self.assertEqual((agg["a"]["mean"], agg["a"]["pass_at_k"], agg["a"]["min"], agg["a"]["max"]), (0.6667, 1.0, 0.0, 1.0))
        self.assertTrue(agg["a"]["low_signal"])
        self.assertEqual(agg["a"]["base_commit"], "x")
        self.assertEqual((agg["b"]["mean"], agg["b"]["pass_at_k"]), (0.5, 0.0))
        self.assertFalse(agg["b"]["low_signal"])
        self.assertEqual((agg["c"]["mean"], agg["c"]["scored"], agg["c"]["repeats"]), (None, 0, 1))
        self.assertFalse(agg["c"]["low_signal"])

    def test_low_signal_uses_the_kind_gap_for_continuous_rewards(self):
        trials = [{"task_id": "r", "repeat": 1, "reward": 0.61}, {"task_id": "r", "repeat": 2, "reward": 0.55},
                  {"task_id": "s", "repeat": 1, "reward": 0.72}, {"task_id": "s", "repeat": 2, "reward": 0.36}]
        strict = er.aggregate_tasks(trials)
        self.assertTrue(strict["r"]["low_signal"] and strict["s"]["low_signal"])
        review = er.aggregate_tasks(trials, er.LOW_SIGNAL_GAP["review"])
        self.assertFalse(review["r"]["low_signal"])
        self.assertTrue(review["s"]["low_signal"])
        self.assertEqual(er.LOW_SIGNAL_GAP["triage"], 1e-9)

    def test_bootstrap_ci_is_seeded_and_brackets_the_mean(self):
        diffs = [0.1, 0.2, 0.0, 0.3, 0.1, 0.2, 0.4, 0.0, 0.1, 0.2]
        ci = er.bootstrap_ci(diffs)
        self.assertEqual(ci, er.bootstrap_ci(diffs))
        self.assertLess(ci[0], sum(diffs) / len(diffs))
        self.assertGreater(ci[1], sum(diffs) / len(diffs))
        self.assertGreater(ci[0], 0.0)
        self.assertIsNone(er.bootstrap_ci([0.5]))

    def test_compare_is_paired_over_task_means_and_flags_smoke_signal(self):
        def trials(scores):
            return [{"task_id": tid, "repeat": k + 1, "reward": r} for tid, rs in scores.items() for k, r in enumerate(rs)]
        baseline = trials({"a": [1.0, 0.0, 1.0], "b": [0.0, 0.0, 0.0], "c": [1.0, 1.0, 1.0], "d": [None, None, None]})
        variant = trials({"a": [1.0, 1.0, 1.0], "b": [0.0, 0.0, 0.0], "c": [0.0, 1.0, 1.0], "e": [1.0]})
        c = er.compare_jobs(baseline, variant)
        self.assertEqual(c["tasks_compared"], 3)
        self.assertTrue(c["smoke_signal"])
        rows = {r["task_id"]: r for r in c["rows"]}
        self.assertEqual(rows["a"]["delta"], 0.3333)
        self.assertEqual(rows["c"]["delta"], -0.3333)
        self.assertEqual((c["wins"], c["losses"], c["ties"]), (1, 1, 1))
        self.assertEqual(c["paired_delta_mean"], 0.0)
        self.assertEqual(c["low_signal_tasks"], ["a", "c"])
        self.assertEqual(c["variant_only"], ["e"])
        self.assertEqual(c["baseline_only"], ["d"])
        self.assertIsNotNone(c["paired_delta_ci95"])
        self.assertFalse(c["significant"])
        big_b = trials({f"t{i}": [0.0, 0.0] for i in range(31)})
        big_v = trials({f"t{i}": [1.0, 1.0] for i in range(31)})
        big = er.compare_jobs(big_b, big_v)
        self.assertFalse(big["smoke_signal"])
        self.assertTrue(big["significant"])
        self.assertEqual(big["paired_delta_ci95"], [1.0, 1.0])


class BudgetTest(unittest.TestCase):
    def test_known_costs_and_fallback_estimates_bound_dispatch(self):
        costs = {"s-1": 4.0, "s-2": None}
        b = er.Budget(cap_usd=10.0, cost_reader=lambda s: costs.get(s), fallback_usd=3.0)
        self.assertEqual(b.can_dispatch(), (True, ""))
        b.refresh("s-1")
        b.refresh("s-2")
        self.assertEqual(b.committed_usd(), 7.0)
        self.assertEqual(b.known_usd(), 4.0)
        self.assertTrue(b.can_dispatch()[0])
        costs["s-2"] = 3.5
        b.refresh("s-2")
        ok, why = b.can_dispatch()
        self.assertFalse(ok)
        self.assertIn("budget", why)
        self.assertTrue(b.cost_signal_seen)

    def test_without_any_cost_signal_the_cap_is_a_trial_count(self):
        b = er.Budget(cap_usd=300.0, cost_reader=lambda s: None, fallback_usd=1.5)
        n = 0
        while b.can_dispatch()[0]:
            n += 1
            b.refresh(f"s-{n}")
        self.assertEqual(n, 200)
        self.assertFalse(b.cost_signal_seen)

    def test_a_running_session_counts_at_least_the_estimate_until_it_finishes(self):
        costs = {"s-1": 0.2}
        b = er.Budget(cap_usd=10.0, cost_reader=lambda s: costs.get(s), fallback_usd=3.0)
        b.refresh("s-1")
        self.assertEqual(b.committed_usd(), 3.0)  # a fresh 0.20 reading is not what the trial will cost
        costs["s-1"] = 5.0
        self.assertEqual(b.finish("s-1"), 5.0)
        self.assertEqual(b.committed_usd(), 5.0)
        costs["s-1"] = 1.0  # a finished session counts at its reading, even below the estimate
        b.refresh("s-1")
        self.assertEqual(b.committed_usd(), 1.0)

    def test_the_estimate_follows_finished_sessions_once_three_have_a_cost(self):
        costs = {"a": 6.0, "b": 6.0, "c": 6.0, "d": 1.0}
        b = er.Budget(cap_usd=30.0, cost_reader=lambda s: costs.get(s), fallback_usd=3.0)
        b.finish("a")
        b.finish("b")
        self.assertEqual(b.estimate_usd(), 3.0)
        b.finish("c")
        self.assertEqual(b.estimate_usd(), 6.0)
        b.refresh("d")  # running: counts 6, not its 1 USD reading
        self.assertEqual(b.committed_usd(), 24.0)
        self.assertTrue(b.can_dispatch()[0])  # 24 + 6 = 30, at the cap
        b.cap_usd = 29.0
        ok, why = b.can_dispatch()
        self.assertFalse(ok)
        self.assertIn("next trial estimate 6.00", why)


class JobTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-job.")
        self.bank = os.path.join(self.root, "bank")
        self.group_dir = os.path.join(self.root, "prod-groups", "eval-slang-triage")
        self.reports = os.path.join(self.root, "reports")
        os.makedirs(self.group_dir)
        self.clock = FakeClock()
        self.frozen = {"group": {"model": {"model_id": "claude-fable-5-1"}}, "skills": {"x": {"tree_sha": "s"}}}

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def cfg(self, kind="triage", **kw):
        base = {"job_id": "job-1", "kind": kind, "group": "eval-slang-triage", "group_dir": self.group_dir, "bank": self.bank,
                    "variant": "baseline", "budget_usd": 300.0, "concurrency": 2, "limit": 0,
                    "repeats": 3, "poll_interval_sec": 10.0, "ci_grace_sec": 60, "reports_dir": self.reports,
                "trial_repos": collections.defaultdict(lambda: "slang-coworkers/slang-trial-0")}
        base.update(kw)
        return er.JobConfig(**base)

    def write_answer(self, task_id, repeat, doc):
        d = er.answer_dir(self.group_dir, task_id, repeat)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "answer.json"), "w") as fh:
            json.dump(doc, fh)

    def test_triage_job_repeats_every_task_independently_and_writes_outputs(self):
        rows = [write_task(self.bank, f"slang-{i}", "triage", base_commit=f"{i}" * 40) for i in range(1, 4)]
        write_manifest(self.bank, rows)
        tasks = er.load_bank(self.bank, "triage")
        in_flight = {"now": 0, "max": 0}

        def on_dispatch(task, repeat):
            in_flight["now"] += 1
            in_flight["max"] = max(in_flight["max"], in_flight["now"])
            # slang-2's second repeat answers wrongly (a low-signal task); slang-3
            # cannot answer at all; the rest are right.
            if task.id == "slang-3":
                self.write_answer(task.id, repeat, {"error": "issue not found"})
            else:
                wrong = task.id == "slang-2" and repeat == 2
                self.write_answer(task.id, repeat, {"subsystem": "emit" if wrong else "parser", "severity": "high",
                                                    "next_step": "repro", "labels": ["bug"]})
        dispatcher = FakeDispatcher(on_dispatch)
        budget = er.Budget(300.0, lambda s: 0.5, 1.5)
        job = er.EvalJob(self.cfg(), tasks, dispatcher, budget, clock=self.clock, sleep=self.clock.sleep,
                         frozen=self.frozen)
        orig_poll = job._poll

        def poll(task, trial):
            done = orig_poll(task, trial)
            if done:
                in_flight["now"] -= 1
            return done
        job._poll = poll
        trials = job.run_all()
        self.assertLessEqual(in_flight["max"], 2)
        self.assertEqual(len(dispatcher.calls), 9)
        # Repeats are interleaved: the first three dispatches are r1 of each task.
        self.assertEqual([c[0] for c in dispatcher.calls[:3]], ["slang-1#r1", "slang-2#r1", "slang-3#r1"])
        # Every repeat has its own answer directory and the prompt names it.
        self.assertTrue(os.path.isfile(os.path.join(self.group_dir, "eval", "slang-1", "r3", "answer.json")))
        self.assertIn("/workspace/agent/eval/slang-1/r3/answer.json", dict(dispatcher.calls)["slang-1#r3"])
        by = {t.trial_id: t for t in trials}
        self.assertEqual(by["slang-2#r2"].reward, 0.0)
        self.assertEqual(by["slang-2#r1"].reward, 1.0)
        self.assertEqual(by["slang-3#r1"].status, er.ERROR)
        self.assertEqual(by["slang-1#r1"].base_commit, "1" * 40)
        self.assertEqual(by["slang-1#r1"].cost_usd, 0.5)

        summary = er.write_job(self.cfg(), job)
        self.assertEqual((summary["tasks"], summary["trials"], summary["scored"], summary["errors"]), (3, 9, 6, 3))
        # Task means: slang-1 1.0, slang-2 0.6667, slang-3 0.0 → 0.5556; pass@k: 1, 1, 0.
        self.assertEqual(summary["mean_reward"], 0.5556)
        self.assertEqual(summary["pass_at_k"], 0.6667)
        self.assertEqual(summary["low_signal_tasks"], 1)
        self.assertEqual(summary["cost_usd"], 4.5)
        self.assertEqual(summary["repeats"], 3)
        self.assertEqual(summary["frozen"]["group"]["model"]["model_id"], "claude-fable-5-1")
        self.assertEqual(summary["status"], "partial")
        job_dir = os.path.join(self.reports, "evals", "job-1")
        for f in ("job.json", "trials.jsonl", "scorecard.html", "config.json", "result.json"):
            self.assertTrue(os.path.isfile(os.path.join(job_dir, f)), f)
        job_doc = read_json(job_dir, "job.json")
        self.assertTrue(job_doc["task_results"]["slang-2"]["low_signal"])
        self.assertEqual(job_doc["task_results"]["slang-2"]["min"], 0.0)
        latest = read_json(self.reports, "evals", "latest.json")
        self.assertEqual(latest["job_id"], "job-1")
        self.assertNotIn("trial_results", latest)
        lines = read_text(job_dir, "trials.jsonl").strip().splitlines()
        self.assertEqual(len(lines), 9)
        self.assertNotIn("_started", lines[0])
        self.assertIn('"trial_id": "slang-1#r1"', lines[0])
        tdirs = sorted(os.listdir(os.path.join(job_dir, "trials")))
        self.assertEqual(len(tdirs), 9)
        t1 = next(d for d in tdirs if d.startswith("slang-1#r1__1-"))
        cfg = read_json(job_dir, "trials", t1, "config.json")
        self.assertEqual(cfg["task"]["metadata"]["expected_subsystem"], "parser")
        self.assertEqual(cfg["task"]["base_commit"], "1" * 40)
        self.assertEqual(cfg["agent"]["group"]["model"]["model_id"], "claude-fable-5-1")
        res = read_json(job_dir, "trials", t1, "result.json")
        self.assertEqual(res["verifier_result"]["rewards"]["reward"], 1.0)
        self.assertEqual(read_text(job_dir, "trials", t1, "verifier", "reward.txt").strip(), "1.0")
        html_text = read_text(job_dir, "scorecard.html")
        self.assertIn("low-signal", html_text)
        self.assertIn("slang-2#r2", html_text)
        self.assertIn("claude-fable-5-1", html_text)

    def test_the_runner_touches_the_heartbeat_before_every_poll_wait(self):
        write_task(self.bank, "slang-1", "triage", timeout=50)
        tasks = er.load_bank(self.bank, "triage")
        beats, sleeps = [], []

        def sleep(s):
            sleeps.append(len(beats))
            self.clock.sleep(s)
        job = er.EvalJob(self.cfg(repeats=1), tasks, FakeDispatcher(), er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=sleep, heartbeat=lambda: beats.append(self.clock.t))
        self.assertEqual(job.run_all()[0].status, er.TIMEOUT)
        # A trial without an answer is polled until its timeout; each wait follows a fresh beat.
        self.assertGreater(len(sleeps), 1)
        self.assertEqual(sleeps, list(range(1, len(sleeps) + 1)))

    def test_touch_container_heartbeat_refreshes_an_existing_file_only(self):
        d = tempfile.mkdtemp(prefix="hb.")
        self.addCleanup(shutil.rmtree, d, True)
        hb = os.path.join(d, ".heartbeat")
        er.touch_container_heartbeat(hb)
        self.assertFalse(os.path.exists(hb))
        open(hb, "w").close()
        os.utime(hb, (1, 1))
        er.touch_container_heartbeat(hb)
        self.assertGreater(os.path.getmtime(hb), 1)

    def test_an_answer_written_before_dispatch_is_not_this_trials_answer(self):
        write_task(self.bank, "slang-1", "triage", timeout=50)
        tasks = er.load_bank(self.bank, "triage")
        # A previous job's answer sits at the planned path, older than this dispatch.
        self.write_answer("slang-1", 1, {"subsystem": "parser", "severity": "high", "next_step": "fix", "labels": []})
        stale = os.path.join(er.answer_dir(self.group_dir, "slang-1", 1), "answer.json")
        os.utime(stale, (self.clock.t - 100, self.clock.t - 100))
        self.assertEqual(er.existing_answers(self.group_dir, [(tasks[0], 1), (tasks[0], 2)]), [stale])
        job = er.EvalJob(self.cfg(repeats=1), tasks, FakeDispatcher(), er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.TIMEOUT, 0.0))
        self.assertIsNone(trial.answer)

    def test_a_rewritten_answer_is_scored_once_it_stops_changing(self):
        write_task(self.bank, "slang-1", "triage", timeout=200)
        tasks = er.load_bank(self.bank, "triage")
        polls = {"n": 0}
        # The agent first writes a wrong draft, then rewrites it right after the
        # runner has already seen the draft once.
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(
            task.id, repeat, {"subsystem": "emit", "severity": "low", "next_step": "fix", "labels": []}))
        job = er.EvalJob(self.cfg(repeats=1), tasks, dispatcher, er.Budget(300.0, lambda s: 0.5, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        orig_poll = job._poll

        def poll(task, trial):
            polls["n"] += 1
            if polls["n"] == 2:
                self.write_answer(task.id, trial.repeat,
                                  {"subsystem": "parser", "severity": "high", "next_step": "fix", "labels": []})
            return orig_poll(task, trial)
        job._poll = poll
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 1.0))
        self.assertEqual(trial.answer["subsystem"], "parser")
        # draft seen, rewrite seen, rewrite confirmed unchanged: three polls, not one.
        self.assertEqual(polls["n"], 3)
        self.assertNotIn("_answer_sig", trial.public())

    def test_reply_tasks_poll_and_score_like_triage_with_their_own_contract(self):
        write_task(self.bank, "slang-9", "reply", timeout=100)
        tasks = er.load_bank(self.bank, "reply")
        self.assertEqual([t.kind for t in tasks], ["reply"])
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(
            task.id, repeat, {"reply": "Thanks. The parser crashes on empty input; I will fix it.", "subsystem": "parser"}))
        job = er.EvalJob(self.cfg(kind="reply", repeats=1), tasks, dispatcher, er.Budget(300.0, lambda s: 0.5, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 1.0))
        prompt = dict(dispatcher.calls)["slang-9#r1"]
        self.assertIn('exactly one key "reply"', prompt)
        self.assertIn("/workspace/agent/eval/slang-9/r1/answer.json", prompt)
        self.assertNotIn("triage answer", prompt)

    def test_review_tasks_poll_and_score_like_triage_with_their_own_contract(self):
        write_task(self.bank, "slang-pr-7-abcdef0", "review", timeout=100)
        tasks = er.load_bank(self.bank, "review")
        self.assertEqual([t.kind for t in tasks], ["review"])
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(
            task.id, repeat, {"summary": "Narrow change.", "findings": [{"file": "a.cpp", "line": 3, "comment": "Assert this."}],
             "subsystem": "parser"}))
        job = er.EvalJob(self.cfg(kind="review", repeats=1), tasks, dispatcher, er.Budget(300.0, lambda s: 0.5, 3.0),
                         clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 1.0))
        prompt = dict(dispatcher.calls)["slang-pr-7-abcdef0#r1"]
        self.assertIn('"summary" (string) and "findings"', prompt)
        self.assertIn("/workspace/agent/eval/slang-pr-7-abcdef0/r1/answer.json", prompt)
        self.assertNotIn("triage answer", prompt)

    def test_review_answer_over_the_cap_scores_zero_as_a_gate_failure(self):
        write_task(self.bank, "slang-pr-8-abcdef0", "review", timeout=100)
        tasks = er.load_bank(self.bank, "review")
        long_answer = {"summary": "Narrow change.", "findings": [{"file": "a.cpp", "line": 3, "comment": "x" * 4500}],
                       "subsystem": "parser"}
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(task.id, repeat, long_answer))
        # Without a cap the verifier's reward stands; with the production cap the same
        # answer is a gate failure, because the review-length gate would have refused it.
        job = er.EvalJob(self.cfg(kind="review", repeats=1), tasks, dispatcher, er.Budget(300.0, lambda s: 0.5, 3.0),
                         clock=self.clock, sleep=self.clock.sleep)
        self.assertEqual(job.run_all()[0].reward, 1.0)
        self.clock.sleep(1)
        capped = self.cfg(kind="review", repeats=1, job_id="job-cap", answer_cap_chars=4000)
        job = er.EvalJob(capped, tasks, FakeDispatcher(lambda task, repeat: self.write_answer(task.id, repeat, long_answer)),
                         er.Budget(300.0, lambda s: 0.5, 3.0), clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 0.0))
        self.assertIn("over the 4,000-character cap (4,514 characters of review text)", trial.reason)
        with open(os.path.join(self.reports, "evals", "job-cap", "trials", trial.trial_name, "verifier", "reward.txt")) as fh:
            self.assertEqual(fh.read().strip(), "0.0")
        self.assertEqual(er.write_job(capped, job)["answer_cap_chars"], 4000)
        self.assertEqual(er.review_text_chars(long_answer), 4514)
        self.assertEqual(er.review_text_chars({"subsystem": "parser"}), 0)

    def test_a_pinned_judge_scores_every_review_and_is_recorded_per_trial(self):
        judge_sh = ('#!/usr/bin/env bash\nmkdir -p "$REWARD_DIR"\n'
                    'printf \'{"judge": "%s"}\' "${REVIEW_JUDGE_MODEL:-default}" > "$REWARD_DIR/summary.json"\n'
                    'echo 0.5 > "$REWARD_DIR/reward.txt"\n')
        write_task(self.bank, "slang-pr-8-abcdef0", "review", timeout=100, test_sh=judge_sh)
        tasks = er.load_bank(self.bank, "review")
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(task.id, repeat, {"summary": "s", "findings": []}))
        job = er.EvalJob(self.cfg(kind="review", repeats=2, judge_model="judge-pinned-1"), tasks, dispatcher,
                         er.Budget(300.0, lambda s: 0.5, 3.0), clock=self.clock, sleep=self.clock.sleep)
        self.assertEqual([t.judge_model for t in job.run_all()], ["judge-pinned-1", "judge-pinned-1"])
        baseline = [dict(t, judge_model="judge-old") for t in (x.public() for x in job.trials)]
        compare = er.compare_jobs(baseline, [t.public() for t in job.trials], 0.2)
        self.assertTrue(compare["judge_mismatch"])
        self.assertEqual(compare["judge_models"], {"baseline": ["judge-old"], "variant": ["judge-pinned-1"]})
        same = er.compare_jobs([t.public() for t in job.trials], [t.public() for t in job.trials], 0.2)
        self.assertFalse(same["judge_mismatch"])
        unknown = er.compare_jobs([dict(t.public(), judge_model=None) for t in job.trials],
                                  [t.public() for t in job.trials], 0.2)
        self.assertFalse(unknown["judge_mismatch"])  # an older baseline that never recorded its judge
        summary = er.write_job(self.cfg(kind="review", repeats=2, judge_model="judge-pinned-1"), job)
        self.assertEqual(summary["status"], "complete")

    def write_judged_review_task(self, task_id, summary):
        """A review task whose verifier writes `summary` the way the bank's review scorer does,
        with two human threads in its metadata and the bank's scorer module beside it."""
        judge_sh = (f'#!/usr/bin/env bash\nmkdir -p "$REWARD_DIR"\necho {json.dumps(json.dumps(summary))} '
                    '> "$REWARD_DIR/summary.json"\necho 0.65 > "$REWARD_DIR/reward.txt"\n')
        write_task(self.bank, task_id, "review", timeout=100, test_sh=judge_sh)
        threads = [{"path": "a.cpp", "line": 3, "body": "Check the index."}, {"path": "b.cpp", "line": 9, "body": "Leak."}]
        with open(os.path.join(self.bank, "tasks", "review", task_id, "task.toml"), "a") as fh:
            fh.write(f"threads_json = {json.dumps(json.dumps(threads))}\n")
        # The bank scorer drops a finding without a comment before the judge numbers them.
        write_file(os.path.join(self.bank, "adapters", "review_scorer.py"),
                   "def normalize_findings(doc):\n    return [f for f in doc['findings'] if f['comment']]\n")
        return er.load_bank(self.bank, "review")

    def run_review(self, tasks, mode, decide_sh, job_id):
        findings = [{"file": "a.cpp", "line": 2, "comment": ""}, {"file": "a.cpp", "line": 4, "comment": "Unchecked index."},
                    {"file": "a.cpp", "line": 8, "comment": "Rename x."}, {"file": "c.cpp", "line": 1, "comment": "Typo."}]
        dispatcher = FakeDispatcher(lambda task, repeat: self.write_answer(task.id, repeat, {"summary": "s", "findings": findings}))
        logs = []
        with mock.patch.dict(os.environ, {"NANOCLAW_DECISIONS": mode}), mock.patch.object(er, "DECIDE_SH", decide_sh):
            job = er.EvalJob(self.cfg(kind="review", repeats=1, job_id=job_id), tasks, dispatcher,
                             er.Budget(300.0, lambda s: 0.5, 3.0), clock=self.clock, sleep=self.clock.sleep, log=logs.append)
            trial = job.run_all()[0]
        self.clock.sleep(1)
        return trial, logs

    def test_the_shadow_decision_judge_gets_every_pair_the_judge_ruled_on_and_scores_stay(self):
        tasks = self.write_judged_review_task("slang-pr-9-abcdef0", {"judge": "j", "matched": [{"thread": 0, "finding": 0}]})
        calls = os.path.join(self.root, "decide-calls.jsonl")
        fake = os.path.join(self.root, "decide.sh")
        write_file(fake, "python3 -c 'import json, sys; print(json.dumps([sys.argv[1:], json.load(sys.stdin)]))' "
                         f'"$@" >> {calls}\n')
        off, off_logs = self.run_review(tasks, "off", fake, "job-off")
        shadow, shadow_logs = self.run_review(tasks, "shadow", fake, "job-shadow")
        self.assertEqual([(t.status, t.reward) for t in (off, shadow)], [(er.SCORED, 0.65)] * 2)
        self.assertFalse(any("shadow" in line for line in off_logs))
        self.assertIn("2 judged pairs sent to the shadow decision model", "\n".join(shadow_logs))
        deadline = time.time() + 20
        while time.time() < deadline and len(read_text(calls).splitlines() if os.path.exists(calls) else []) < 2:
            time.sleep(0.05)
        sent = [json.loads(line) for line in read_text(calls).splitlines()]
        # The judge's match, and the unmatched finding on the same file; nothing for b.cpp or c.cpp.
        self.assertEqual([args for args, _ in sent], [["review-judge", "match"], ["review-judge", "no-match"]])
        self.assertEqual([r["questions"] for _, r in sent], [{"same_defect": er.SAME_DEFECT}] * 2)
        self.assertEqual(sent[0][1]["state"], "Human reviewer, a.cpp:3:\nCheck the index.\n\n"
                                              "Automated reviewer, a.cpp:4:\nUnchecked index.")
        self.assertIn("Automated reviewer, a.cpp:8:\nRename x.", sent[1][1]["state"])

    def test_the_shadow_decision_judge_sends_nothing_without_a_verdict_and_never_changes_a_score(self):
        tasks = self.write_judged_review_task("slang-pr-9-abcdef0", {"judge": "j", "matched": [{"thread": 0, "finding": 0}]})
        verifier = os.path.join(self.root, "verifier")
        write_file(os.path.join(verifier, "summary.json"), '{"judge": "j", "reason": "judge unavailable"}')
        with mock.patch.dict(os.environ, {"NANOCLAW_DECISIONS": "shadow"}), mock.patch.object(er, "DECIDE_SH", "/bin/true"), \
                mock.patch.object(er.subprocess, "Popen", side_effect=AssertionError("decide.sh called")):
            self.assertEqual(er.shadow_review_judge(tasks[0], {"findings": []}, verifier, self.bank), 0)
        # A shadow failure (here a bank without its scorer module) is logged; the score stands.
        os.remove(os.path.join(self.bank, "adapters", "review_scorer.py"))
        trial, logs = self.run_review(tasks, "shadow", "/bin/true", "job-no-scorer")
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 0.65))
        self.assertIn("shadow decision judge skipped", "\n".join(logs))

    def test_timeout_and_dispatch_failure_are_trial_states_not_crashes(self):
        write_task(self.bank, "slang-1", "triage", timeout=50)
        write_task(self.bank, "slang-2", "triage", timeout=50)
        tasks = er.load_bank(self.bank, "triage")
        dispatcher = FakeDispatcher(fail_ids={"slang-2"})  # slang-1 never answers
        job = er.EvalJob(self.cfg(repeats=1), tasks, dispatcher, er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        trials = {t.task_id: t for t in job.run_all()}
        self.assertEqual((trials["slang-1"].status, trials["slang-1"].reward), (er.TIMEOUT, 0.0))
        self.assertGreaterEqual(trials["slang-1"].duration_sec, 50)
        self.assertEqual(trials["slang-2"].status, er.ERROR)
        self.assertIn("dispatch failed", trials["slang-2"].reason)
        summary = er.write_job(self.cfg(repeats=1), job)
        self.assertEqual((summary["timeouts"], summary["errors"], summary["scored"]), (1, 1, 0))
        self.assertIsNone(summary["cost_usd"])
        self.assertIsNone(summary["mean_reward"] if summary["scored"] == 0 and summary["timeouts"] == 0 else None)
        self.assertIn("fallback", summary["cost_signal"])

    def test_budget_counts_repeats_and_marks_the_rest_skipped(self):
        for i in range(1, 3):
            write_task(self.bank, f"slang-{i}", "triage")
        tasks = er.load_bank(self.bank, "triage")

        def on_dispatch(task, repeat):
            self.write_answer(task.id, repeat, {"subsystem": "parser", "severity": "s", "next_step": "n", "labels": []})
        dispatcher = FakeDispatcher(on_dispatch)
        # Every trial costs 4 USD; with a 10 USD cap and a 3 USD estimate the third
        # dispatch (8 + 3 > 10) is refused, although 2 tasks × 2 repeats were planned.
        job = er.EvalJob(self.cfg(concurrency=1, repeats=2), tasks, dispatcher, er.Budget(10.0, lambda s: 4.0, 3.0),
                         clock=self.clock, sleep=self.clock.sleep)
        trials = job.run_all()
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-1#r1", "slang-2#r1"])
        self.assertEqual([t.status for t in trials], [er.SCORED, er.SCORED, er.SKIPPED, er.SKIPPED])
        self.assertTrue(job.stopped_for_budget)
        summary = er.write_job(self.cfg(concurrency=1, repeats=2), job)
        self.assertEqual((summary["status"], summary["skipped"], summary["cost_usd"]), ("stopped", 2, 8.0))
        self.assertEqual(summary["tasks"], 2)  # both tasks got one repeat each, by the interleaving

    def test_trials_in_flight_count_against_the_cap_before_they_report_a_cost(self):
        for i in range(1, 4):
            write_task(self.bank, f"slang-{i}", "triage")
        tasks = er.load_bank(self.bank, "triage")
        seen = set()

        def cost(session):
            # A session's cost row reads 0 when it is created and 5 USD once it has worked.
            first = session not in seen
            seen.add(session)
            return 0.0 if first else 5.0
        dispatcher = FakeDispatcher(lambda t, k: self.write_answer(
            t.id, k, {"subsystem": "parser", "severity": "s", "next_step": "n", "labels": []}))
        # Cap 8 with a 3 USD estimate: two trials in flight already commit 6, so the third
        # (which would bring the real spend to 15) is never dispatched.
        job = er.EvalJob(self.cfg(concurrency=3, repeats=1), tasks, dispatcher, er.Budget(8.0, cost, 3.0),
                         clock=self.clock, sleep=self.clock.sleep)
        trials = job.run_all()
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-1#r1", "slang-2#r1"])
        self.assertEqual([t.status for t in trials], [er.SCORED, er.SCORED, er.SKIPPED])
        self.assertEqual(er.write_job(self.cfg(concurrency=3, repeats=1), job)["cost_usd"], 10.0)

    def test_a_budget_refusal_waits_for_running_trials_instead_of_skipping(self):
        for i in range(1, 4):
            write_task(self.bank, f"slang-{i}", "triage")
        tasks = er.load_bank(self.bank, "triage")
        dispatcher = FakeDispatcher(lambda t, k: self.write_answer(
            t.id, k, {"subsystem": "parser", "severity": "s", "next_step": "n", "labels": []}))
        logs: list[str] = []
        # Cap 10 with a 4 USD estimate: two running trials hold 8, so the third waits. Each
        # trial really costs 1 USD; once the two end they hold 2 and the third runs.
        job = er.EvalJob(self.cfg(concurrency=3, repeats=1), tasks, dispatcher, er.Budget(10.0, lambda s: 1.0, 4.0),
                         clock=self.clock, sleep=self.clock.sleep, log=logs.append)
        trials = job.run_all()
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-1#r1", "slang-2#r1", "slang-3#r1"])
        self.assertEqual([t.status for t in trials], [er.SCORED] * 3)
        self.assertFalse(job.stopped_for_budget)
        self.assertEqual(sum("waiting for a running trial" in line for line in logs), 1)

    def test_fixer_job_scores_each_repeat_from_the_forks_check_runs(self):
        for tid in ("slang-1", "slang-2"):
            write_task(self.bank, tid, "fixer", timeout=500)
        tasks = er.load_bank(self.bank, "fixer")
        gh = FakeGh(
            pulls=[pr(1, "slang-1", 1, "s1"), pr(2, "slang-1", 2, "s2"), pr(3, "slang-2", 1, "s3"), pr(4, "slang-2", 2, "s4")],
            checks={
                "s1": [{"name": "build", "status": "completed", "conclusion": "success"}],
                "s2": [{"name": "build", "status": "completed", "conclusion": "failure"}],
                "s3": [],  # CI never reports: unknown after the grace period
                "s4": [{"name": "build", "status": "completed", "conclusion": "success"}],
            },
        )
        job = er.EvalJob(self.cfg(kind="fixer", group="eval-slang-fixer", repeats=2, ci_grace_sec=60), tasks,
                         FakeDispatcher(), er.Budget(300.0, lambda s: None, 20.0), gh=gh,
                         clock=self.clock, sleep=self.clock.sleep)
        by = {t.trial_id: t for t in job.run_all()}
        self.assertEqual((by["slang-1#r1"].status, by["slang-1#r1"].reward), (er.SCORED, 1.0))
        self.assertEqual((by["slang-1#r2"].status, by["slang-1#r2"].reward), (er.SCORED, 0.0))
        self.assertEqual((by["slang-2#r1"].status, by["slang-2#r1"].reward), (er.UNKNOWN, None))
        self.assertIn("no check runs", by["slang-2#r1"].reason)
        self.assertEqual(by["slang-2#r2"].pr["number"], 4)
        self.assertTrue(all("--method" not in p for p in gh.paths))
        summary = er.write_job(self.cfg(kind="fixer", group="eval-slang-fixer", repeats=2), job)
        self.assertEqual((summary["scored"], summary["unknown"]), (3, 1))
        # slang-1 mean 0.5 (low-signal), slang-2 mean 1.0 over its one scored repeat.
        self.assertEqual((summary["mean_reward"], summary["pass_at_k"], summary["low_signal_tasks"]), (0.75, 1.0, 1))
        tdir = next(d for d in os.listdir(os.path.join(job.job_dir, "trials")) if d.startswith("slang-1#r2__"))
        self.assertEqual(read_text(job.job_dir, "trials", tdir, "verifier", "reward.txt").strip(), "0.0")

    def test_fixer_pending_ci_waits_until_the_task_timeout(self):
        write_task(self.bank, "slang-1", "fixer", timeout=100)
        tasks = er.load_bank(self.bank, "fixer")
        gh = FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": [{"name": "build", "status": "in_progress"}]})
        job = er.EvalJob(self.cfg(kind="fixer", repeats=1), tasks, FakeDispatcher(), er.Budget(300.0, lambda s: None, 20.0),
                         gh=gh, clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual(trial.status, er.TIMEOUT)
        self.assertIsNone(trial.reward, "a PR whose CI never finished is not a zero")
        self.assertIn("CI verdict", trial.reason)

    def test_fixer_job_survives_stalled_gh_and_ncl_reads(self):
        # A stalled proxy times out the first PR read and the first check-run read, and
        # every cost read. Each timed-out read skips one poll; the trial still scores.
        write_task(self.bank, "slang-1", "fixer", timeout=14400)
        green = [{"name": "build", "status": "completed", "conclusion": "success"}]
        fake = FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": green})
        stalls = {"/pulls?": 1, "/check-runs": 1}

        def gh_run(argv, timeout=None, **kw):
            key = next((k for k in stalls if k in argv[-1] and stalls[k]), None)
            if key:
                stalls[key] -= 1
                raise subprocess.TimeoutExpired(argv, timeout)
            return subprocess.CompletedProcess(argv, 0, json.dumps(fake(argv[-1])), "")

        def ncl_run(argv, timeout=None, **kw):
            raise subprocess.TimeoutExpired(argv, timeout)
        job = er.EvalJob(self.cfg(kind="fixer", repeats=1), er.load_bank(self.bank, "fixer"), FakeDispatcher(),
                         er.Budget(300.0, er.NclCostReader(ncl_run), 20.0), gh=er.GhGet(gh_run),
                         clock=self.clock, sleep=self.clock.sleep)
        trial = job.run_all()[0]
        self.assertEqual(stalls, {"/pulls?": 0, "/check-runs": 0})
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 1.0))

    def fixer_job(self, gh, timeout=14400, **cfg):
        """A one-trial fixer job on slang-1 whose PR is read through `gh`."""
        write_task(self.bank, "slang-1", "fixer", timeout=timeout)
        return er.EvalJob(self.cfg(kind="fixer", repeats=1, **cfg), er.load_bank(self.bank, "fixer"), FakeDispatcher(),
                          er.Budget(300.0, lambda s: None, 20.0), gh=gh, clock=self.clock, sleep=self.clock.sleep)

    def test_fixer_scores_the_head_the_agent_finished_with(self):
        # The agent's first head fails CI; about 21 minutes after the red verdict it pushes
        # a fix whose CI passes. The trial scores the second head, not the first.
        red = [{"name": "eval-ci", "status": "completed", "conclusion": "failure"}]
        green = [{"name": "eval-ci", "status": "completed", "conclusion": "success"}]
        gh = FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": red, "s2": green})
        job = self.fixer_job(gh)
        start, orig_poll = self.clock.t, job._poll

        def poll(task, trial):
            if self.clock.t - start >= 1260:
                gh.pulls = [pr(1, "slang-1", 1, "s2")]
            return orig_poll(task, trial)
        job._poll = poll
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward, trial.pr["head_sha"]), (er.SCORED, 1.0, "s2"))
        self.assertTrue(trial.reason.startswith("head s2: "), trial.reason)
        self.assertGreaterEqual(trial.duration_sec, 1260 + er.DEFAULT_HEAD_SETTLE_SEC)

    def test_fixer_verdict_counts_after_the_settle_window_or_at_the_timeout(self):
        red = [{"name": "eval-ci", "status": "completed", "conclusion": "failure"}]
        trial = self.fixer_job(FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": red}), head_settle_sec=600).run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 0.0))
        self.assertTrue(600 <= trial.duration_sec <= 620, trial.duration_sec)
        shutil.rmtree(self.bank)
        trial = self.fixer_job(FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": red}), timeout=100).run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 0.0), "the agent's time is up: its last head counts")
        self.assertLess(trial.duration_sec, er.DEFAULT_HEAD_SETTLE_SEC)

    def test_fixer_check_read_error_after_a_verdict_is_not_unknown(self):
        # Once the head has a verdict, an empty read (a failed API call) does not make the
        # trial unknown after the CI grace; the verdict is scored when it reads again.
        green = [{"name": "eval-ci", "status": "completed", "conclusion": "success"}]
        gh = FakeGh(pulls=[pr(1, "slang-1", 1, "s1")], checks={"s1": green})
        job = self.fixer_job(gh, head_settle_sec=600, ci_grace_sec=60)
        start, orig_poll = self.clock.t, job._poll

        def poll(task, trial):
            gh.checks = {"s1": [] if 100 <= self.clock.t - start < 700 else green}
            return orig_poll(task, trial)
        job._poll = poll
        trial = job.run_all()[0]
        self.assertEqual((trial.status, trial.reward), (er.SCORED, 1.0))
        self.assertGreaterEqual(trial.duration_sec, 700)

    def test_resumed_fixer_trial_restarts_its_settle_window(self):
        row = {"task_id": "slang-1", "repeat": 1, "trial_name": "slang-1#r1__1-ab12", "attempt": 1, "kind": "fixer",
               "status": er.RUNNING, "dispatched_at": er.iso(self.clock.t - 3600), "pr": pr(1, "slang-1", 1, "s1")}
        trial = er.Trial.from_public(row, self.clock.t)
        self.assertEqual((trial._head_seen_at, trial._verdict_at), (self.clock.t, 0.0))
        self.assertNotIn("_verdict_at", trial.public())

    def test_retry_selects_unscored_repeats_once_and_runs_only_those(self):
        previous = [{"task_id": "slang-1", "repeat": 1, "trial_id": "slang-1#r1", "reward": 1.0, "status": "scored", "attempt": 1},
                    {"task_id": "slang-1", "repeat": 2, "trial_id": "slang-1#r2", "reward": None, "status": "timeout", "attempt": 1},
                    {"task_id": "slang-2", "repeat": 1, "trial_id": "slang-2#r1", "reward": None, "status": "error", "attempt": 2},
                    {"task_id": "slang-3", "repeat": 1, "trial_id": "slang-3#r1", "reward": None, "status": "unknown", "attempt": 1}]
        for i in range(1, 4):
            write_task(self.bank, f"slang-{i}", "triage")
        tasks = er.load_bank(self.bank, "triage")
        logs = []
        pairs, attempts = er.select_retry(tasks, previous, logs.append)
        self.assertEqual([(t.id, k) for t, k in pairs], [("slang-1", 2), ("slang-3", 1)])
        self.assertEqual(attempts, {"slang-1#r2": 2, "slang-3#r1": 2})
        self.assertTrue(any("slang-2#r1" in line and "not retried" in line for line in logs))

        def on_dispatch(task, repeat):
            self.write_answer(task.id, repeat, {"subsystem": "parser", "severity": "s", "next_step": "n", "labels": []})
        dispatcher = FakeDispatcher(on_dispatch)
        job = er.EvalJob(self.cfg(job_id="job-retry", retry_from="job-1"), [t for t in tasks if t.id != "slang-2"],
                         dispatcher, er.Budget(300.0, lambda s: None, 1.5), clock=self.clock, sleep=self.clock.sleep,
                         attempts=attempts, pairs=pairs)
        trials = job.run_all()
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-1#r2", "slang-3#r1"])
        self.assertEqual([t.attempt for t in trials], [2, 2])
        self.assertTrue(trials[0].trial_name.startswith("slang-1#r2__2-"))

    def test_write_job_with_compare_renders_the_paired_table(self):
        write_task(self.bank, "slang-1", "triage")
        tasks = er.load_bank(self.bank, "triage")
        os.makedirs(os.path.join(self.reports, "evals", "base-1"))
        with open(os.path.join(self.reports, "evals", "base-1", "trials.jsonl"), "w") as fh:
            fh.writelines(json.dumps({"task_id": "slang-1", "repeat": k, "trial_id": f"slang-1#r{k}", "reward": r,
                                     "status": "scored"}) + "\n" for k, r in enumerate([0.0, 1.0, 0.0], start=1))

        def on_dispatch(task, repeat):
            self.write_answer(task.id, repeat, {"subsystem": "parser", "severity": "s", "next_step": "n", "labels": []})
        cfg = self.cfg(variant="new-prompt", compare="base-1")
        job = er.EvalJob(cfg, tasks, FakeDispatcher(on_dispatch), er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        job.run_all()
        summary = er.write_job(cfg, job)
        cr = summary["compare_result"]
        self.assertEqual(summary["compare_job"], "base-1")
        self.assertEqual((cr["tasks_compared"], cr["paired_delta_mean"], cr["smoke_signal"]), (1, 0.6667, True))
        self.assertEqual(cr["low_signal_tasks"], ["slang-1"])
        self.assertIsNone(cr["paired_delta_ci95"])  # one task: no interval
        html_text = read_text(job.job_dir, "scorecard.html")
        self.assertIn("Baseline base-1 vs variant new-prompt", html_text)
        self.assertIn("smoke-signal", html_text)
        self.assertIn("<td class='ok'>0.67</td>", html_text)


class ResumeTest(unittest.TestCase):
    """A run that dies mid-job (the driver's session is killed) leaves journal.jsonl;
    `--resume` picks the job up from it."""

    setUp, tearDown, cfg, write_answer = JobTest.setUp, JobTest.tearDown, JobTest.cfg, JobTest.write_answer

    def answer(self, subsystem="parser"):
        return {"subsystem": subsystem, "severity": "high", "next_step": "repro", "labels": ["bug"]}

    def test_journal_records_every_dispatch_and_finish(self):
        write_task(self.bank, "slang-1", "triage")
        tasks = er.load_bank(self.bank, "triage")
        dispatcher = FakeDispatcher(lambda t, k: self.write_answer(t.id, k, self.answer()))
        job = er.EvalJob(self.cfg(repeats=2), tasks, dispatcher, er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        job.run_all()
        rows = [json.loads(ln) for ln in read_text(self.reports, "evals", "job-1", er.JOURNAL).splitlines()]
        self.assertEqual([(r["trial_id"], r["status"]) for r in rows],
                         [("slang-1#r1", er.RUNNING), ("slang-1#r2", er.RUNNING),
                          ("slang-1#r1", er.SCORED), ("slang-1#r2", er.SCORED)])
        self.assertEqual(er.load_journal(self.reports, "job-1")["slang-1#r2"]["reward"], 1.0)

    def test_resume_keeps_finished_trials_scores_running_ones_and_dispatches_the_rest(self):
        write_task(self.bank, "slang-1", "triage", timeout=120)
        write_task(self.bank, "slang-2", "triage", timeout=120)
        tasks = er.load_bank(self.bank, "triage")
        first = self.clock.t
        done = er.Trial("slang-1", 1, "slang-1#r1__1-aaaa", 1, "triage", status=er.SCORED, session_id="s-a",
                        dispatched_at=er.iso(first), reward=1.0, reason="verifier exited 0").public()
        running = er.Trial("slang-1", 2, "slang-1#r2__1-bbbb", 1, "triage", status=er.RUNNING, session_id="s-b",
                           dispatched_at=er.iso(first)).public()
        # The eval copy answered r2 while no runner was watching; the resume comes long
        # after the task's 120 s timeout.
        self.write_answer("slang-1", 2, self.answer())
        self.clock.t = first + 3600
        dispatcher = FakeDispatcher(lambda t, k: self.write_answer(t.id, k, self.answer("emit")))
        job = er.EvalJob(self.cfg(repeats=2), tasks, dispatcher, er.Budget(300.0, lambda s: 2.0, 1.5),
                         clock=self.clock, sleep=self.clock.sleep, pairs=[(tasks[1], 1), (tasks[1], 2)],
                         resumed=[done, running])
        by = {t.trial_id: t for t in job.run_all()}
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-2#r1", "slang-2#r2"])
        self.assertEqual((by["slang-1#r1"].status, by["slang-1#r1"].trial_name), (er.SCORED, "slang-1#r1__1-aaaa"))
        self.assertEqual((by["slang-1#r2"].status, by["slang-1#r2"].reward), (er.SCORED, 1.0))
        self.assertEqual(by["slang-2#r1"].reward, 0.0)
        self.assertEqual(job.started_at, first)
        self.assertEqual(job.budget.committed_usd(), 8.0)  # four sessions, the two resumed ones included
        summary = er.write_job(self.cfg(repeats=2), job)
        self.assertEqual((summary["trials"], summary["scored"]), (4, 4))

    def test_resume_refuses_a_changed_experiment(self):
        saved = er.job_config(self.cfg(), self.frozen)
        self.assertEqual(er.resume_conflicts(saved, er.job_config(self.cfg(), self.frozen)), [])
        other = er.job_config(self.cfg(variant="new-rules"), {"group": {"model": {"model_id": "claude-fable-5-2"}}})
        conflicts = er.resume_conflicts(saved, other)
        self.assertEqual(len(conflicts), 2)
        self.assertIn("variant: started with 'baseline', now 'new-rules'", conflicts)
        moved = er.job_config(self.cfg(), {**self.frozen, "guidance": {"id": "b2", "files": {}}})
        pinned = er.job_config(self.cfg(), {**self.frozen, "guidance": {"id": "a1", "files": {}}})
        self.assertEqual(er.resume_conflicts(pinned, moved), ["guidance: started with 'a1', now 'b2'"])

    def test_cli_resume_needs_a_journal_and_a_used_job_id_needs_resume(self):
        write_manifest(self.bank, [write_task(self.bank, "slang-1", "triage")])
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "triage",
                "--group", "g", "--group-dir", self.group_dir, "--reports", self.reports]
        r = subprocess.run(argv + ["--resume", "job-9"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(f"job job-9 has no {er.JOURNAL}", r.stderr)
        os.makedirs(os.path.join(self.reports, "evals", "job-9"))
        with open(os.path.join(self.reports, "evals", "job-9", er.JOURNAL), "w") as fh:
            fh.write(json.dumps({"trial_id": "slang-7#r1", "status": er.RUNNING}) + "\n")
        r = subprocess.run(argv + ["--resume", "job-9"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("dispatched trials this run does not plan (slang-7#r1)", r.stderr)
        r = subprocess.run(argv + ["--job-id", "job-9"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("continue it with --resume job-9", r.stderr)


class StopTest(unittest.TestCase):
    """`eval_run.py stop <job>` ends a job for good: the running runner stops at its next
    poll and a driver that restarts it with --resume is refused."""

    setUp, tearDown, cfg, write_answer = JobTest.setUp, JobTest.tearDown, JobTest.cfg, JobTest.write_answer

    def test_a_running_job_stops_at_the_marker_and_reports_stopped(self):
        write_task(self.bank, "slang-1", "triage")
        write_task(self.bank, "slang-2", "triage")
        tasks = er.load_bank(self.bank, "triage")
        reports = self.reports

        def on_dispatch(task, repeat):
            # The first trial never answers; the operator stops the job while it runs.
            if (task.id, repeat) == ("slang-1", 1):
                self.assertEqual(er.main(["stop", "job-1", "--reports", reports, "--reason", "abandoned"]), 0)
        dispatcher = FakeDispatcher(on_dispatch)
        job = er.EvalJob(self.cfg(concurrency=1), tasks, dispatcher, er.Budget(300.0, lambda s: None, 1.5),
                         clock=self.clock, sleep=self.clock.sleep)
        by = {t.trial_id: t for t in job.run_all()}
        self.assertEqual([c[0] for c in dispatcher.calls], ["slang-1#r1"])
        self.assertEqual(by["slang-1#r1"].status, er.UNKNOWN)
        self.assertIn("stopped by the operator at", by["slang-1#r1"].reason)
        self.assertIn("abandoned while the trial ran", by["slang-1#r1"].reason)
        self.assertEqual({by[f"slang-{i}#r{k}"].status for i in (1, 2) for k in (1, 2, 3)} - {er.UNKNOWN}, {er.SKIPPED})
        summary = er.write_job(self.cfg(), job)
        self.assertEqual(summary["status"], "stopped")
        self.assertIn("abandoned", summary["operator_stop"])
        self.assertIn("abandoned", read_text(job.job_dir, "scorecard.html"))

    def test_resume_and_a_fresh_run_of_a_stopped_job_are_refused(self):
        write_manifest(self.bank, [write_task(self.bank, "slang-1", "triage")])
        os.makedirs(os.path.join(self.reports, "evals", "job-9"))
        with open(os.path.join(self.reports, "evals", "job-9", er.JOURNAL), "w") as fh:
            fh.write(json.dumps({"trial_id": "slang-1#r1", "status": er.RUNNING}) + "\n")
        stop = subprocess.run([sys.executable, os.path.join(HERE, "eval_run.py"), "stop", "job-9", "--reports",
                               self.reports], capture_output=True, text=True, check=False)
        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertIn("--resume job-9 is refused from now on", stop.stdout)
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "triage",
                "--group", "g", "--group-dir", self.group_dir, "--reports", self.reports]
        for extra in (["--resume", "job-9"], ["--job-id", "job-9"]):
            r = subprocess.run(argv + extra, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("job job-9 was stopped by the operator at", r.stderr)
            self.assertIn("it is not resumed or restarted", r.stderr)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-cli.")
        self.bank = os.path.join(self.root, "bank")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_dry_run_lists_every_repeat_and_dispatches_nothing(self):
        rows = [write_task(self.bank, "slang-1", "triage", base_commit="a" * 40), write_task(self.bank, "slang-2", "triage")]
        write_manifest(self.bank, rows)
        r = subprocess.run([sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "triage",
                            "--group", "eval-slang-triage", "--limit", "1", "--dry-run", "--reports", self.root,
                            "--prod-groups-root", self.root], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        for k in (1, 2, 3):
            self.assertIn(f"slang-1#r{k}: ncl tasks create --group eval-slang-triage --name eval-triage-slang-1-r{k} "
                          f"--process-after", r.stderr)
        self.assertIn("base " + "a" * 40, r.stderr)
        self.assertNotIn("slang-2", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, "evals")))

    def test_repeats_default_by_kind_and_no_tasks_is_exit_2(self):
        os.makedirs(self.bank)
        write_manifest(self.bank, [write_task(self.bank, "slang-1", "fixer")])
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "fixer",
                "--group", "g", "--dry-run", "--reports", self.root]
        r = subprocess.run(argv, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, "a fixer job never runs without its trial repositories")
        self.assertIn("--trial-repos", r.stderr)
        repos = os.path.join(self.root, "repos.json")
        with open(repos, "w") as fh:
            json.dump({"slang-1-r1": "o/slang-trial-1", "slang-1-r2": "o/slang-trial-2"}, fh)
        r = subprocess.run(argv + ["--trial-repos", repos], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("slang-1#r2", r.stderr)
        self.assertNotIn("slang-1#r3", r.stderr)
        r = subprocess.run([sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "triage",
                            "--group", "g", "--reports", self.root], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no triage tasks", r.stderr)

    def test_main_refuses_a_triage_job_whose_answer_paths_already_exist(self):
        os.makedirs(self.bank)
        write_manifest(self.bank, [write_task(self.bank, "slang-1", "triage")])
        group_dir = os.path.join(self.root, "eval-slang-triage")
        d = er.answer_dir(group_dir, "slang-1", 2)
        os.makedirs(d)
        with open(os.path.join(d, "answer.json"), "w") as fh:
            fh.write("{}")
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--kind", "triage",
                "--group", "g", "--group-dir", group_dir, "--reports", self.root]
        r = subprocess.run(argv, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("answer already present before dispatch", r.stderr)
        self.assertIn(os.path.join("slang-1", "r2", "answer.json"), r.stderr)
        r = subprocess.run(argv + ["--dry-run"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)


def write_file(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


class PreflightTest(unittest.TestCase):
    """A job starts only from an eval workspace that holds nothing from an earlier job,
    and stops dispatching when the guidance the trials read changes under it."""

    GID = "ag-eval-1"

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-pre.")
        self.group = os.path.join(self.root, "eval-slang-reviewer")
        self.shared = os.path.join(self.root, "shared")
        for seed in ("memory/index.md", "memory/system/definition.md", "tasks/worktree-gc-2b29.md", "CLAUDE.md"):
            write_file(os.path.join(self.group, seed), "seed")
        write_file(os.path.join(self.group, "slang", ".git", "HEAD"), "ref: refs/heads/eval-standards\n")
        for b in ("master", "eval-standards"):
            write_file(os.path.join(self.group, "slang", ".git", "refs", "heads", b), "a" * 40)
        write_file(os.path.join(self.group, "slang", "CLAUDE.md"), "rules v1")
        write_file(os.path.join(self.shared, "wiki", "index.md"), "nothing about eval groups")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_a_clean_workspace_has_no_leftovers(self):
        self.assertEqual(er.workspace_leftovers(self.group, self.GID, self.shared), [])

    def test_leftovers_name_every_kind_of_earlier_work(self):
        g = self.group
        for rel in ("memory/howto/review-probes.md", "eval/slang-pr-1-abc/r1/answer.json", "eval.v1/x",
                    "wt-slang-pr-1-abc-r1/a.c", "tasks/eval-review-slang-pr-1-abc.md", "conversations/2026-11-17.md",
                    ".claude-trace/session-1.jsonl", "memory.reply-baseline/index.md",
                    "slang/.git/refs/heads/wip/reap/wt-slang-pr-1-abc-r1"):
            write_file(os.path.join(g, rel), "x")
        write_file(os.path.join(g, "slang", ".git", "packed-refs"), f"{'b' * 40} refs/heads/fix/old\n")
        write_file(os.path.join(self.shared, "learnings", self.GID, "1.md"), "proven on PR #1")
        write_file(os.path.join(self.shared, "wiki", "learnings", "1.md"), f"source: {self.GID}")
        got = er.workspace_leftovers(g, self.GID, self.shared)
        for want in ("memory/howto/review-probes.md", "eval/slang-pr-1-abc", "eval.v1", "wt-slang-pr-1-abc-r1",
                     "tasks/eval-review-slang-pr-1-abc.md", "conversations/2026-11-17.md",
                     ".claude-trace/session-1.jsonl", "memory.reply-baseline",
                     "slang: 2 extra local branch(es), e.g. fix/old",
                     f"1 shared learning(s) under learnings/{self.GID}/",
                     f"1 wiki page(s) naming {self.GID}, e.g. wiki/learnings/1.md"):
            self.assertIn(want, got)
        self.assertEqual(len(got), 11, got)

    def test_a_new_job_needs_the_reset_stamp(self):
        bank = os.path.join(self.root, "bank")
        write_manifest(bank, [write_task(bank, "slang-1", "triage")])
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", bank, "--kind", "triage", "--group",
                self.GID, "--group-dir", self.group, "--shared", self.shared,
                "--reports", os.path.join(self.root, "reports")]
        r = subprocess.run(argv, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(f"no {er.RESET_STAMP}", r.stderr)
        write_file(os.path.join(self.group, er.RESET_STAMP), json.dumps({"at": "20261207T120000Z"}))
        r = subprocess.run(argv + ["--dry-run"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("leftover", r.stderr)

    def test_guidance_fingerprint_changes_with_a_rules_file(self):
        pinned = er.guidance_fingerprint(self.group)
        self.assertEqual(list(pinned["files"]), ["slang/CLAUDE.md"])
        self.assertIsNone(er.guidance_drift(self.group, pinned))
        write_file(os.path.join(self.group, "slang", "REVIEW.md"), "a checkout moved to an old base")
        self.assertIn("(slang/REVIEW.md; ", er.guidance_drift(self.group, pinned))
        os.remove(os.path.join(self.group, "slang", "REVIEW.md"))
        self.assertIsNone(er.guidance_drift(self.group, pinned))

    def test_job_stops_dispatching_once_a_trial_changes_the_guidance(self):
        bank = os.path.join(self.root, "bank")
        write_task(bank, "slang-1", "triage")
        tasks = er.load_bank(bank, "triage")
        pinned = er.guidance_fingerprint(self.group)

        def on_dispatch(task, repeat):
            write_file(os.path.join(er.answer_dir(self.group, task.id, repeat), "answer.json"),
                       json.dumps({"subsystem": "parser", "severity": "high", "next_step": "x", "labels": []}))
            write_file(os.path.join(self.group, "slang", "CLAUDE.md"), "rules at the merge base")
        cfg = er.JobConfig(job_id="job-g", kind="triage", group=self.GID, group_dir=self.group, bank=bank,
                           variant="baseline", budget_usd=300.0, concurrency=1, limit=0, repeats=3,
                           poll_interval_sec=10.0, ci_grace_sec=60, reports_dir=os.path.join(self.root, "reports"))
        clock = FakeClock()
        job = er.EvalJob(cfg, tasks, FakeDispatcher(on_dispatch), er.Budget(300.0, lambda s: None, 1.5),
                         clock=clock, sleep=clock.sleep, frozen={"guidance": pinned},
                         guard=lambda: er.guidance_drift(self.group, pinned))
        by = {t.trial_id: t for t in job.run_all()}
        self.assertEqual(by["slang-1#r1"].status, er.SCORED)
        self.assertEqual([by[f"slang-1#r{k}"].status for k in (2, 3)], [er.SKIPPED, er.SKIPPED])
        self.assertIn("guidance changed since the job started (slang/CLAUDE.md;", by["slang-1#r2"].reason)
        summary = er.write_job(cfg, job)
        self.assertEqual(summary["status"], "stopped")
        self.assertFalse(summary["stopped_for_budget"])
        page = read_text(job.job_dir, "scorecard.html")
        self.assertIn("guidance changed since the job started", page)
        self.assertIn(pinned["id"], page)

    def test_main_refuses_leftovers_and_unexpected_guidance_but_a_dry_run_only_lists_them(self):
        bank = os.path.join(self.root, "bank")
        write_manifest(bank, [write_task(bank, "slang-1", "triage")])
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", bank, "--kind", "triage", "--group",
                self.GID, "--group-dir", self.group, "--shared", self.shared, "--reports", self.root]
        write_file(os.path.join(self.group, "wt-slang-1-r1", "a.c"))
        r = subprocess.run(argv, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("leftover from an earlier job: wt-slang-1-r1", r.stderr)
        r = subprocess.run(argv + ["--dry-run"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("leftover from an earlier job: wt-slang-1-r1", r.stderr)
        shutil.rmtree(os.path.join(self.group, "wt-slang-1-r1"))
        r = subprocess.run(argv + ["--expect-guidance", "000000000000"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(f"guidance is {er.guidance_fingerprint(self.group)['id']}, not the expected 000000000000",
                      r.stderr)


REVIEW_INSTRUCTION = """# Review: Scope HLSL for-loop variables to the loop

## The change as the author submitted it

**Summary.** HLSL `for` loops now scope their variable.

Fixes #(redacted)

The change is a pull request against the Slang compiler (`shader-slang/slang`). The
diff below is the whole change.

```diff
diff --git a/a.cpp b/a.cpp
```
"""


def write_review_task(bank, task_id, patch="diff --git a/a.cpp b/a.cpp\n"):
    row = write_task(bank, task_id, "review")
    d = os.path.join(bank, row["path"])
    write_file(os.path.join(d, "instruction.md"), REVIEW_INSTRUCTION)
    write_file(os.path.join(d, "environment", "change.patch"), patch)
    return row


class ReviewerAPipelineTest(unittest.TestCase):
    """`--pipeline reviewer-a`: the runner stages each task's inputs, the prompt only starts
    review_trial.py, the guidance fingerprint covers what Reviewer A reads, and the nested
    CLI's cost counts against the budget."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-ra.")
        self.bank = os.path.join(self.root, "bank")
        self.group = os.path.join(self.root, "eval-slang-reviewer")
        self.reports = os.path.join(self.root, "reports")
        os.makedirs(self.group)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_the_fingerprint_covers_the_reviewer_agents_and_review_skills(self):
        write_file(os.path.join(self.group, "slang", "REVIEW.md"), "protocol")
        write_file(os.path.join(self.group, "slang", ".claude", "agents", "code-quality-reviewer.md"), "v1")
        write_file(os.path.join(self.group, "slang", ".claude", "skills", "slang-review-clarity", "SKILL.md"), "v1")
        write_file(os.path.join(self.group, "slang", "docs", "design", "coding-conventions.md"), "v1")
        write_file(os.path.join(self.group, "slang", "source", "a.cpp"), "not guidance")
        pinned = er.guidance_fingerprint(self.group)
        self.assertEqual(sorted(pinned["files"]), [
            "slang/.claude/agents/code-quality-reviewer.md", "slang/.claude/skills/slang-review-clarity/SKILL.md",
            "slang/REVIEW.md", "slang/docs/design/coding-conventions.md"])
        write_file(os.path.join(self.group, "slang", ".claude", "agents", "code-quality-reviewer.md"), "v2")
        self.assertIn("slang/.claude/agents/code-quality-reviewer.md", er.guidance_drift(self.group, pinned))

    def test_staged_inputs_hold_the_change_and_description_but_never_the_answer_key(self):
        row = write_review_task(self.bank, "slang-rev-1")
        row["revision"] = "d" * 40
        write_manifest(self.bank, [row])
        task = er.load_bank(self.bank, "review")[0]
        doc = er.stage_inputs(os.path.join(self.root, "inputs"), "job-1", task)
        self.assertEqual(doc["revision"], "d" * 40)
        out = os.path.join(self.root, "inputs", "job-1", "slang-rev-1")
        self.assertEqual(sorted(os.listdir(out)), ["change.patch", "task.json"])
        self.assertEqual(doc["title"], "Scope HLSL for-loop variables to the loop")
        self.assertIn("HLSL `for` loops now scope", doc["body"])
        self.assertNotIn("The change is a pull request", doc["body"])
        self.assertEqual(doc["base_commit"], "c" * 40)
        staged = read_text(out, "task.json")
        for hidden in ("expected_subsystem", "parser", "cuda"):
            self.assertNotIn(hidden, staged)

    def test_the_prompt_starts_review_trial_and_carries_no_diff(self):
        write_manifest(self.bank, [write_review_task(self.bank, "slang-rev-1")])
        task = er.load_bank(self.bank, "review")[0]
        prompt = er.build_reviewer_a_prompt(task, 2, "job-1", "/workspace/extra/eval-inputs", "abc123def456", 4000)
        self.assertIn("eval-runner/scripts/review_trial.py start --inputs /workspace/extra/eval-inputs/job-1/"
                      "slang-rev-1 --answer-dir /workspace/agent/eval/slang-rev-1/r2 --expect-guidance abc123def456 "
                      "--cap-chars 4000", prompt)
        self.assertIn("slang-pr-review-runner/scripts/wait-run.sh", prompt)
        self.assertNotIn("diff --git", prompt)
        self.assertNotIn("Scope HLSL", prompt)

    def test_the_reviewer_ac_prompt_adds_reviewer_c_and_its_time(self):
        write_manifest(self.bank, [write_review_task(self.bank, "slang-rev-1")])
        task = er.load_bank(self.bank, "review")[0]
        a = er.build_reviewer_a_prompt(task, 1, "job-1", "/mnt", "abc123def456", 4000, "reviewer-a")
        ac = er.build_reviewer_a_prompt(task, 1, "job-1", "/mnt", "abc123def456", 4000, "reviewer-ac")
        self.assertNotIn("--with-clarity", a)
        self.assertIn("--cap-chars 4000 --with-clarity\n", ac)
        self.assertIn("takes 75 to 125 minutes", ac)
        self.assertEqual(ac.replace(" --with-clarity", "").replace("75 to 125", "60 to 95"), a)

    def test_a_reviewer_ac_job_counts_both_reviewers_cost_and_keeps_reviewer_c_files_apart(self):
        write_manifest(self.bank, [write_review_task(self.bank, "slang-rev-1")])
        tasks = er.load_bank(self.bank, "review")
        write_file(os.path.join(tasks[0].dir, "tests", "test.sh"),
                   "#!/usr/bin/env bash\nmkdir -p \"$REWARD_DIR\"; echo 0.5 > \"$REWARD_DIR/reward.txt\"\n")

        def on_dispatch(task, repeat):
            d = er.answer_dir(self.group, task.id, repeat)
            for rel in ("reviewer-a/final-review.md", "reviewer-a/tool-uses.jsonl", "reviewer-c/clarity-review.md",
                        "reviewer-c/tool-uses.jsonl", "reviewer-c/prompt.txt"):
                write_file(os.path.join(d, rel), rel)
            write_file(os.path.join(d, er.REVIEWER_A_PROVENANCE),
                       json.dumps({"nested_cost_usd": 11.5, "clarity": {"exit": 0, "nested_cost_usd": 3.0}}))
            write_file(os.path.join(d, "answer.json"), json.dumps({"summary": "s", "findings": []}))
        dispatcher = FakeDispatcher(on_dispatch)
        cfg = er.JobConfig(job_id="job-rac", kind="review", group="g", group_dir=self.group, bank=self.bank,
                           variant="old", budget_usd=600.0, concurrency=1, limit=0, repeats=1,
                           poll_interval_sec=10.0, ci_grace_sec=60, reports_dir=self.reports, answer_cap_chars=4000,
                           pipeline="reviewer-ac")
        clock = FakeClock()
        job = er.EvalJob(cfg, tasks, dispatcher, er.Budget(600.0, lambda s: 0.75, 30.0), clock=clock,
                         sleep=clock.sleep, frozen={"guidance": {"id": "abc123def456"}})
        trial = job.run_all()[0]
        self.assertEqual(trial.status, er.SCORED)
        self.assertEqual(trial.cost_usd, 15.25)
        self.assertIn("--with-clarity", dispatcher.calls[0][1])
        kept = os.path.join(job.job_dir, "trials", trial.trial_name, "agent")
        files = sorted(os.path.relpath(os.path.join(r, f), kept) for r, _d, fs in os.walk(kept) for f in fs)
        self.assertEqual(files, ["final-review.md", er.REVIEWER_A_PROVENANCE, "reviewer-c/clarity-review.md",
                                 "reviewer-c/prompt.txt", "reviewer-c/tool-uses.jsonl", "tool-uses.jsonl"])
        self.assertEqual(read_text(kept, "tool-uses.jsonl"), "reviewer-a/tool-uses.jsonl")

    def test_nested_cost_is_added_to_the_session_and_counts_against_the_cap(self):
        b = er.Budget(cap_usd=30.0, cost_reader=lambda s: 1.0, fallback_usd=20.0)
        b.refresh("s-1")
        b.add_extra("s-1", 12.0)
        self.assertEqual(b.finish("s-1"), 13.0)
        self.assertEqual(b.committed_usd(), 13.0)
        self.assertEqual(b.known_usd(), 13.0)
        self.assertFalse(b.can_dispatch()[0])  # 13 + the 20 USD estimate passes 30

    def test_a_job_scores_the_answer_review_trial_wrote_and_keeps_its_provenance(self):
        write_manifest(self.bank, [write_review_task(self.bank, "slang-rev-1")])
        tasks = er.load_bank(self.bank, "review")
        write_file(os.path.join(tasks[0].dir, "tests", "test.sh"),
                   "#!/usr/bin/env bash\nmkdir -p \"$REWARD_DIR\"; echo 0.5 > \"$REWARD_DIR/reward.txt\"\n")

        def on_dispatch(task, repeat):
            d = er.answer_dir(self.group, task.id, repeat)
            write_file(os.path.join(d, "reviewer-a", "final-review.md"), "**Verdict**: ok")
            write_file(os.path.join(d, er.REVIEWER_A_PROVENANCE), json.dumps({"nested_cost_usd": 11.5}))
            write_file(os.path.join(d, "answer.json"), json.dumps({"summary": "s", "findings": []}))
        dispatcher = FakeDispatcher(on_dispatch)
        cfg = er.JobConfig(job_id="job-ra", kind="review", group="g", group_dir=self.group, bank=self.bank,
                           variant="old", budget_usd=600.0, concurrency=1, limit=0, repeats=1,
                           poll_interval_sec=10.0, ci_grace_sec=60, reports_dir=self.reports, answer_cap_chars=4000,
                           pipeline="reviewer-a")
        clock = FakeClock()
        job = er.EvalJob(cfg, tasks, dispatcher, er.Budget(600.0, lambda s: 0.75, 20.0), clock=clock,
                         sleep=clock.sleep, frozen={"guidance": {"id": "abc123def456"}})
        trial = job.run_all()[0]
        self.assertEqual(trial.status, er.SCORED)
        self.assertEqual(trial.cost_usd, 12.25)
        self.assertIn("--expect-guidance abc123def456", dispatcher.calls[0][1])
        kept = os.path.join(job.job_dir, "trials", trial.trial_name, "agent")
        self.assertEqual(sorted(os.listdir(kept)), ["final-review.md", er.REVIEWER_A_PROVENANCE])
        summary = er.write_job(cfg, job)
        self.assertEqual(summary["pipeline"], "reviewer-a")
        self.assertIn("nested review CLI", summary["cost_signal"])
        self.assertEqual(read_json(job.job_dir, "config.json")["agents"][0]["pipeline"], "reviewer-a")

    def test_a_resume_under_another_pipeline_is_refused(self):
        saved = {"agents": [{"name": "g", "variant": "v", "pipeline": "reviewer-a"}], "datasets": [{"kind": "review"}]}
        now = {"agents": [{"name": "g", "variant": "v", "pipeline": "direct"}], "datasets": [{"kind": "review"}]}
        self.assertEqual(er.resume_conflicts(saved, now), ["pipeline: started with 'reviewer-a', now 'direct'"])

    def test_main_refuses_reviewer_a_for_other_kinds_and_stages_inputs_for_review(self):
        write_manifest(self.bank, [write_review_task(self.bank, "slang-rev-1")])
        argv = [sys.executable, os.path.join(HERE, "eval_run.py"), "--bank", self.bank, "--group", "g",
                "--group-dir", self.group, "--reports", self.reports, "--pipeline", "reviewer-a", "--dry-run"]
        r = subprocess.run(argv + ["--kind", "triage"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("give --kind review", r.stderr)
        r = subprocess.run(argv + ["--kind", "review", "--answer-cap-chars", "4000"], capture_output=True, text=True,
                           check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(timeout 7200s", r.stderr)
        argv[argv.index("reviewer-a")] = "reviewer-ac"
        r = subprocess.run(argv + ["--kind", "review"], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(timeout 10800s", r.stderr)


class ReportTest(unittest.TestCase):
    """`eval_run.py report <job>`: a finished job whose unknown trials were re-scored after
    it closed (verifier/reward.txt written into the trial directories) gets its derived
    files rebuilt; nothing is dispatched and the previous page is kept."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="eval-report.")
        self.job_dir = os.path.join(self.root, "evals", "job-1")
        os.makedirs(os.path.join(self.root, "evals", "base-1"))
        with open(os.path.join(self.root, "evals", "base-1", "trials.jsonl"), "w") as fh:
            fh.writelines(json.dumps(t) + "\n" for t in [
                self.trial("slang-1", 1, 0.0), self.trial("slang-1", 2, 1.0),
                self.trial("slang-2", 1, 0.5), self.trial("slang-3", 1, 1.0)])
        os.makedirs(self.job_dir)
        self.trials = [
            self.trial("slang-1", 1, 1.0),
            self.trial("slang-1", 2, None, "unknown", "judge unavailable: Connection refused"),
            self.trial("slang-2", 1, None, "unknown", "judge unavailable: Connection refused"),
            self.trial("slang-2", 2, None, "skipped", "budget"),
            self.trial("slang-3", 1, None, "unknown", "judge unavailable: Connection refused"),
        ]
        with open(os.path.join(self.job_dir, "trials.jsonl"), "w") as fh:
            fh.writelines(json.dumps(t) + "\n" for t in self.trials)
        # job.json as a run before `compare_job` existed wrote it: the summary keys plus the
        # compare dict under "compare" (which hides the baseline id).
        with open(os.path.join(self.job_dir, "job.json"), "w") as fh:
            json.dump({"schema": 2, "job_id": "job-1", "kind": "review", "variant": "v2", "group": "g",
                       "repeats": 2, "tasks": 3, "trials": 5, "dispatched": 4, "scored": 1, "unknown": 3,
                       "timeouts": 0, "errors": 0, "skipped": 1, "mean_reward": 1.0, "pass_at_k": 1.0,
                       "low_signal_tasks": 0, "cost_usd": 12.5, "cost_signal": "ncl cost-cap status",
                       "budget_usd": 10.0, "stopped_for_budget": True, "duration_sec": 99.0,
                       "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:01:39Z",
                       "frozen": {}, "compare": {"tasks_compared": 1}, "task_results": {}, "trial_results": []}, fh)
        with open(os.path.join(self.job_dir, "scorecard.html"), "w") as fh:
            fh.write("<h1>OLD PAGE</h1>\n<h2>Baseline base-1 vs variant v2</h2>\n")
        self.write_reward("slang-1#r2", "0.75\n")
        self.write_reward("slang-2#r1", "# judge note\n1.7\n")      # clamped to 1.0
        os.makedirs(os.path.join(self.job_dir, "trials", "slang-3#r1__cafe", "verifier"))  # no reward.txt

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    @staticmethod
    def trial(task, repeat, reward, status="scored", reason="verifier exited 0"):
        return {"task_id": task, "repeat": repeat, "trial_id": f"{task}#r{repeat}", "attempt": 1, "kind": "review",
                "status": status, "reward": reward, "reason": reason, "cost_usd": 2.5, "duration_sec": 100.0}

    def write_reward(self, trial_id, text):
        d = os.path.join(self.job_dir, "trials", f"{trial_id}__1-ab12", "verifier")
        os.makedirs(d)
        with open(os.path.join(d, "reward.txt"), "w") as fh:
            fh.write(text)

    def test_report_counts_rescored_trials_and_recomputes_the_comparison(self):
        out = er.rebuild_job(self.root, "job-1", now=lambda: 1_800_000_000.0)
        self.assertEqual(out["rescored"], 2)
        rows = {t["trial_id"]: t for t in er.load_trials(self.root, "job-1")}
        self.assertEqual((rows["slang-1#r2"]["status"], rows["slang-1#r2"]["reward"]), ("scored", 0.75))
        self.assertEqual((rows["slang-2#r1"]["status"], rows["slang-2#r1"]["reward"]), ("scored", 1.0))
        self.assertEqual(rows["slang-1#r2"]["reason"], er.RESCORED_REASON)
        self.assertEqual((rows["slang-3#r1"]["status"], rows["slang-3#r1"]["reward"]), ("unknown", None))
        self.assertEqual(rows["slang-2#r2"]["status"], "skipped")
        job = read_json(self.job_dir, "job.json")
        self.assertEqual((job["scored"], job["unknown"], job["skipped"], job["status"]), (3, 1, 1, "stopped"))
        self.assertEqual(job["mean_reward"], 0.9375)       # task means 0.875 and 1.0
        self.assertEqual(job["compare_job"], "base-1")      # recovered from the old page's heading
        cr = job["compare_result"]
        self.assertEqual((cr["tasks_compared"], cr["paired_delta_mean"], cr["wins"]), (2, 0.4375, 2))
        self.assertEqual(job["regenerated"], {"at": "2027-01-15T08:00:00Z", "rescored_trials": 2})
        self.assertEqual(read_json(self.job_dir, "result.json")["stats"]["evals"]["review"]["n_trials"], 3)
        self.assertIn("OLD PAGE", read_text(self.job_dir, "scorecard.prev.html"))
        page = read_text(self.job_dir, "scorecard.html")
        self.assertNotIn("OLD PAGE", page)
        self.assertIn("Regenerated 2027-01-15T08:00:00Z from the trial directories: 2 trial(s) re-scored", page)
        self.assertIn("Baseline base-1 vs variant v2", page)
        self.assertIn(er.RESCORED_REASON, page)

    def test_second_report_changes_nothing(self):
        er.rebuild_job(self.root, "job-1", now=lambda: 1_800_000_000.0)
        before = {f: read_text(self.job_dir, f) for f in ("trials.jsonl", "job.json", "result.json", "scorecard.html")}
        out = er.rebuild_job(self.root, "job-1", now=lambda: 1_800_000_000.0)
        self.assertEqual(out["rescored"], 0)
        after = {f: read_text(self.job_dir, f) for f in before}
        self.assertEqual(after, before)

    def test_report_cli_prints_one_line_and_a_missing_job_is_exit_2(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, "eval_run.py"), "report", "job-1", "--reports", self.root],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.count("\n"), 1)
        self.assertIn("job job-1: report rebuilt — 2 trial(s) re-scored, scored 3/5, mean reward 0.9375", r.stdout)
        self.assertIn("paired Δ 0.4375", r.stdout)
        self.assertTrue(r.stdout.rstrip().endswith(os.path.join(self.job_dir, "scorecard.html")))
        r = subprocess.run([sys.executable, os.path.join(HERE, "eval_run.py"), "report", "job-9", "--reports", self.root],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no job job-9", r.stderr)


class MetricsTest(unittest.TestCase):
    """The nanoclaw_evals measurement re-emits latest.json without re-deriving a
    reward, and a missing report is an error, not zero."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="evals-metrics-test.")
        self.metrics = load_module("nanoclaw_metrics_under_evals_test",
                                   os.path.join(REPO, "ops", "metrics", "nanoclaw-metrics.py"),
                                   {"NANOCLAW_DIR": self.root})

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def _write(self, doc):
        out_dir = os.path.join(self.root, "groups", "eval-compliance", "reports", "evals")
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "latest.json"), "w") as fh:
            json.dump(doc, fh)

    def test_emits_job_summary(self):
        self._write({"job_id": "20261016-090000-triage-baseline", "kind": "triage", "variant": "baseline",
                     "status": "partial", "tasks": 60, "trials": 180, "repeats": 3, "dispatched": 180, "scored": 170,
                     "unknown": 2, "timeouts": 5, "errors": 3, "skipped": 0, "mean_reward": 0.7316, "pass_at_k": 0.85,
                     "pass_rate": 0.7, "low_signal_tasks": 12, "cost_usd": 212.4, "cost_known_sessions": 180,
                     "budget_usd": 300.0, "stopped_for_budget": False, "duration_sec": 5400.5,
                     "frozen": {"group": {"model": {"model_id": "claude-fable-5-1"}}}})
        self.metrics.collect_evals()
        self.assertEqual(len(self.metrics._out), 1)
        line = self.metrics._out[0]
        self.assertTrue(line.startswith("nanoclaw_evals,kind=triage,model=claude-fable-5-1,status=partial,variant=baseline "), line)
        for frag in ("tasks=60i", "trials=180i", "repeats=3i", "scored=170i", "timeouts=5i", "mean_reward=0.7316",
                     "pass_at_k=0.85", "low_signal_tasks=12i", "cost_usd=212.4", "budget_usd=300",
                     'job_id="20261016-090000-triage-baseline"', "stopped_for_budget=false", "duration_sec=5400i"):
            self.assertIn(frag, line)

    def test_no_scored_task_means_no_reward_field_not_zero(self):
        self._write({"job_id": "j", "kind": "fixer", "variant": "v", "status": "stopped", "tasks": 3,
                     "mean_reward": None, "pass_at_k": None, "cost_usd": None, "stopped_for_budget": True})
        self.metrics.collect_evals()
        line = self.metrics._out[0]
        self.assertNotIn("mean_reward", line)
        self.assertNotIn("pass_at_k", line)
        self.assertNotIn("cost_usd", line)
        self.assertIn("model=unresolved", line)
        self.assertIn("stopped_for_budget=true", line)

    def test_missing_report_is_an_error_not_zero(self):
        with self.assertRaises(OSError):
            self.metrics.collect_evals()
        self.assertEqual(self.metrics._out, [])


if __name__ == "__main__":
    unittest.main()
