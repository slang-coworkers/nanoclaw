#!/usr/bin/env python3
"""review_trial.py — run one Reviewer A trial inside an evaluation group.

An eval_run.py job with `--pipeline reviewer-a` asks the eval copy to run this script
instead of reviewing the change itself, so the trial measures the production review
pipeline: Reviewer A of /slang-pr-review, the slang-pr-review-runner skill, which runs
`claude --print` on REVIEW.md with the six reviewer agents under .claude/agents.
`--pipeline reviewer-ac` adds `--with-clarity`: after A's guards the trial runs Reviewer C
(run_clarity) and appends C's items on lines the change adds to A's findings (clarity_findings).

  python3 review_trial.py start --inputs <dir> --answer-dir <dir> --expect-guidance <id> --cap-chars <n>

`start` checks the inputs and the guidance, starts `run` (same arguments) through the
runner's detach.sh with `<answer-dir>/reviewer-a` as the run directory, prints that
directory and returns. The caller waits with the runner's wait-run.sh.

`run` does the trial:
  1. Refuse when the group's guidance fingerprint (eval_run.guidance_fingerprint over the
     group directory) is not the job's: the arm's checkout moved or was edited.
  2. Add a detached worktree of the group's slang checkout at the task's base commit,
     under a lock, so the arm's checkout never moves. Copy the arm's guidance
     (eval_run.GUIDANCE_OVERLAY: CLAUDE.md, REVIEW.md, the .claude tree, ...) from the
     checkout onto it, except files the change itself touches, and commit that, so the
     reviewer sees a clean tree whose rules are the arm's, as production sees master.
  3. Stage tmp/pr-diff.patch, tmp/pr-files.txt and tmp/context.json the way REVIEW.md
     Step 1 expects them, for the runner's patch mode, and run the runner's repro.sh with
     REPO_ROOT on the worktree and RUN_DIR on `<answer-dir>/reviewer-a`. The staged patch
     is the bank's change.patch, or, when that does not apply and the task's revision is in
     the checkout, `git diff <base> <revision>` (see staged_patch).
  4. Apply compose-and-run.sh's post-run guards (reviewers dispatched, a review of at
     least 500 bytes, no infrastructure error), check the guidance again, convert
     final-review.md to answer.json ({summary, findings: [{file, line, comment}]}) within
     `--cap-chars` characters of review text, write reviewer-a.json (what ran, on what,
     and the nested CLI's cost from stream.jsonl) and remove the worktree.
answer.json is written last, and on every failure it holds {"error": ...}.

Inputs (`--inputs`, staged read-only by eval_run.stage_inputs): change.patch and
task.json {task_id, base_commit, revision, diff_sha256, title, body}. Nothing in them
comes from the task's metadata or tests.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_run  # the guidance set and its fingerprint are defined there, once

DEFAULT_GROUP_DIR = "/workspace/agent"
DEFAULT_CHECKOUT = "slang"
DEFAULT_RUNNER = os.path.join(eval_run.EVAL_SKILLS_DIR, "slang-pr-review-runner")
RUN_SUBDIR = "reviewer-a"
DEFAULT_CLARITY_RUNNER = os.path.join(eval_run.EVAL_SKILLS_DIR, "slang-clarity-review-runner")
CLARITY_SUBDIR = "reviewer-c"
CLARITY_SCRIPT = "scripts/run-clarity.sh"
LOCK_NAME = "eval-review-trial.lock"
# compose-and-run.sh's guards, which repro.sh alone does not apply.
MIN_REVIEW_BYTES = 500
INFRA_ERROR_RE = re.compile(r"API Error|socket|rate.?limit", re.IGNORECASE)
DISPATCH_RE = re.compile(r'"name": "(Task|Agent|task)"')
DIFF_PATHS_RE = re.compile(r"^diff --git a/(\S+) b/(\S+)$", re.MULTILINE)


class TrialError(Exception):
    """A trial that cannot produce a review; the message goes into answer.json."""


# --------------------------------------------------------------------------- review text


def split_blocks(text: str) -> list[str]:
    """`text` as paragraphs: runs of lines split at blank lines, a fenced code block kept whole."""
    blocks, cur, fence = [], [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        if not line.strip() and not fence:
            if cur:
                blocks.append("\n".join(cur).strip())
                cur = []
            continue
        cur.append(line)
    if cur:
        blocks.append("\n".join(cur).strip())
    return [b for b in blocks if b]


FINDING_HEAD_RE = re.compile(r"^(?:(#{2,6})\s+|\*\*)[^`\n]*`([^`\s]+?):(\d+)(?:[-–:]\d+)?`")
TABLE_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*`([^`\s]+?):(\d+)(?:[-–:]\d+)?`\s*\|\s*(.+?)\s*\|\s*$")


def parse_final_review(text: str) -> tuple[str, list[dict]]:
    """The summary and the findings of a Reviewer A final-review.md.

    REVIEW.md's body format leads with a `**Verdict**: ...` line and a short technical
    summary, and the runner's trailer asks for every inline comment under a `file:line`
    header. Consider this review:

        **Verdict**: 🔴 Has issues — 1 bug(s)

        The change scopes for-loop variables; the IR lowering misses one case.
        ...
        ### `source/slang/slang-parser.cpp:7792`

        🔴 **Bug**: Scope pushed twice

        The scope is pushed in ...

    The summary is the verdict line and the paragraph after it; each header that names
    `path:line` in backticks starts a finding whose comment is the text up to the next such
    header or the next heading at its level or above. A review with no such headers falls
    back to the rows of its Findings table."""
    lines = text.splitlines()
    summary = ""
    for i, line in enumerate(lines):
        if "**Verdict**" in line:
            para = []
            for nxt in lines[i + 1:]:
                if not nxt.strip():
                    if para:
                        break
                    continue
                if nxt.lstrip().startswith(("<details", "#", "|", "---")):
                    break
                para.append(nxt.strip())
            summary = line.strip() + ("\n\n" + " ".join(para) if para else "")
            break
    findings: list[dict] = []
    cur: dict | None = None
    level = 0
    for line in lines:
        m = FINDING_HEAD_RE.match(line)
        heading = re.match(r"^(#{1,6})\s", line)
        if m:
            if cur:
                findings.append(cur)
            level = len(m.group(1)) if m.group(1) else 7
            cur = {"file": m.group(2), "line": int(m.group(3)), "body": []}
            continue
        if cur is not None and heading and len(heading.group(1)) <= level:
            findings.append(cur)
            cur = None
            continue
        if cur is not None:
            cur["body"].append(line)
    if cur:
        findings.append(cur)
    out = []
    for f in findings:
        body = "\n".join(f["body"]).strip()
        body = re.sub(r"\n-{3,}\s*$", "", body).strip()
        if body:
            out.append({"file": f["file"], "line": f["line"], "comment": body})
    if not out:
        for line in lines:
            m = TABLE_ROW_RE.match(line.strip())
            if m and not set(m.group(1)) <= set("-: "):
                out.append({"file": m.group(2), "line": int(m.group(3)), "comment": f"{m.group(1)}: {m.group(4)}"})
    if not summary:
        blocks = split_blocks(text)
        summary = blocks[0] if blocks else ""
    return summary, out


def shorten(text: str, limit: int) -> str:
    """`text` cut to at most `limit` characters, at the last sentence end that fits when there is one."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind(".\n"))
    return cut[:end + 1] if end > limit // 3 else cut[:max(0, limit - 1)].rstrip() + "…"


