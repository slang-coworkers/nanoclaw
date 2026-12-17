"""Tests for review_trial.py: the Reviewer A trial an eval_run.py job with
`--pipeline reviewer-a` asks the eval copy to run, and the Reviewer C run `--pipeline
reviewer-ac` adds to it.

The arm's checkout is a real git repository in a temporary directory, and the review
runners are stub skills whose repro.sh and run-clarity.sh record what they were given and
write the files the real ones write (stream.jsonl, tool-uses.jsonl, final-review.md,
clarity-review.md). No test starts claude, reaches the network or reads a production path.
"""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


er = load("eval_run")
rt = load("review_trial")

FINAL_REVIEW = """Reviewed with the pre-staged diff.

---

**Verdict**: 🔴 Has issues — 2 bug(s), 1 gap(s)

The change scopes HLSL for-loop variables. Lowering misses the nested case. A test is missing.

<details>
<summary>Changes Overview</summary>

**Parser** (`source/slang/slang-parser.cpp`)
- What changed: the loop scope.

</details>

## Inline comments

### `source/slang/slang-parser.cpp:7792`

🔴 **Bug**: Scope pushed twice

The scope is pushed in ParseForStatement and again in the caller, so the variable is popped early.

**Suggested fix**:
```
popScope();

pushScope();
```

### `source/slang/slang-lower-to-ir.cpp:120-130`

🔴 **Bug**: Nested loops lose the outer variable

The lowering reads the inner scope only.

### `tests/hlsl/for-scope.slang:1`

🟡 **Gap**: No test for a read before the loop

Add a test that reads `i` before the loop.
"""

STUB_REPRO = r"""#!/usr/bin/env bash
# Stub of slang-pr-review-runner/scripts/repro.sh: records its inputs and writes the files
# the real one writes.
set -euo pipefail
: "${MODE:?}" "${REPO_ROOT:?}" "${RUN_DIR:?}" "${PATCH_FILE:?}"
cd "$REPO_ROOT"
{
  echo "mode=$MODE"
  echo "pwd=$(pwd)"
  echo "review_md=$(cat REVIEW.md)"
  echo "agent=$(cat .claude/agents/code-quality-reviewer.md)"
  echo "stale_agent=$([ -e .claude/agents/old-reviewer.md ] && echo present || echo absent)"
  echo "touched_claude_md=$(cat CLAUDE.md)"
  echo "status=$(git status --porcelain | tr '\n' ' ')"
  echo "context=$(cat tmp/context.json | tr -d '\n')"
  echo "files=$(cat tmp/pr-files.txt | tr '\n' ' ')"
} > "$RUN_DIR/seen.txt"
if [ -n "${STUB_EDIT_ARM:-}" ]; then echo "edited" >> "$STUB_EDIT_ARM"; fi
if [ -n "${STUB_STREAM:-}" ]; then cp "$STUB_STREAM" "$RUN_DIR/stream.jsonl"; else
echo '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","input":{}}]}}' > "$RUN_DIR/stream.jsonl"; fi
echo '{"type":"result","subtype":"success","total_cost_usd":12.5,"num_turns":40,"duration_ms":3600000,"is_error":false}' >> "$RUN_DIR/stream.jsonl"
echo '{"name": "Agent", "input": {}}' > "$RUN_DIR/tool-uses.jsonl"
cp "$STUB_FINAL_REVIEW" "$RUN_DIR/final-review.md"
cp tmp/pr-diff.patch "$RUN_DIR/pr-diff.seen"
"""


