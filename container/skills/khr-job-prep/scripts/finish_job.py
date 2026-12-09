"""Finish a khr job: validate the agent's report, re-derive results from Git and evidence, write the outcome.

    python3 finish_job.py --job /workspace/agent/jobs/<job>

The agent's ``report.json`` is checked against ``report.schema.json``. Its prose
(``summary``, each ``assumptions`` item, each ``repositories[].summary`` and
``blockedReason``) may hold only plain sentences, ``- `` lists and inline code,
and must pass the ASD-STE100 checker of the ``khr-ste-writing`` skill (both
through the khrjob adapter); a finding fails the finish with the field, line, rule and fix, and the
agent rewrites the text and runs the finish again. A missing checker fails the
finish too: the check is never skipped. Then, for every prepared worktree, Git
is authoritative:

- a changed repository is one whose ``HEAD`` moved off its pinned base;
- its tree must be clean, its ``HEAD`` must descend from the base, and every new
  commit's author and committer must equal the configured identity.

Test entries are reconciled with the check wrapper's evidence log. A ``checkId``
that is missing or unknown is flagged unverified; evidence the report omits is
added. Nothing is pushed or posted. The would-publish record (topic branch,
Draft MR title, bundle and patch per changed repository, reply text, and the
publish-form ``note.md`` khr-publisher would post) goes to
``result/`` and ``outcome.json``, and the change set is journaled locally so
follow-ups continue it. Both rendered replies are checked again before anything
is written to ``result/``.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from khrjob import (
    CHECK_RESULT_TEXT,
    DRY_RUN_TAIL,
    STE_SHOWN,
    JobError,
    SteCheck,
    append_journal,
    change_set_key,
    commit_message_findings,
    git,
    load_ste_checker,
    note_findings,
    now_iso,
    read_json,
    reject_filters,
    reply_header,
    ste_findings,
    ste_title_findings,
    truncate_title,
    write_json,
)
from khrjob import git_env as khrjob_git_env

RESULTS = set(CHECK_RESULT_TEXT)
SCHEMA = Path(__file__).resolve().parent.parent / "report.schema.json"


def validate_report(report: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(report, dict):
        return ["report is not an object"]
    req = {"summary", "assumptions", "repositories", "tests", "blockedReason"}
    errs += [f"missing {k}" for k in sorted(req - report.keys())]
    errs += [f"unexpected {k}" for k in sorted(report.keys() - req)]
    if not isinstance(report.get("summary"), str):
        errs.append("summary must be a string")
    if not (
        isinstance(report.get("assumptions"), list)
        and all(isinstance(a, str) for a in report["assumptions"])
    ):
        errs.append("assumptions must be a list of strings")
    for i, r in enumerate(report.get("repositories") or []):
        if not isinstance(r, dict) or set(r) != {"path", "summary"}:
            errs.append(f"repositories[{i}] must have exactly path and summary")
    for i, t in enumerate(report.get("tests") or []):
        if not isinstance(t, dict) or set(t) != {
            "command",
            "result",
            "details",
            "checkId",
            "exitCode",
            "failureKind",
        }:
            errs.append(f"tests[{i}] has the wrong fields")
        elif t["result"] not in RESULTS:
            errs.append(
                f"tests[{i}].result {t['result']!r} is not one of {sorted(RESULTS)}"
            )
    if report.get("blockedReason") is not None and not isinstance(
        report.get("blockedReason"), str
    ):
        errs.append("blockedReason must be a string or null")
    return errs


def prose_fields(report: dict[str, Any]) -> list[tuple[str, str]]:
    """Every report field that people read, as (field, text), in report order.

    ``tests[].details`` is not here: it is evidence (often tool output), it
    stays in ``outcome.json`` and it is never rendered into a reply or note.
    ``tests[].command`` is a command, not prose.
    """
    fields = [("summary", report["summary"])]
    fields += [(f"assumptions[{i}]", a) for i, a in enumerate(report["assumptions"])]
    fields += [
        (f"repositories[{i}].summary", r["summary"])
        for i, r in enumerate(report["repositories"])
    ]
    if report.get("blockedReason"):
        fields.append(("blockedReason", report["blockedReason"]))
    return fields


def _ste_refusal(what: str, findings: list[str], advice: str) -> JobError:
    shown = findings[:STE_SHOWN]
    more = len(findings) - len(shown)
    return JobError(
        f"{what} does not follow ASD-STE100 ({len(findings)} finding(s)). {advice}\n"
        + "\n".join(f"- {f}" for f in shown)
        + (f"\n- (+{more} more)" if more else "")
    )


def check_report_prose(check: SteCheck, report: dict[str, Any]) -> None:
    findings = [
        f
        for field, text in prose_fields(report)
        for f in ste_findings(check, field, text)
    ]
    if findings:
        raise _ste_refusal(
            "report.json prose",
            findings,
            "Load /khr-ste-writing, rewrite each named field in report.json, "
            "then run finish_job.py again.",
        )


def _code(text: str) -> str:
    """Generated values (paths, names, commands) as a code span: exempt from STE."""
    value = " ".join(str(text).replace("`", "'").split())
    return "`" + (value or "?") + "`"


def _indent(text: str) -> list[str]:
    """Agent prose as its own paragraph inside a list item.

    The checker strips leading blanks, so the indented text gets the same
    findings as the field check that already passed.
    """
    return [("  " + line) if line.strip() else "" for line in text.strip().split("\n")]


def derive_repository(
    target: dict[str, Any], identity: dict[str, str]
) -> dict[str, Any]:
    wt, base = Path(target["path"]), target["base"]
    head = git(wt, "rev-parse", "HEAD")
    problems = []
    reject_filters(wt)  # status would run them
    if git(
        wt, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=all"
    ):
        problems.append("working tree not clean")
    if (
        subprocess.run(
            ["git", "-C", str(wt), "merge-base", "--is-ancestor", base, head],
            env=khrjob_git_env(),
            check=False,
        ).returncode
        != 0
    ):
        problems.append("HEAD does not descend from the pinned base")
    commits = []
    messages: list[tuple[str, str]] = []  # (sha, full message), checked in finish()
    if head != base:
        for record in git(
            wt,
            "log",
            "--no-show-signature",  # log.showSignature would run gpg.program
            "--encoding=UTF-8",  # i18n.logOutputEncoding would break parsing
            "--format=%x1e%H%x00%an%x00%ae%x00%cn%x00%ce%x00%s%x00%B",
            f"{base}..{head}",
        ).split("\x1e"):
            if not record.strip():
                continue
            sha, an, ae, cn, ce, subject, message = record.split("\0", 6)
            commits.append({"sha": sha, "subject": subject})
            messages.append((sha, message))
            if (an, ae) != (identity["name"], identity["email"]) or (cn, ce) != (
                identity["name"],
                identity["email"],
            ):
                problems.append(
                    f"commit {_code(sha[:12])} identity {_code(f'{an} <{ae}>')} / "
                    f"{_code(f'{cn} <{ce}>')} is not the configured identity"
                )
    return {
        **target,
        "head": head,
        "changed": head != base,
        "commits": commits,
        "messages": messages,
        "problems": problems,
    }


def reconcile_tests(
    job_root: Path, tests: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str]]:
    path = job_root / ".khr-validation" / "checks.jsonl"
    evidence = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                evidence[rec["checkId"]] = rec
    out, incidents, seen = [], [], set()
    for t in tests:
        rec = evidence.get(t.get("checkId") or "")
        if rec is None:
            incidents.append(
                f"unverified test (no matching checkId): {_code(t.get('command', '')[:80])}"
            )
            out.append({**t, "verified": False})
            continue
        seen.add(rec["checkId"])
        out.append(
            {
                **t,
                "command": " ".join(rec["command"]),
                "result": rec["result"],
                "exitCode": rec["exitCode"],
                "failureKind": rec["failureKind"],
                "name": rec["name"],
                "kind": rec["kind"],
                "verified": True,
            }
        )
    for cid, rec in evidence.items():
        if cid not in seen:
            out.append(
                {
                    "command": " ".join(rec["command"]),
                    "result": rec["result"],
                    "details": "recorded by the check wrapper; not in the report",
                    "checkId": cid,
                    "exitCode": rec["exitCode"],
                    "failureKind": rec["failureKind"],
                    "name": rec["name"],
                    "kind": rec["kind"],
                    "verified": True,
                }
            )
    latest: dict[str, dict[str, Any]] = {}
    for t in out:
        latest[t.get("name") or t["command"]] = t
    return list(latest.values()), incidents


def draft_title(summary: str) -> str:
    first = summary.strip().splitlines()[0] if summary.strip() else "khr change"
    # A summary may start with a `- ` list; a title has no list marker.
    first = re.sub(r"^-\s+", "", first)
    first = re.sub(
        r"^\s*((draft|wip)\s*:\s*|\[(draft|wip)\]\s*|khr(bot)?\s*:\s*)+",
        "",
        first,
        flags=re.IGNORECASE,
    )
    # Never cut inside a code span: the publisher checks this exact title.
    return "Draft: " + (truncate_title(first, 200) or "khr change")


def render_reply(
    request: dict[str, Any],
    report: dict[str, Any],
    repos: list[dict[str, Any]],
    tests: list[dict[str, Any]],
    status: str,
    incidents: list[str],
    publish_form: bool = False,
) -> str:
    """The thread reply. ``publish_form`` is the note khr-publisher posts with the MR links.

    The first line is the source bot's (``reply_header``): "khrbot job `<short
    id>` completed." or "... failed before completion:". The publisher appends
    the MR links and the source bot's marker, ``<!-- khrbot:<kind>:<source
    key> -->``. The fixed text is ASD-STE100. Generated values are code spans,
    and agent prose keeps its own lines and paragraphs, so the rendered text has
    the same STE findings as the report fields (none, after
    ``check_report_prose``).
    """
    header = reply_header(request, status)
    lines = [
        header if publish_form else header + DRY_RUN_TAIL,
        "",
        report.get("summary", "").strip(),
        "",
    ]
    changed = [r for r in repos if r["changed"]]
    if changed:
        lines.append("**Changes:**" if publish_form else "**Would publish:**")
        for r in changed:
            # A continued MR keeps its own branch and its draft or ready state.
            cont = r.get("continues")
            what, branch = (
                ("MR", cont["sourceBranch"]) if cont else ("Draft MR", r["topicBranch"])
            )
            lines.append(
                f"- {_code(r['projectPath'])}: {what} from {_code(branch)}, "
                f"{len(r['commits'])} commit(s)."
            )
            if r.get("reportSummary", "").strip():
                lines += ["", *_indent(r["reportSummary"]), ""]
        lines.append("")
    if tests:
        lines.append("**Checks:**")
        lines += [
            f"- {_code(t.get('name') or t['command'][:60])}: {CHECK_RESULT_TEXT[t['result']]}{'' if t.get('verified') else ' (unverified)'}"
            for t in tests
        ]
        lines.append("")
    if report.get("assumptions"):
        lines.append("**Assumptions:**")
        for a in report["assumptions"]:
            # An assumption that already is a `- ` list keeps its own items.
            listed = a.strip().startswith("- ")
            for k, line in enumerate(a.strip().split("\n")):
                if k == 0 and not listed:
                    lines.append(f"- {line}")
                elif listed and line.startswith("- "):
                    lines.append(line)
                else:
                    lines.append(("  " + line) if line.strip() else "")
        lines.append("")
    problems = [p for r in repos for p in r["problems"]] + incidents
    if problems:
        lines.append("**Problems found by the finish step:**")
        lines += [f"- {p}" for p in problems]
    if report.get("blockedReason"):
        lines += ["", "**Blocked:**", "", report["blockedReason"].strip()]
    return "\n".join(lines).strip() + "\n"


def finish(job_root: Path) -> dict[str, Any]:
    request = read_json(job_root / "request.json")
    targets = read_json(job_root / "targets.json")
    report = read_json(job_root / "report.json")
    errors = validate_report(report)
    if errors:
        raise JobError("report.json does not match the schema: " + "; ".join(errors))
    check = load_ste_checker()  # fails closed when the skill is missing
    check_report_prose(check, report)
    identity = targets["identity"]
    repos = [derive_repository(t, identity) for t in targets["repositories"]]
    reported = {r["path"]: r["summary"] for r in report["repositories"]}
    incidents = []
    for r in repos:
        r["reportSummary"] = reported.get(r["path"], "")
        if r["changed"] and r["path"] not in reported:
            incidents.append(
                f"{_code(r['name'])} changed but is missing from the report"
            )
        if not r["changed"] and r["path"] in reported:
            incidents.append(
                f"{_code(r['name'])} is in the report but has no new commits"
            )
    for path in reported:
        if path not in {r["path"] for r in repos}:
            incidents.append(f"report path {_code(path)} is not a job worktree root")
    commit_findings = [
        f
        for r in repos
        for sha, message in r["messages"]
        for f in commit_message_findings(check, sha, message)
    ]
    if commit_findings:
        raise _ste_refusal(
            "a new commit message",
            commit_findings,
            "Load /khr-ste-writing and reword the named commits: `git commit --amend` "
            "for the last one, or `git reset --soft <pinned base>` and commit again. "
            "Then run finish_job.py again.",
        )
    title = draft_title(report["summary"])
    title_findings = ste_title_findings(
        check, "draftTitle", title.removeprefix("Draft: ")
    )
    if title_findings:
        raise _ste_refusal(
            "the Draft MR title (the first line of summary)",
            title_findings,
            "Rewrite the first line of summary, then run finish_job.py again.",
        )
    tests, test_incidents = reconcile_tests(job_root, report["tests"])
    incidents += test_incidents
    problems = any(r["problems"] for r in repos)
    changed = [r for r in repos if r["changed"]]
    if report["blockedReason"] and not changed:
        status = "blocked"
    elif problems:
        status = "rejected"
    elif changed:
        status = "complete" if not incidents else "complete-with-incidents"
    else:
        status = "no-change"
    reply = render_reply(request, report, repos, tests, status, incidents)
    note = render_reply(request, report, repos, tests, status, incidents, True)
    header = reply_header(request, status)
    rendered = note_findings(
        check, "reply.md", reply, False, header=header
    ) + note_findings(check, "note.md", note, True, header=header)
    if rendered:
        raise _ste_refusal(
            "the rendered reply",
            rendered,
            "Find the report field that holds each named line and rewrite it, "
            "then run finish_job.py again. If a line holds only finish-step text, "
            "stop and report the findings in your reply.",
        )
    result_dir = job_root / "result"
    result_dir.mkdir(exist_ok=True)
    if not problems:
        for r in changed:
            # The worktree is on a job-local branch; the bundle names the job's
            # public branch (the cache's ref for it is only ever set here).
            topic_ref = f"refs/heads/{r['topicBranch']}"
            git(r["path"], "update-ref", topic_ref, r["head"])
            git(
                r["path"],
                "bundle",
                "create",
                str(result_dir / f"{r['name']}.bundle"),
                topic_ref,
                f"^{r['base']}",
            )
            (result_dir / f"{r['name']}.patch").write_text(
                git(r["path"], "format-patch", "--stdout", f"{r['base']}..{r['head']}")
                + "\n",
                encoding="utf-8",
            )
    (result_dir / "reply.md").write_text(reply, encoding="utf-8")
    (result_dir / "note.md").write_text(note, encoding="utf-8")
    outcome = {
        "job": job_root.name,
        "finishedAt": now_iso(),
        "status": status,
        "changeSet": change_set_key(request),
        "draftTitle": title,
        "repositories": [
            {
                **{
                    k: r[k]
                    for k in (
                        "name",
                        "projectPath",
                        "path",
                        "targetBranch",
                        "base",
                        "head",
                        "topicBranch",
                        "changed",
                        "commits",
                        "problems",
                    )
                },
                # The existing MR this repository's commits go to (an MR follow-up).
                **({"continues": r["continues"]} if r.get("continues") else {}),
            }
            for r in repos
        ],
        "tests": tests,
        "incidents": incidents,
        "blockedReason": report["blockedReason"],
        "reply": reply,
    }
    write_json(job_root / "outcome.json", outcome)
    if changed and not problems:
        key = change_set_key(request)
        if request["kind"] == "mr":
            owned = [
                e
                for e in _journal_entries(job_root)
                if e.get("wouldBeMr")
                == {"projectId": request["project_id"], "iid": request["iid"]}
            ]
            key = owned[-1]["changeSet"] if owned else key
        append_journal(
            job_root,
            {
                "changeSet": key,
                "job": job_root.name,
                "at": now_iso(),
                # The request's place in time: prepare_job.prior_heads uses only
                # entries of earlier requests.
                "noteId": request.get("note_id"),
                "noteCreatedAt": request.get("note_created_at"),
                "repositories": {
                    r["name"]: {"head": r["head"], "topicBranch": r["topicBranch"]}
                    for r in changed
                },
                "wouldBeMrTitle": outcome["draftTitle"],
            },
        )
    return outcome


def _journal_entries(job_root: Path) -> list[dict[str, Any]]:
    from khrjob import read_journal

    return read_journal(job_root)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--job", required=True)
    args = ap.parse_args(argv)
    try:
        outcome = finish(Path(args.job).resolve())
    except JobError as exc:
        print(f"KHR_FINISH_FAILED: {exc}")
        return 2
    print(
        f"KHR_FINISHED: status={outcome['status']} changed={[r['name'] for r in outcome['repositories'] if r['changed']]}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