def fit_review(summary: str, findings: list[dict], cap: int) -> tuple[dict, list[dict]]:
    """The answer.json for a review, within `cap` characters of review text (the summary
    plus every comment, eval_run.review_text_chars), and the findings that did not fit.

    The summary keeps at most a quarter of the cap. Then every finding gets its first
    paragraph (its severity and title) in review order while that fits, and the findings
    that got one are extended paragraph by paragraph, one round per paragraph, while the
    next one fits. A review is cut, never rewritten: production's review-length gate
    refuses an over-long review, and Reviewer A does not know the cap."""
    if cap <= 0:
        return {"summary": summary, "findings": findings}, []
    summary = shorten(summary, cap // 4)
    room = cap - len(summary)
    kept, dropped = [], []
    for f in findings:
        blocks = split_blocks(f["comment"]) or [f["comment"]]
        if len(blocks[0]) <= room:
            kept.append({"f": f, "blocks": blocks, "n": 1})
            room -= len(blocks[0])
        else:
            dropped.append(f)
    depth = max((len(k["blocks"]) for k in kept), default=0)
    for k_round in range(1, depth):
        for k in kept:
            if k["n"] == k_round and k_round < len(k["blocks"]) and len(k["blocks"][k_round]) + 2 <= room:
                room -= len(k["blocks"][k_round]) + 2
                k["n"] += 1
    out = [{**k["f"], "comment": "\n\n".join(k["blocks"][:k["n"]])} for k in kept]
    return {"summary": summary, "findings": out}, dropped


# The candidate file format of the slang-review-* clarity skills, read the way their
# slang-review-post-github script reads it; it posts only these statuses.
CLARITY_HEAD_RE = re.compile(r"^###\s+([A-Z]+[0-9]+):\s+(.+?)\s*$")
CLARITY_FIELD_RE = re.compile(r"^-\s+(Status|Location):\s*(.*?)\s*$", re.MULTILINE)
CLARITY_LOCATION_RE = re.compile(r"^`?(.+?):([0-9]+)(?:-([0-9]+))?`?$")
CLARITY_POSTABLE = {"Keep", "Revise", "Needs judgment call", "Needs human judgment"}
HUNK_RE = re.compile(r"^@@ -[0-9,]+ \+([0-9]+)")


def parse_clarity_review(text: str) -> list[dict]:
    """The candidates of a Reviewer C clarity-review.md, in file order, each as {id, title,
    status, location, comment, dropped}. A candidate is a `### C001: <title>` section with
    `- Status: Keep` and `- Location: `path:line`` fields and a `Proposed comment:` blockquote;
    a candidate under `## Dropped` is dropped whatever its status. Code blocks (a candidate's
    Context) are ignored, and a file wrapped whole in one ```markdown fence is read inside it."""
    wrap = re.search(r"^(`{3,})(?:markdown|md)[ \t]*\n(.*)\n\1[ \t]*\s*\Z", text, re.DOTALL | re.MULTILINE)
    first = re.search(r"^###\s+[A-Z]+[0-9]+:", text, re.MULTILINE)
    if wrap and first and wrap.start() < first.start():
        text = wrap.group(2)
    text = re.sub(r"^\s*```.*?^\s*```[^\n]*$", "", text, flags=re.DOTALL | re.MULTILINE)
    items, dropped = [], False
    for part in re.split(r"^(?=#{1,3}\s)", text, flags=re.MULTILINE):
        head = CLARITY_HEAD_RE.match(part.split("\n", 1)[0])
        if not head:
            dropped = dropped if part.startswith("###") else part.lstrip("#").strip().lower().startswith("dropped")
            continue
        fields = dict(CLARITY_FIELD_RE.findall(part.split("Proposed comment:")[0]))
        quote = re.search(r"^Proposed comment:\s*?\n\s*((?:^>.*\n?)+)", part, re.MULTILINE)
        items.append({"id": head.group(1), "title": head.group(2), "status": fields.get("Status", ""),
                      "location": fields.get("Location", ""), "dropped": dropped,
                      "comment": re.sub(r"^> ?", "", quote.group(1), flags=re.MULTILINE).strip() if quote else ""})
    return items


def added_lines(patch: str) -> dict[str, set[int]]:
    """The new-side line numbers a git diff adds, by each file's new path. Only the `+++` line
    right after a `diff --git` line names a file, so an added line reading `+++ x` is a line."""
    out: dict[str, set[int]] = {}
    path, new, header = None, 0, False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            header = True
        elif header and line.startswith("+++ "):
            path, header = (line[6:].rstrip("\r") if line.startswith("+++ b/") else None), False
        elif not header and (m := HUNK_RE.match(line)):
            new = int(m.group(1))
        elif not header and line.startswith("+"):
            out.setdefault(path, set()).add(new)
            new += 1
        elif not header and line[:1] in (" ", ""):
            new += 1
    return out


def clarity_findings(text: str, patch: str) -> tuple[list[dict], list[dict]]:
    """Reviewer C's candidates, and the findings production posts from them: each candidate with a
    CLARITY_POSTABLE status, outside `## Dropped`, with a proposed comment and a location covering a
    line `patch` adds, on the first such line and opening with its title, as the workflow's do."""
    added = added_lines(patch)
    items, out = parse_clarity_review(text), []
    for c in items:
        loc = CLARITY_LOCATION_RE.match(c["location"])
        if not loc or c["status"] not in CLARITY_POSTABLE or c["dropped"] or not c["comment"]:
            continue
        path, first = loc.group(1), int(loc.group(2))
        hit = [n for n in range(first, int(loc.group(3) or first) + 1) if n in added.get(path, ())]
        if hit:
            out.append({"file": path, "line": hit[0], "comment": f"🟣 **Clarity: {c['title']}**\n\n{c['comment']}"})
    return items, out


def nested_run_stats(stream_path: str) -> dict:
    """The nested CLI's cost, turns and duration from the last `result` record of its stream.jsonl."""
    stats: dict = {}
    try:
        with open(stream_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.startswith("{") or '"result"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("type") == "result":
                    stats = {"nested_cost_usd": rec.get("total_cost_usd"), "num_turns": rec.get("num_turns"),
                             "duration_ms": rec.get("duration_ms"), "is_error": rec.get("is_error"),
                             "subtype": rec.get("subtype")}
    except OSError:
        pass
    return stats


def subagent_outcomes(stream_path: str) -> dict:
    """Which reviewer subagents the nested CLI's main thread started, which of them ended on an
    infrastructure error (a 429 or another API error), and which reviewer types never finished.

    The CLI retries its own API calls, but a subagent whose call is rate limited ends with an
    error tool result, and Reviewer A re-dispatches it only when the model chooses to. A review
    that lost a reviewer type measures the rate limit, not the guidance, so `lost` names each
    type with an infrastructure error and no successful dispatch."""
    started: dict[str, str] = {}
    results: dict[str, tuple[bool, str]] = {}
    try:
        with open(stream_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(rec, dict) or rec.get("parent_tool_use_id") \
                        or rec.get("type") not in ("assistant", "user"):
                    continue
                message = rec.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, list):
                    continue
                for c in content:
                    if not isinstance(c, dict):
                        continue
                    if rec.get("type") == "assistant" and c.get("type") == "tool_use" \
                            and c.get("name") in ("Agent", "Task"):
                        started[c.get("id")] = (c.get("input") or {}).get("subagent_type") or "general-purpose"
                    elif rec.get("type") == "user" and c.get("type") == "tool_result":
                        body = c.get("content")
                        results[c.get("tool_use_id")] = (bool(c.get("is_error")),
                                                         body if isinstance(body, str) else json.dumps(body))
    except OSError:
        return {}
    infra = [kind for tid, kind in started.items()
             if tid in results and results[tid][0] and INFRA_ERROR_RE.search(results[tid][1])]
    finished = {kind for tid, kind in started.items() if tid in results and not results[tid][0]}
    return {"dispatched": len(started), "infra_errors": infra,
            "lost": sorted({kind for kind in infra if kind not in finished})}


# --------------------------------------------------------------------------- git


def git(cwd: str, *args: str, check: bool = True, timeout: int = 1800) -> str:
    r = subprocess.run(["git", "-c", "gc.auto=0", "-C", cwd, *args], capture_output=True, text=True,
                       timeout=timeout, check=False)
    if check and r.returncode != 0:
        raise TrialError(f"git {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[:400]}")
    return r.stdout


class CheckoutLock:
    """An exclusive flock in the checkout's .git directory, held while trials of other
    sessions in the same group add or remove worktrees of that checkout."""

    def __init__(self, checkout: str):
        self.path = os.path.join(checkout, ".git", LOCK_NAME)
        self.fh = None

    def __enter__(self):
        self.fh = open(self.path, "a")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def touched_paths(patch: str) -> list[str]:
    """Every path the patch changes, both sides of a rename, in diff order."""
    out: list[str] = []
    for a, b in DIFF_PATHS_RE.findall(patch):
        for p in (a, b):
            if p not in out:
                out.append(p)
    return out


def git_bytes(cwd: str, *args: str, stdin: bytes | None = None) -> bytes:
    """`git` output as bytes. Text mode would turn CRLF into LF, and a patch read that way
    no longer applies to a file with CRLF line endings."""
    r = subprocess.run(["git", "-c", "gc.auto=0", "-C", cwd, *args], input=stdin, capture_output=True,
                       timeout=600, check=False)
    if r.returncode != 0:
        raise TrialError(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace').strip()[:400]}")
    return r.stdout


def patch_id_without_cr(cwd: str, patch: bytes) -> str:
    """git's identity of the change `patch` makes, with every CR byte removed first:
    `git patch-id --verbatim`, which ignores index lines and hunk line numbers but no
    other whitespace."""
    out = git_bytes(cwd, "patch-id", "--verbatim", stdin=patch.replace(b"\r", b"")).split()
    return out[0].decode() if out else ""


def staged_patch(worktree: str, patch_file: str, doc: dict) -> str:
    """Make `patch_file` (a copy of the bank's change.patch) apply to the worktree, and
    return where its bytes came from: "bank", or "git-diff".

    The bank builds change.patch from the diff GitHub serves, and banks built before
    slang-eval-tasks#14 lost the CR bytes of every line on the way. Consider a change to
    tools/slang-unit-test/unit-test-ir-blob.cpp, a file with CRLF line endings: GitHub's diff
    ends its lines with CR LF, the bank's with LF only, and `git apply --check` fails at the
    base commit. When the task's revision commit is in the
    checkout, `git diff <base> <revision>` is the exact change. It replaces the bank's patch
    only if the two are the same change once CR bytes are removed (patch_id_without_cr); any
    other difference fails the trial, as a patch that does not apply always did."""
    r = subprocess.run(["git", "-C", worktree, "apply", "--check", patch_file], capture_output=True, text=True,
                       check=False)
    if r.returncode == 0:
        return "bank"
    why = (r.stderr or r.stdout).strip()[:400]
    base, revision = doc["base_commit"], doc.get("revision")
    if not revision or subprocess.run(["git", "-C", worktree, "cat-file", "-e", revision + "^{commit}"],
                                      capture_output=True, check=False).returncode != 0:
        raise TrialError(f"change.patch does not apply at {base} and the task's revision "
                         f"{revision or '(none)'} is not in the checkout: {why}")
    with open(patch_file, "rb") as fh:
        bank = fh.read()
    exact = git_bytes(worktree, "-c", "diff.renames=true", "diff", "--no-color", "--no-ext-diff", "--no-textconv",
                      base, revision)
    if patch_id_without_cr(worktree, exact) != patch_id_without_cr(worktree, bank):
        raise TrialError(f"change.patch does not apply at {base}, and `git diff {base[:12]} {revision[:12]}` is "
                         f"another change, not the same one with its CR bytes: {why}")
    with open(patch_file, "wb") as fh:
        fh.write(exact)
    git(worktree, "apply", "--check", patch_file)
    return "git-diff"


def overlay_guidance(checkout: str, worktree: str, touched: set[str]) -> dict:
    """Make the worktree's guidance the checkout's: copy every eval_run.GUIDANCE_OVERLAY file
    of the checkout over the worktree's and delete the worktree's files under an overlaid
    directory that the checkout does not have, leaving the files the change touches as the
    base has them (the diff applies to those). Returns what was copied, deleted and kept."""
    arm = eval_run.guidance_paths(checkout, eval_run.GUIDANCE_OVERLAY)
    base = eval_run.guidance_paths(worktree, eval_run.GUIDANCE_OVERLAY)
    copied, deleted, kept = {}, [], sorted(set(arm) & touched)
    for rel in arm:
        if rel in touched:
            continue
        src, dst = os.path.join(checkout, rel), os.path.join(worktree, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        with open(src, "rb") as fh:
            copied[rel] = hashlib.sha256(fh.read()).hexdigest()[:16]
    for rel in sorted(set(base) - set(arm) - touched):
        os.remove(os.path.join(worktree, rel))
        deleted.append(rel)
    return {"copied": copied, "deleted": deleted, "kept_as_base": kept}


# --------------------------------------------------------------------------- trial


def read_inputs(inputs: str) -> tuple[dict, str]:
    try:
        with open(os.path.join(inputs, "task.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        with open(os.path.join(inputs, "change.patch"), "rb") as fh:
            raw = fh.read()
    except (OSError, ValueError) as exc:
        raise TrialError(f"the staged inputs in {inputs} are not readable: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != doc.get("diff_sha256"):
        raise TrialError(f"{inputs}/change.patch does not match the sha256 in task.json")
    if not doc.get("base_commit"):
        raise TrialError(f"{inputs}/task.json names no base commit")
    return doc, raw.decode("utf-8", errors="replace")


def check_guidance(group_dir: str, expect: str, when: str) -> dict:
    now = eval_run.guidance_fingerprint(group_dir)
    if now["id"] != expect:
        raise TrialError(f"guidance {when} is {now['id']}, not the job's {expect}: the arm's checkout moved or "
                         f"was edited; this trial does not measure the arm")
    return now


def runner_identity(runner: str) -> dict:
    """The runner skill a trial ran: its repro.sh hash and the github-ref / tree stamps of its SKILL.md."""
    out: dict = {"path": os.path.realpath(runner)}
    try:
        with open(os.path.join(runner, "scripts", "repro.sh"), "rb") as fh:
            out["repro_sha256"] = hashlib.sha256(fh.read()).hexdigest()[:16]
        with open(os.path.join(runner, "SKILL.md"), encoding="utf-8") as fh:
            head = fh.read(4000)
        for key in ("github-ref", "github-tree-sha"):
            m = re.search(rf"{key}:\s*(\S+)", head)
            out[key] = m.group(1) if m else None
    except OSError as exc:
        raise TrialError(f"the review runner skill is not at {runner}: {exc}") from exc
    return out


def write_json_atomic(path: str, doc) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def review_guards(run_dir: str) -> list[str]:
    """compose-and-run.sh's post-run guards: why the run produced no usable review, if it did not."""
    fails = []
    try:
        with open(os.path.join(run_dir, "tool-uses.jsonl"), encoding="utf-8", errors="replace") as fh:
            dispatches = len(DISPATCH_RE.findall(fh.read()))
    except OSError:
        dispatches = 0
    if dispatches == 0:
        fails.append("zero Task/Agent subagent dispatches: no reviewers ran")
    try:
        with open(os.path.join(run_dir, "final-review.md"), encoding="utf-8", errors="replace") as fh:
            review = fh.read()
    except OSError:
        review = ""
    if len(review.encode()) < MIN_REVIEW_BYTES:
        fails.append(f"final review is {len(review.encode())} bytes (<{MIN_REVIEW_BYTES}): no substantive review")
    if INFRA_ERROR_RE.search(review):
        fails.append("final review looks like an infrastructure error, not a review")
    return fails


def run_clarity(args: argparse.Namespace, patch_file: str, base: str, a_env: dict, prov: dict) -> str:
    """Run Reviewer C in the foreground on the staged patch over `base` (the commit with the arm's
    guidance, which the trial's worktree keeps reachable) with Reviewer A's limits from `a_env`, and
    return its clarity-review.md. prov["clarity"] gets C's exit code and its cost, which an OpenCode
    stream does not carry. A run that fails or writes no review is a TrialError."""
    run_dir = Path(args.answer_dir).resolve() / CLARITY_SUBDIR
    run_dir.mkdir(parents=True, exist_ok=True)
    limits = {f"CLARITY_{k}": a_env[k] for k in ("MAX_BUDGET_USD", "MAX_TURNS", "MODEL")}
    env = dict(os.environ, REPO_ROOT=os.path.join(args.group_dir, args.checkout), CLARITY_RUN_DIR=str(run_dir),
               CLARITY_WORKTREE_ROOT=args.group_dir, **limits)
    rc = subprocess.run(["bash", os.path.join(args.clarity_runner, CLARITY_SCRIPT), "--mode", "patch",
                         "--patch", patch_file, "--base", base], cwd=args.group_dir, env=env, check=False).returncode
    prov["clarity"] = {"exit": rc, **nested_run_stats(str(run_dir / "stream.jsonl"))}
    review, prompt = run_dir / "clarity-review.md", run_dir / "prompt.txt"
    if rc != 0 or not review.is_file():
        raise TrialError(f"Reviewer C produced no usable review: run-clarity.sh exited {rc}"
                         + ("" if review.is_file() else " and wrote no clarity-review.md"))
    # A run-clarity.sh without patch-mode --base reviews on origin/master; its prompt never names the base.
    if not prompt.is_file() or f"on top of {base};" not in prompt.read_text(encoding="utf-8", errors="replace"):
        raise TrialError(f"run-clarity.sh did not review on --base {base[:12]}: the clarity runner predates --base")
    return review.read_text(encoding="utf-8", errors="replace")


def run_trial(args: argparse.Namespace) -> int:
    answer_dir = os.path.abspath(args.answer_dir)
    run_dir = os.path.join(answer_dir, RUN_SUBDIR)
    checkout = os.path.join(args.group_dir, args.checkout)
    task_tag = "-".join(answer_dir.rstrip("/").split("/")[-2:])
    worktree = os.path.join(args.group_dir, f"wt-{task_tag}-a")
    prov: dict = {"started_at": eval_run.iso(time.time()), "inputs": args.inputs, "worktree": worktree,
                  "run_dir": run_dir, "cap_chars": args.cap_chars}
    answer: dict
    try:
        doc, patch = read_inputs(args.inputs)
        prov.update(task_id=doc.get("task_id"), base_commit=doc["base_commit"], diff_sha256=doc["diff_sha256"])
        prov["guidance_before"] = check_guidance(args.group_dir, args.expect_guidance, "at the start")
        prov["runner"] = runner_identity(args.runner)
        touched = touched_paths(patch)
        if not touched:
            raise TrialError("the staged change.patch names no file")
        with CheckoutLock(checkout):
            if os.path.exists(worktree):
                git(checkout, "worktree", "remove", "--force", worktree, check=False)
                shutil.rmtree(worktree, ignore_errors=True)
            git(checkout, "worktree", "prune")
            if subprocess.run(["git", "-C", checkout, "cat-file", "-e", doc["base_commit"] + "^{commit}"],
                              capture_output=True, check=False).returncode != 0:
                git(checkout, "fetch", "--no-tags", "origin", doc["base_commit"])
            git(checkout, "worktree", "add", "--detach", worktree, doc["base_commit"])
        prov["overlay"] = overlay_guidance(checkout, worktree, set(touched))
        changed = list(prov["overlay"]["copied"]) + prov["overlay"]["deleted"]
        if changed:
            git(worktree, "add", "-A", "-f", "--", *changed)
        if subprocess.run(["git", "-C", worktree, "diff", "--cached", "--quiet"], check=False).returncode != 0:
            git(worktree, "-c", "user.name=eval", "-c", "user.email=eval@nanoclaw", "commit", "-q", "-m",
                "Guidance of the evaluation arm")
        head = git(worktree, "rev-parse", "HEAD").strip()
        prov["review_base"] = head
        tmp = os.path.join(worktree, "tmp")
        os.makedirs(tmp, exist_ok=True)
        patch_file = os.path.join(tmp, "pr-diff.patch")
        with open(os.path.join(args.inputs, "change.patch"), "rb") as src, open(patch_file, "wb") as dst:
            dst.write(src.read())
        prov["patch_source"] = staged_patch(worktree, patch_file, doc)
        with open(patch_file, "rb") as fh:
            staged_sha256 = hashlib.sha256(fh.read()).hexdigest()
        prov["staged_diff_sha256"] = staged_sha256
        with open(os.path.join(tmp, "pr-files.txt"), "w", encoding="utf-8") as fh:
            fh.write("".join(f"{b}\n" for _a, b in DIFF_PATHS_RE.findall(patch)))
        # REVIEW.md defines diff_sha256 as the sha256 of tmp/pr-diff.patch.
        write_json_atomic(os.path.join(tmp, "context.json"), {
            "repo": "(local-patch)", "pr": "(patch:pr-diff.patch)", "base_sha": head, "head_sha": "(local patch)",
            "diff_sha256": staged_sha256, "title": doc.get("title") or "", "body": doc.get("body") or ""})
        os.makedirs(run_dir, exist_ok=True)
        env = dict(os.environ, MODE="patch", PATCH_FILE=patch_file, REPO_ROOT=worktree, RUN_DIR=run_dir,
                   HERE=os.path.join(args.runner, "scripts"), SKILL_DIR=args.runner,
                   MAX_BUDGET_USD=os.environ.get("REPRO_PR_MAX_BUDGET_USD", "30"),
                   MAX_TURNS=os.environ.get("REPRO_PR_MAX_TURNS", "500"),
                   MODEL=os.environ.get("REPRO_PR_MODEL") or os.environ.get("ANTHROPIC_DEFAULT_OPUS_MODEL") or "opus")
        rc = subprocess.run(["bash", os.path.join(args.runner, "scripts", "repro.sh")], cwd=worktree, env=env,
                            check=False).returncode
        prov["repro_exit"] = rc
        prov.update(nested_run_stats(os.path.join(run_dir, "stream.jsonl")))
        prov["subagents"] = subagent_outcomes(os.path.join(run_dir, "stream.jsonl"))
        fails = review_guards(run_dir)
        if prov["subagents"].get("lost"):
            fails.append("infrastructure: reviewer subagent(s) " + ", ".join(prov["subagents"]["lost"])
                         + " ended on an API error and were not re-run; retry the trial")
        if fails:
            raise TrialError("Reviewer A produced no usable review: " + "; ".join(fails))
        clarity: list[dict] = []
        if args.with_clarity:
            staged = Path(patch_file).read_text(encoding="utf-8", errors="replace")
            items, clarity = clarity_findings(run_clarity(args, patch_file, head, env, prov), staged)
            prov["clarity"].update(items_total=len(items), items_on_changed_lines=len(clarity))
        prov["guidance_after"] = check_guidance(args.group_dir, args.expect_guidance, "after the review")
        with open(os.path.join(run_dir, "final-review.md"), encoding="utf-8", errors="replace") as fh:
            summary, findings = parse_final_review(fh.read())
        if not summary and not findings:
            raise TrialError("final-review.md has neither a summary nor a finding")
        # `stage` names the reviewer of each finding; the bank's scorer reads only file, line and comment.
        findings = [{**f, "stage": "A"} for f in findings] + [{**f, "stage": "C"} for f in clarity]
        write_json_atomic(os.path.join(answer_dir, "answer.uncapped.json"),
                          {"summary": summary, "findings": findings})
        answer, dropped = fit_review(summary, findings, args.cap_chars)
        if args.with_clarity:
            prov["clarity"]["items_kept"] = sum(f["stage"] == "C" for f in answer["findings"])
        prov.update(findings_total=len(findings), findings_kept=len(answer["findings"]),
                    dropped=[f"{f['file']}:{f['line']}" for f in dropped],
                    review_chars=eval_run.review_text_chars(answer),
                    review_chars_uncapped=eval_run.review_text_chars({"summary": summary, "findings": findings}))
    except (TrialError, OSError, subprocess.SubprocessError) as exc:
        answer = {"error": str(exc)[:1000]}
        prov["error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - the runner waits for answer.json, so every failure writes one
        answer = {"error": f"review_trial internal error: {type(exc).__name__}: {exc}"[:1000]}
        prov["error"] = traceback.format_exc()
    finally:
        if os.path.isdir(worktree) and os.path.isdir(checkout):
            try:
                with CheckoutLock(checkout):
                    git(checkout, "worktree", "remove", "--force", worktree, check=False)
            except OSError:
                pass
            shutil.rmtree(worktree, ignore_errors=True)
    prov["finished_at"] = eval_run.iso(time.time())
    os.makedirs(answer_dir, exist_ok=True)
    write_json_atomic(os.path.join(answer_dir, eval_run.REVIEWER_A_PROVENANCE), prov)
    write_json_atomic(os.path.join(answer_dir, "answer.json"), answer)
    print(f"review_trial: wrote {os.path.join(answer_dir, 'answer.json')}"
          + (f" (error: {answer['error'][:200]})" if "error" in answer else
             f" ({len(answer['findings'])} finding(s), {eval_run.review_text_chars(answer)} characters)"))
    return 1 if "error" in answer else 0


def start_trial(args: argparse.Namespace) -> int:
    """Check what can be checked at once, then start `run` detached and print its run directory."""
    answer_dir = os.path.abspath(args.answer_dir)
    run_dir = os.path.join(answer_dir, RUN_SUBDIR)
    if os.path.isfile(os.path.join(run_dir, "pid")) and not os.path.isfile(os.path.join(run_dir, "exit-status")):
        print(run_dir)  # already started: a second start waits on the same run
        return 0
    if os.path.isfile(os.path.join(answer_dir, "answer.json")):
        print(f"{answer_dir}/answer.json already exists; this trial has run", file=sys.stderr)
        return 1
    try:
        read_inputs(args.inputs)
        check_guidance(args.group_dir, args.expect_guidance, "at the start")
        runner_identity(args.runner)
        if args.with_clarity and not os.path.isfile(os.path.join(args.clarity_runner, CLARITY_SCRIPT)):
            raise TrialError(f"the clarity runner skill is not at {args.clarity_runner}: no {CLARITY_SCRIPT}")
    except TrialError as exc:
        os.makedirs(answer_dir, exist_ok=True)
        write_json_atomic(os.path.join(answer_dir, "answer.json"), {"error": str(exc)[:1000]})
        print(f"review_trial: {exc}", file=sys.stderr)
        return 1
    cmd = ["bash", os.path.join(args.runner, "scripts", "detach.sh"), run_dir, "--", sys.executable,
           os.path.abspath(__file__), "run", "--inputs", args.inputs, "--answer-dir", answer_dir,
           "--expect-guidance", args.expect_guidance, "--cap-chars", str(args.cap_chars),
           "--group-dir", args.group_dir, "--checkout", args.checkout, "--runner", args.runner]
    if args.with_clarity:
        cmd += ["--with-clarity", "--clarity-runner", args.clarity_runner]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        print(f"review_trial: detach.sh failed: {(r.stderr or r.stdout).strip()}", file=sys.stderr)
        return 1
    print(run_dir)
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["start", "run"])
    p.add_argument("--inputs", required=True, help="the staged task inputs (change.patch, task.json)")
    p.add_argument("--answer-dir", required=True, help="the trial's answer directory (answer.json goes here)")
    p.add_argument("--expect-guidance", required=True, help="the job's guidance fingerprint id")
    p.add_argument("--cap-chars", type=int, default=0, help="characters of review text answer.json may hold (0 = all)")
    p.add_argument("--group-dir", default=DEFAULT_GROUP_DIR)
    p.add_argument("--checkout", default=DEFAULT_CHECKOUT, help="the arm's slang checkout, inside --group-dir")
    p.add_argument("--runner", default=DEFAULT_RUNNER, help="the slang-pr-review-runner skill directory")
    p.add_argument("--with-clarity", action="store_true", help="also run Reviewer C and add its items on changed lines")
    p.add_argument("--clarity-runner", default=DEFAULT_CLARITY_RUNNER,
                   help="the slang-clarity-review-runner skill directory")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    return start_trial(args) if args.command == "start" else run_trial(args)


if __name__ == "__main__":
    sys.exit(main())