# A Reviewer C clarity-review.md in the canonical candidate format of the slang-review-*
# clarity skills, shortened from production runs: the model's preamble, a quoted review body,
# candidates whose Context code blocks hold `#` lines, a range location, an unfiltered status
# and a `## Dropped` section.
CLARITY_REVIEW = """The pipeline is complete. Final canonical file contents:

# Clarity Review Candidates — PR 15156

## Review Body

> Kimi K3-authored clarity review:
>
> > ## Main Concerns
>
> None of these are blocking concerns.

## Kept

### C001: Section comment does not say why borrowed-spelling lookup exists or who benefits

- Status: Keep
- Confidence: Medium
- Scope decision: Direct
- Overlap decision: Keep
- Location: `source/compiler-core/slang-name.h:61`
- GitHub link:

Context:

```cpp
private:
    // The hash and comparison both opt in to lookup by slice.
```

Proposed comment:

> This comment says what the policies enable but not why that matters.
>
> Please consider stating the motivation here in a sentence.

Notes:
- Status: Drop
Raised because the new `private:` section adds real machinery.

### C004: The empty `#else` arm is justified with an abstract distinction

- Status: Revise
- Location: `source/core/slang-signal.cpp:122-125`

Context:

```cpp
#else
### FG999: not a candidate inside a code block
## Dropped
#endif
```

Proposed comment:

> A reader meeting this empty arm will ask why the `else if` exists at all.

### FG006: The new section strands the link definitions mid-document

- Status: Keep
- Location: `docs/debugging.md:72`

Context:

```markdown
## Controlling assertion behavior (the `SLANG_ASSERT` environment variable)
```

Proposed comment:

> The new section is appended after the document's link-reference definitions.

### FG005: The test does not say which edge the empty spelling pins

- Status: Needs judgment call
- Location: tools/slang-unit-test/unit-test-name-pool.cpp:1

Proposed comment:

> These exercise the null-data-pointer edge; say so.

### C009: A candidate the scope filter never saw

- Status: Proposed
- Location: `source/compiler-core/slang-name.h:63`

Proposed comment:

> Unfiltered.

## Dropped

### FG001: `NameTextEqual` doc comment attributes the argument order to `Dictionary`

- Status: Drop
- Location: `source/compiler-core/slang-name.h:62`

Proposed comment:

> The argument order comes from the underlying map.

### FG003: A candidate merged into C001

- Status: Keep
- Location: `source/compiler-core/slang-name.h:62`

Proposed comment:

> Merged.
"""

# The change those candidates review. Its first hunk adds a line whose own text starts with
# `++`, so the patch line reads `+++ `; the second ends without a newline.
CLARITY_PATCH = """diff --git a/source/compiler-core/slang-name.h b/source/compiler-core/slang-name.h
--- a/source/compiler-core/slang-name.h
+++ b/source/compiler-core/slang-name.h
@@ -59,3 +59,6 @@ struct NamePool
 {
 private:
+    // The hash and comparison both opt in to lookup by slice.
+    // The lexer then looks names up without a String.
+++ text that starts with two plus signs
     Dictionary<String, Name*> names;
diff --git a/source/core/slang-signal.cpp b/source/core/slang-signal.cpp
--- a/source/core/slang-signal.cpp
+++ b/source/core/slang-signal.cpp
@@ -122,3 +122,4 @@ void handleAssert()
 #else
-    // old comment
+    // With exceptions enabled this branch is deliberately empty.
+    // The throw happens in handleSignal below.
 #endif
\\ No newline at end of file
diff --git a/docs/debugging.md b/docs/debugging.md
--- a/docs/debugging.md
+++ b/docs/debugging.md
@@ -71,2 +71,4 @@
 [lldb]: https://lldb.llvm.org/index.html

+## Controlling assertion behavior
+
diff --git a/tools/old.cpp b/tools/old.cpp
deleted file mode 100644
--- a/tools/old.cpp
+++ /dev/null
@@ -1,2 +0,0 @@
-int old = 1;
-int older = 2;
diff --git a/tools/slang-unit-test/unit-test-name-pool.cpp b/tools/slang-unit-test/unit-test-name-pool.cpp
new file mode 100644
--- /dev/null
+++ b/tools/slang-unit-test/unit-test-name-pool.cpp
@@ -0,0 +1,2 @@
+// Both lookups find the name.
+SLANG_UNIT_TEST(namePool) {}
"""

# Reviewer C's review of the trial's own change (CLAUDE.md and src/a.cpp, line 1 each).
TRIAL_CLARITY_REVIEW = """## Kept

### C001: The new value of `a` is not explained

- Status: Keep
- Location: `src/a.cpp:1`

Proposed comment:

> Say why `a` is 3.

### C002: A comment on a line the change does not touch

- Status: Keep
- Location: `src/w.cpp:2`

Proposed comment:

> Unrelated to the change.
"""

STUB_CLARITY = r"""#!/usr/bin/env bash
# Stub of slang-clarity-review-runner/scripts/run-clarity.sh: records its arguments and
# environment and writes the files the real one writes.
set -euo pipefail
: "${CLARITY_RUN_DIR:?}" "${REPO_ROOT:?}"
printf '%s\n' "$@" > "$CLARITY_RUN_DIR/args.txt"
base="$(grep -A1 -x -- --base "$CLARITY_RUN_DIR/args.txt" | tail -1)"
{
  echo "repo_root=$REPO_ROOT"
  echo "worktree_root=${CLARITY_WORKTREE_ROOT:-}"
  echo "max_turns=${CLARITY_MAX_TURNS:-}"
  echo "base_review_md=$(git -C "$REPO_ROOT" show "$base:REVIEW.md")"
} > "$CLARITY_RUN_DIR/seen.txt"
if [ -z "${STUB_CLARITY_NO_BASE:-}" ]; then echo "  - The change is committed at HEAD on top of $base; its diff is" > "$CLARITY_RUN_DIR/prompt.txt"; fi
echo '{"type":"result","subtype":"success","total_cost_usd":4.5,"num_turns":30,"is_error":false}' > "$CLARITY_RUN_DIR/stream.jsonl"
echo '{"name": "Read", "input": {}}' > "$CLARITY_RUN_DIR/tool-uses.jsonl"
if [ -z "${STUB_CLARITY_NO_FILE:-}" ]; then cp "$STUB_CLARITY_REVIEW" "$CLARITY_RUN_DIR/clarity-review.md"; fi
exit "${STUB_CLARITY_EXIT:-0}"
"""


def sh(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True).stdout


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(text)


class ReviewTextTest(unittest.TestCase):
    def test_final_review_becomes_summary_and_findings(self):
        summary, findings = rt.parse_final_review(FINAL_REVIEW)
        self.assertTrue(summary.startswith("**Verdict**: 🔴 Has issues"))
        self.assertIn("Lowering misses the nested case.", summary)
        self.assertNotIn("Changes Overview", summary)
        self.assertEqual([(f["file"], f["line"]) for f in findings], [
            ("source/slang/slang-parser.cpp", 7792), ("source/slang/slang-lower-to-ir.cpp", 120),
            ("tests/hlsl/for-scope.slang", 1)])
        self.assertTrue(findings[0]["comment"].startswith("🔴 **Bug**: Scope pushed twice"))
        self.assertIn("pushScope();", findings[0]["comment"])
        self.assertNotIn("Nested loops", findings[0]["comment"])

    def test_a_review_without_headers_falls_back_to_its_findings_table(self):
        text = ("**Verdict**: 🔴 Has issues — 1 bug(s)\n\nShort.\n\n| Severity | Location | Finding |\n"
                "|----------|----------|---------|\n| 🔴 Bug | `a/b.cpp:12` | Off by one |\n")
        _summary, findings = rt.parse_final_review(text)
        self.assertEqual(findings, [{"file": "a/b.cpp", "line": 12, "comment": "🔴 Bug: Off by one"}])

    def test_the_cap_keeps_titles_first_then_paragraphs_and_reports_what_it_dropped(self):
        summary, findings = rt.parse_final_review(FINAL_REVIEW)
        full, dropped = rt.fit_review(summary, findings, 0)
        self.assertEqual((full["findings"], dropped), (findings, []))
        titles = len(summary) + sum(len(rt.split_blocks(f["comment"])[0]) for f in findings)
        answer, dropped = rt.fit_review(summary, findings, titles + 5)
        self.assertEqual(dropped, [])
        self.assertLessEqual(er.review_text_chars(answer), titles + 5)
        for got, want in zip(answer["findings"], findings):
            self.assertTrue(got["comment"].startswith(rt.split_blocks(want["comment"])[0]))
            self.assertTrue(want["comment"].startswith(got["comment"]))  # cut at a paragraph, never rewritten
        roomy, _ = rt.fit_review(summary, findings, titles + 300)
        self.assertGreater(er.review_text_chars(roomy), er.review_text_chars(answer))
        self.assertLessEqual(er.review_text_chars(roomy), titles + 300)
        tight, dropped = rt.fit_review(summary, findings, 120)
        self.assertLessEqual(er.review_text_chars(tight), 120)
        self.assertTrue(dropped)

    def test_nested_cost_comes_from_the_last_result_record(self):
        d = tempfile.mkdtemp()
        try:
            write(d, "s.jsonl", '{"type":"result","total_cost_usd":1.0}\nnot json\n'
                                '{"type":"result","total_cost_usd":7.25,"num_turns":3}\n')
            self.assertEqual(rt.nested_run_stats(os.path.join(d, "s.jsonl"))["nested_cost_usd"], 7.25)
            self.assertEqual(rt.nested_run_stats(os.path.join(d, "missing")), {})
        finally:
            shutil.rmtree(d)

    def test_a_subagent_lost_to_a_rate_limit_is_named_unless_a_retry_finished(self):
        d = tempfile.mkdtemp()
        try:
            write(d, "s.jsonl", "\n".join(json.dumps(r) for r in subagent_stream(
                [("a1", "test-coverage-reviewer", "429"), ("a2", "code-quality-reviewer", "ok"),
                 ("a3", "documentation-accuracy-reviewer", "429"), ("a4", "test-coverage-reviewer", "ok"),
                 ("a5", "security-code-reviewer", "Agent failed: bad input")])
                + [{"type": "system", "subtype": "permission_denied", "message": "Bash needs approval"}]) + "\n")
            out = rt.subagent_outcomes(os.path.join(d, "s.jsonl"))
            self.assertEqual(out["dispatched"], 5)
            self.assertEqual(out["infra_errors"], ["test-coverage-reviewer", "documentation-accuracy-reviewer"])
            # The retried test-coverage reviewer finished; a non-infrastructure error is the review's own.
            self.assertEqual(out["lost"], ["documentation-accuracy-reviewer"])
            self.assertEqual(rt.subagent_outcomes(os.path.join(d, "missing")), {})
        finally:
            shutil.rmtree(d)


def subagent_stream(calls):
    """Main-thread stream records: one Agent dispatch and its result per (id, type, outcome)."""
    recs = []
    for tid, kind, outcome in calls:
        recs.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": "Agent", "input": {"subagent_type": kind}}]}})
        if outcome == "429":
            res = {"type": "tool_result", "tool_use_id": tid, "is_error": True,
                   "content": "Agent terminated early due to an API error: API Error: Request rejected (429)"}
        elif outcome == "ok":
            res = {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": "findings"}]}
        else:
            res = {"type": "tool_result", "tool_use_id": tid, "is_error": True, "content": outcome}
        recs.append({"type": "user", "message": {"content": [res]}})
        # A subagent's own records carry parent_tool_use_id and do not count as dispatches.
        recs.append({"type": "assistant", "parent_tool_use_id": tid, "message": {"content": [
            {"type": "tool_use", "id": tid + "-sub", "name": "Agent", "input": {"subagent_type": "nested"}}]}})
    return recs


class ClarityReviewTest(unittest.TestCase):
    """Reviewer C's clarity-review.md, the lines a patch adds, and the findings production posts from the two."""

    def test_every_candidate_is_read_with_its_status_location_and_quoted_comment(self):
        items = rt.parse_clarity_review(CLARITY_REVIEW)
        self.assertEqual([c["id"] for c in items], ["C001", "C004", "FG006", "FG005", "C009", "FG001", "FG003"])
        self.assertEqual([c["status"] for c in items],
                         ["Keep", "Revise", "Keep", "Needs judgment call", "Proposed", "Drop", "Keep"])
        self.assertEqual([c["dropped"] for c in items], [False] * 5 + [True] * 2)
        self.assertEqual(items[1]["location"], "`source/core/slang-signal.cpp:122-125`")
        # The quote keeps its paragraphs; the `- Status: Drop` in C001's notes is not its status.
        self.assertEqual(items[0]["comment"], "This comment says what the policies enable but not why that matters."
                         "\n\nPlease consider stating the motivation here in a sentence.")

    def test_a_file_wrapped_in_one_markdown_fence_is_read_as_its_content(self):
        wrapped = "Final canonical file contents:\n\n````markdown\n" + CLARITY_REVIEW + "````\n"
        self.assertEqual(rt.parse_clarity_review(wrapped), rt.parse_clarity_review(CLARITY_REVIEW))

    def test_added_lines_are_counted_on_the_new_side_of_each_hunk(self):
        self.assertEqual(rt.added_lines(CLARITY_PATCH), {
            "source/compiler-core/slang-name.h": {61, 62, 63},
            "source/core/slang-signal.cpp": {123, 124},
            "docs/debugging.md": {73, 74},
            "tools/slang-unit-test/unit-test-name-pool.cpp": {1, 2}})

    def test_only_postable_items_on_added_lines_become_findings_with_their_title_first(self):
        items, findings = rt.clarity_findings(CLARITY_REVIEW, CLARITY_PATCH)
        self.assertEqual(len(items), 7)
        # FG006 sits on a context line, C009 was never filtered, FG001 and FG003 are dropped.
        self.assertEqual([(f["file"], f["line"]) for f in findings], [
            ("source/compiler-core/slang-name.h", 61), ("source/core/slang-signal.cpp", 123),
            ("tools/slang-unit-test/unit-test-name-pool.cpp", 1)])
        self.assertTrue(findings[1]["comment"].startswith(
            "🟣 **Clarity: The empty `#else` arm is justified with an abstract distinction**\n\nA reader"))


class TrialTest(unittest.TestCase):
    """A whole `run` against a real checkout and the stub runner."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="review-trial.")
        self.group = os.path.join(self.root, "agent")
        self.checkout = os.path.join(self.group, "slang")
        os.makedirs(self.checkout)
        sh(self.checkout, "init", "-q", "-b", "master")
        sh(self.checkout, "config", "user.email", "t@t")
        sh(self.checkout, "config", "user.name", "t")
        # The base commit the task's change applies to, with its era's guidance.
        write(self.checkout, ".gitignore", "/tmp/\n")
        write(self.checkout, "REVIEW.md", "base review protocol\n")
        write(self.checkout, "CLAUDE.md", "base claude\n")
        write(self.checkout, ".claude/agents/code-quality-reviewer.md", "base agent\n")
        write(self.checkout, ".claude/agents/old-reviewer.md", "an agent the arm removed\n")
        write(self.checkout, "src/a.cpp", "int a = 1;\n")
        write(self.checkout, "src/w.cpp", "int w = 1;\r\nint v = 1;\r\n")  # CRLF line endings
        sh(self.checkout, "add", "-A")
        sh(self.checkout, "commit", "-q", "-m", "base")
        self.base = sh(self.checkout, "rev-parse", "HEAD").strip()
        # The arm: later guidance on the checked-out branch.
        write(self.checkout, "REVIEW.md", "ARM review protocol\n")
        write(self.checkout, "CLAUDE.md", "ARM claude\n")
        write(self.checkout, ".claude/agents/code-quality-reviewer.md", "ARM agent\n")
        os.remove(os.path.join(self.checkout, ".claude/agents/old-reviewer.md"))
        write(self.checkout, "src/a.cpp", "int a = 2;\n")
        sh(self.checkout, "add", "-A")
        sh(self.checkout, "commit", "-q", "-m", "arm")
        self.arm_head = sh(self.checkout, "rev-parse", "HEAD").strip()
        # The change under review touches CLAUDE.md, so that file stays as the base has it.
        self.inputs = os.path.join(self.root, "inputs", "job-1", "slang-rev-1")
        os.makedirs(self.inputs)
        patch = ("diff --git a/CLAUDE.md b/CLAUDE.md\n--- a/CLAUDE.md\n+++ b/CLAUDE.md\n@@ -1 +1 @@\n"
                 "-base claude\n+changed claude\n"
                 "diff --git a/src/a.cpp b/src/a.cpp\n--- a/src/a.cpp\n+++ b/src/a.cpp\n@@ -1 +1 @@\n"
                 "-int a = 1;\n+int a = 3;\n")
        write(self.inputs, "change.patch", patch)
        write(self.inputs, "task.json", json.dumps({
            "task_id": "slang-rev-1", "base_commit": self.base, "title": "Scope loops", "body": "Why.",
            "diff_sha256": hashlib.sha256(patch.encode()).hexdigest()}))
        self.runner = os.path.join(self.root, "runner")
        write(self.runner, "SKILL.md", "---\ngithub-ref: b803d28\ngithub-tree-sha: abc123\n---\n")
        write(self.runner, "scripts/repro.sh", STUB_REPRO)
        self.clarity_runner = os.path.join(self.root, "clarity-runner")
        write(self.clarity_runner, "scripts/run-clarity.sh", STUB_CLARITY)
        write(self.root, "clarity-review.md", TRIAL_CLARITY_REVIEW)
        os.environ["STUB_CLARITY_REVIEW"] = os.path.join(self.root, "clarity-review.md")
        write(self.root, "final-review.md", FINAL_REVIEW)
        self.answer = os.path.join(self.group, "eval", "slang-rev-1", "r1")
        os.environ["STUB_FINAL_REVIEW"] = os.path.join(self.root, "final-review.md")
        os.environ.pop("STUB_EDIT_ARM", None)
        self.guidance = er.guidance_fingerprint(self.group)["id"]

    def tearDown(self):
        for name in ("STUB_FINAL_REVIEW", "STUB_EDIT_ARM", "STUB_CLARITY_REVIEW", "STUB_CLARITY_EXIT",
                     "STUB_CLARITY_NO_FILE", "STUB_CLARITY_NO_BASE"):
            os.environ.pop(name, None)
        shutil.rmtree(self.root, ignore_errors=True)

    def args(self, **kw):
        argv = ["run", "--inputs", self.inputs, "--answer-dir", self.answer, "--expect-guidance",
                kw.get("guidance", self.guidance), "--cap-chars", str(kw.get("cap", 4000)), "--group-dir", self.group,
                "--runner", self.runner]
        if kw.get("clarity"):
            argv += ["--with-clarity", "--clarity-runner", kw.get("clarity_runner", self.clarity_runner)]
        return rt.parse_args(argv)

    def read(self, *parts):
        with open(os.path.join(*parts)) as fh:
            return fh.read()

    def test_reviewer_a_reviews_the_base_with_the_arms_guidance_and_leaves_the_checkout_alone(self):
        self.assertEqual(rt.run_trial(self.args()), 0)
        seen = dict(line.split("=", 1) for line in self.read(self.answer, "reviewer-a", "seen.txt").splitlines())
        self.assertEqual(seen["mode"], "patch")
        self.assertEqual(seen["review_md"], "ARM review protocol")
        self.assertEqual(seen["agent"], "ARM agent")
        self.assertEqual(seen["stale_agent"], "absent")
        # CLAUDE.md is part of the change, so the reviewer reads it as the diff's base has it.
        self.assertEqual(seen["touched_claude_md"], "base claude")
        self.assertEqual(seen["status"].strip(), "")  # the overlay is committed: a clean tree
        context = json.loads(seen["context"])
        self.assertEqual((context["repo"], context["pr"], context["title"]), ("(local-patch)", "(patch:pr-diff.patch)",
                                                                             "Scope loops"))
        self.assertEqual(seen["files"].split(), ["CLAUDE.md", "src/a.cpp"])
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertEqual(set(answer), {"summary", "findings"})
        self.assertEqual(len(answer["findings"]), 3)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["nested_cost_usd"], 12.5)
        self.assertEqual(prov["runner"]["github-ref"], "b803d28")
        self.assertEqual(prov["guidance_before"]["id"], self.guidance)
        self.assertEqual(prov["guidance_after"]["id"], self.guidance)
        self.assertEqual(prov["overlay"]["kept_as_base"], ["CLAUDE.md"])
        self.assertIn(".claude/agents/old-reviewer.md", prov["overlay"]["deleted"])
        self.assertIn("REVIEW.md", prov["overlay"]["copied"])
        self.assertTrue(os.path.isfile(os.path.join(self.answer, "answer.uncapped.json")))
        # The arm's checkout did not move, and the worktree is gone.
        self.assertEqual(sh(self.checkout, "rev-parse", "HEAD").strip(), self.arm_head)
        self.assertEqual(sh(self.checkout, "status", "--porcelain").strip(), "")
        self.assertFalse(os.path.exists(prov["worktree"]))
        self.assertNotIn(prov["worktree"], sh(self.checkout, "worktree", "list"))
        self.assertEqual(er.guidance_fingerprint(self.group)["id"], self.guidance)

    def test_the_cap_applies_to_the_answer(self):
        self.assertEqual(rt.run_trial(self.args(cap=300)), 0)
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertLessEqual(er.review_text_chars(answer), 300)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["findings_total"], 3)
        self.assertEqual(prov["findings_kept"] + len(prov["dropped"]), 3)

    def test_a_moved_checkout_is_refused_before_the_review(self):
        self.assertEqual(rt.run_trial(self.args(guidance="000000000000")), 1)
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertIn("not the job's 000000000000", answer["error"])
        self.assertFalse(os.path.exists(os.path.join(self.answer, "reviewer-a", "seen.txt")))

    def test_guidance_edited_during_the_review_voids_the_trial(self):
        os.environ["STUB_EDIT_ARM"] = os.path.join(self.checkout, "REVIEW.md")
        self.assertEqual(rt.run_trial(self.args()), 1)
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertIn("guidance after the review", answer["error"])

    def test_a_review_without_reviewer_dispatches_is_an_error(self):
        write(self.root, "final-review.md", "tiny")
        self.assertEqual(rt.run_trial(self.args()), 1)
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertIn("no usable review", answer["error"])
        self.assertIn("bytes", answer["error"])

    def test_a_reviewer_lost_to_a_rate_limit_makes_the_trial_an_infrastructure_error(self):
        write(self.root, "stream.jsonl", "\n".join(json.dumps(r) for r in subagent_stream(
            [("a1", "code-quality-reviewer", "ok"), ("a2", "ir-correctness-reviewer", "429")])) + "\n")
        os.environ["STUB_STREAM"] = os.path.join(self.root, "stream.jsonl")
        try:
            self.assertEqual(rt.run_trial(self.args()), 1)
        finally:
            os.environ.pop("STUB_STREAM", None)
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertIn("infrastructure: reviewer subagent(s) ir-correctness-reviewer", answer["error"])
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["subagents"]["lost"], ["ir-correctness-reviewer"])

    def test_an_unexpected_exception_still_writes_the_answer(self):
        real = rt.subagent_outcomes
        rt.subagent_outcomes = lambda _path: {}.get("x").get("y")
        try:
            self.assertEqual(rt.run_trial(self.args()), 1)
        finally:
            rt.subagent_outcomes = real
        answer = json.loads(self.read(self.answer, "answer.json"))
        self.assertIn("review_trial internal error: AttributeError", answer["error"])
        self.assertIn("Traceback", json.loads(self.read(self.answer, "reviewer-a.json"))["error"])

    def test_tampered_inputs_are_refused(self):
        write(self.inputs, "change.patch", "diff --git a/x b/x\n")
        self.assertEqual(rt.run_trial(self.args()), 1)
        self.assertIn("does not match the sha256", json.loads(self.read(self.answer, "answer.json"))["error"])

    def revision(self, files):
        """A commit on top of the base that writes `files` ({path: bytes}); returns its sha."""
        wt = os.path.join(self.root, "rev-wt")
        sh(self.checkout, "worktree", "add", "-q", "-b", "revision", wt, self.base)
        for rel, data in files.items():
            with open(os.path.join(wt, rel), "wb") as fh:
                fh.write(data)
        sh(wt, "commit", "-q", "-am", "revision")
        sha = sh(wt, "rev-parse", "HEAD").strip()
        sh(self.checkout, "worktree", "remove", "--force", wt)
        return sha

    def stage(self, patch, revision):
        """Stage `patch` (bytes) and a task.json naming `revision` as the trial's inputs."""
        with open(os.path.join(self.inputs, "change.patch"), "wb") as fh:
            fh.write(patch)
        write(self.inputs, "task.json", json.dumps({
            "task_id": "slang-rev-1", "base_commit": self.base, "revision": revision, "title": "Scope loops",
            "body": "Why.", "diff_sha256": hashlib.sha256(patch).hexdigest()}))

    # The bank's patch of a change to a CRLF file, as the bank's adapter wrote it: no CR bytes.
    LF_PATCH = (b"diff --git a/src/w.cpp b/src/w.cpp\n--- a/src/w.cpp\n+++ b/src/w.cpp\n@@ -1,2 +1,2 @@\n"
                b"-int w = 1;\n+int w = 2;\n int v = 1;\n")

    def test_the_bank_patch_is_staged_when_it_applies(self):
        self.assertEqual(rt.run_trial(self.args()), 0)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["patch_source"], "bank")
        self.assertEqual(prov["staged_diff_sha256"], prov["diff_sha256"])

    def test_a_patch_that_lost_its_cr_bytes_is_replaced_by_the_exact_diff(self):
        rev = self.revision({"src/w.cpp": b"int w = 2;\r\nint v = 1;\r\n"})
        self.stage(self.LF_PATCH, rev)
        self.assertEqual(rt.run_trial(self.args()), 0)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["patch_source"], "git-diff")
        with open(os.path.join(self.answer, "reviewer-a", "pr-diff.seen"), "rb") as fh:
            staged = fh.read()
        self.assertIn(b"-int w = 1;\r\n+int w = 2;\r\n int v = 1;\r\n", staged)
        self.assertEqual(prov["staged_diff_sha256"], hashlib.sha256(staged).hexdigest())
        seen = dict(line.split("=", 1) for line in self.read(self.answer, "reviewer-a", "seen.txt").splitlines())
        self.assertEqual(json.loads(seen["context"])["diff_sha256"], prov["staged_diff_sha256"])
        self.assertEqual(seen["files"].split(), ["src/w.cpp"])

    def test_a_revision_with_another_change_is_refused(self):
        rev = self.revision({"src/w.cpp": b"int w = 3;\r\nint v = 1;\r\n"})
        self.stage(self.LF_PATCH, rev)
        self.assertEqual(rt.run_trial(self.args()), 1)
        self.assertIn("another change", json.loads(self.read(self.answer, "answer.json"))["error"])
        self.assertFalse(os.path.exists(os.path.join(self.answer, "reviewer-a", "seen.txt")))

    def test_a_patch_that_does_not_apply_without_the_revision_is_refused(self):
        self.stage(self.LF_PATCH, "f" * 40)
        self.assertEqual(rt.run_trial(self.args()), 1)
        error = json.loads(self.read(self.answer, "answer.json"))["error"]
        self.assertIn("not in the checkout", error)
        self.assertIn("patch does not apply", error)
        self.assertEqual(json.loads(self.read(self.answer, "reviewer-a.json")).get("patch_source"), None)

    def test_with_clarity_reviewer_c_runs_on_the_same_patch_and_commit_and_its_changed_line_items_follow_a(self):
        self.assertEqual(rt.run_trial(self.args(clarity=True)), 0)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        c_dir = os.path.join(self.answer, "reviewer-c")
        worktree = prov["worktree"]
        self.assertEqual(self.read(c_dir, "args.txt").split("\n")[:6], [
            "--mode", "patch", "--patch", os.path.join(worktree, "tmp", "pr-diff.patch"), "--base", prov["review_base"]])
        seen = dict(line.split("=", 1) for line in self.read(c_dir, "seen.txt").splitlines())
        self.assertEqual(seen["repo_root"], self.checkout)
        self.assertEqual(seen["worktree_root"], self.group)
        self.assertEqual(seen["max_turns"], "500")
        self.assertEqual(seen["base_review_md"], "ARM review protocol")  # the commit with the arm's guidance
        answer = json.loads(self.read(self.answer, "answer.json"))
        uncapped = json.loads(self.read(self.answer, "answer.uncapped.json"))
        for doc in (answer, uncapped):
            self.assertEqual([(f["file"], f["line"], f["stage"]) for f in doc["findings"]], [
                ("source/slang/slang-parser.cpp", 7792, "A"), ("source/slang/slang-lower-to-ir.cpp", 120, "A"),
                ("tests/hlsl/for-scope.slang", 1, "A"), ("src/a.cpp", 1, "C")])
        self.assertTrue(answer["findings"][3]["comment"].startswith("🟣 **Clarity: The new value of `a`"))
        self.assertEqual(prov["clarity"], {"exit": 0, "nested_cost_usd": 4.5, "num_turns": 30, "duration_ms": None,
                                           "is_error": False, "subtype": "success", "items_total": 2,
                                           "items_on_changed_lines": 1, "items_kept": 1})
        self.assertEqual(prov["findings_total"], 4)
        self.assertNotIn(worktree, sh(self.checkout, "worktree", "list"))

    def test_the_cap_applies_to_the_merged_findings(self):
        self.assertEqual(rt.run_trial(self.args(clarity=True, cap=300)), 0)
        self.assertLessEqual(er.review_text_chars(json.loads(self.read(self.answer, "answer.json"))), 300)
        prov = json.loads(self.read(self.answer, "reviewer-a.json"))
        self.assertEqual(prov["clarity"]["items_kept"], 0 if "src/a.cpp:1" in prov["dropped"] else 1)

    def test_a_clarity_run_that_fails_or_writes_no_review_is_an_error(self):
        for env, why in (("STUB_CLARITY_EXIT", "run-clarity.sh exited 1"),
                         ("STUB_CLARITY_NO_FILE", "wrote no clarity-review.md"),
                         ("STUB_CLARITY_NO_BASE", "predates --base")):
            with self.subTest(env=env):
                shutil.rmtree(self.answer, ignore_errors=True)
                os.environ[env] = "1"
                try:
                    self.assertEqual(rt.run_trial(self.args(clarity=True)), 1)
                finally:
                    os.environ.pop(env)
                self.assertIn(why, json.loads(self.read(self.answer, "answer.json"))["error"])
                self.assertIn("exit", json.loads(self.read(self.answer, "reviewer-a.json"))["clarity"])

    def test_start_refuses_a_missing_clarity_runner_at_once(self):
        args = self.args(clarity=True, clarity_runner=os.path.join(self.root, "nowhere"))
        args.command = "start"
        self.assertEqual(rt.start_trial(args), 1)
        self.assertIn("clarity runner skill is not at", json.loads(self.read(self.answer, "answer.json"))["error"])

    def test_start_refuses_wrong_guidance_at_once_and_writes_the_error(self):
        args = self.args(guidance="000000000000")
        args.command = "start"
        self.assertEqual(rt.start_trial(args), 1)
        self.assertIn("error", json.loads(self.read(self.answer, "answer.json")))


if __name__ == "__main__":
    unittest.main()
