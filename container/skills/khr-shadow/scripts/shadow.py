"""khr shadow comparison: our watch-only results against the source bot's, on substance.

    python3 -I shadow.py --config <config> collect [--refresh]
    python3 -I shadow.py --config <config> compare [--no-judge]
    python3 -I shadow.py --config <config> report
    python3 -I shadow.py --config <config> run [--refresh] [--no-judge]
    python3 -I shadow.py --config <config> status

A host-side operator tool. It writes nothing to GitLab or anywhere else
external: GitLab is read with GET only, through khr-intake's ``ReadOnlyGitLab``
and the install's credential gateway. It holds no token. Exit codes: 0
success, 1 a GitLab failure (the rest of the run still completes), 2 a refusal
(config, state, lock). See SKILL.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge as judge_mod
from compare import DEFAULT_THRESHOLDS, decide, side_files
from diffnorm import render
from ericside import (
    discover_threads,
    fetch_mr_changes,
    read_thread_markers,
    summarize_replies,
)
from khrread import (
    BudgetExceeded,
    GitLabError,
    ReadOnlyError,
    ReadOnlyGitLab,
)
from ourside import scan_intake, scan_jobs, thread_of
from shadow_state import StateError, Store, fingerprint

REPORT_SCHEMA = "khr-shadow-report/1"
FINAL_STATUSES = frozenset(
    {"match", "mismatch", "codex-judged-same", "codex-judged-different"}
)
STATUSES = (
    "match",
    "mismatch",
    "codex-judged-same",
    "codex-judged-different",
    "undecided",
    "eric-pending",
    "ours-pending",
    "eric-only",
    "ours-only",
    "uncompared",
)


class ConfigError(ValueError):
    pass


# --- config --------------------------------------------------------------------


def repo_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


def _outside(path: Path, what: str, root: Path | None) -> None:
    if root is not None and path.resolve().is_relative_to(root.resolve()):
        raise ConfigError(f"{what} must be outside the repository checkout")


KEYS = {
    "gitlabUrl",
    "projects",
    "sourceAccount",
    "sourceDeployment",
    "jobsDir",
    "repoCacheDir",
    "intakeStateDir",
    "stateDir",
    "reportDir",
    "discoverSince",
    "maxRequests",
    "maxPagesPerList",
    "maxDiffBytes",
    "proseExtensions",
    "thresholds",
    "judge",
}
JUDGE_KEYS = {"enabled", "command", "timeoutSeconds", "maxAttempts", "maxPromptBytes"}


def _int(value: Any, what: str, low: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise ConfigError(f"{what} must be an integer >= {low}")
    return value


def load_config(path: Path, root: Path | None) -> dict[str, Any]:
    _outside(path, "the config file", root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read config: {type(exc).__name__}") from None
    if not isinstance(raw, dict):
        raise ConfigError("config must be an object")
    unknown = sorted(set(raw) - KEYS)
    if unknown:
        raise ConfigError(f"unknown config keys: {unknown}")
    for key in (
        "gitlabUrl",
        "projects",
        "sourceAccount",
        "jobsDir",
        "stateDir",
        "reportDir",
    ):
        if key not in raw:
            raise ConfigError(f"missing config key {key}")
    projects = raw["projects"]
    if not isinstance(projects, list) or not projects:
        raise ConfigError("projects must be a non-empty list of ids")
    account = raw["sourceAccount"]
    if not isinstance(account, dict) or set(account) != {"username", "userId"}:
        raise ConfigError("sourceAccount must be {username, userId}")
    thresholds = {**DEFAULT_THRESHOLDS, **(raw.get("thresholds") or {})}
    if set(thresholds) != set(DEFAULT_THRESHOLDS) or not all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1
        for v in thresholds.values()
    ):
        raise ConfigError(f"thresholds must be {sorted(DEFAULT_THRESHOLDS)} in 0..1")
    j = raw.get("judge") or {}
    if not isinstance(j, dict) or set(j) - JUDGE_KEYS:
        raise ConfigError(f"judge keys must be among {sorted(JUDGE_KEYS)}")
    command = j.get("command", judge_mod.DEFAULT_COMMAND)
    if not (
        isinstance(command, list)
        and command
        and all(isinstance(a, str) for a in command)
    ):
        raise ConfigError("judge.command must be a non-empty list of strings")
    prose = raw.get("proseExtensions", [".adoc", ".txt", ".md"])
    if not isinstance(prose, list) or not all(
        isinstance(e, str) and e.startswith(".") for e in prose
    ):
        raise ConfigError("proseExtensions must be a list of '.ext' strings")
    since = raw.get("discoverSince")
    if since is not None:
        try:
            datetime.strptime(str(since), "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            raise ConfigError("discoverSince must be YYYY-MM-DD") from None
    deployment = raw.get("sourceDeployment")
    if deployment is not None and not isinstance(deployment, str):
        raise ConfigError("sourceDeployment must be a string")
    cfg = {
        "gitlabUrl": str(raw["gitlabUrl"]),
        "projects": sorted(_int(p, "projects[]") for p in projects),
        "sourceUserId": _int(account["userId"], "sourceAccount.userId"),
        "sourceUsername": str(account["username"]),
        "sourceDeployment": deployment,
        "jobsDir": Path(raw["jobsDir"]).expanduser(),
        "repoCacheDir": Path(raw["repoCacheDir"]).expanduser()
        if raw.get("repoCacheDir")
        else None,
        "intakeStateDir": Path(raw["intakeStateDir"]).expanduser()
        if raw.get("intakeStateDir")
        else None,
        "stateDir": Path(raw["stateDir"]).expanduser(),
        "reportDir": Path(raw["reportDir"]).expanduser(),
        "discoverSince": since,
        "maxRequests": _int(raw.get("maxRequests", 300), "maxRequests"),
        "maxPagesPerList": _int(raw.get("maxPagesPerList", 20), "maxPagesPerList"),
        "maxDiffBytes": _int(raw.get("maxDiffBytes", 4 * 1024 * 1024), "maxDiffBytes"),
        "proseExtensions": prose,
        "thresholds": thresholds,
        "judge": {
            "enabled": bool(j.get("enabled", True)),
            "command": command,
            "timeoutSeconds": _int(
                j.get("timeoutSeconds", 600), "judge.timeoutSeconds"
            ),
            "maxAttempts": _int(j.get("maxAttempts", 2), "judge.maxAttempts"),
            "maxPromptBytes": _int(
                j.get("maxPromptBytes", 200_000), "judge.maxPromptBytes"
            ),
        },
    }
    for key in ("stateDir", "reportDir"):
        _outside(cfg[key], key, root)
    return cfg


def make_logger(out: TextIO):
    """One JSON line per event: ids, statuses, counts and reasons; never a body or diff."""

    def log(event: str, **fields: Any) -> None:
        stamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        out.write(
            json.dumps({"ts": stamp, "event": event, **fields}, sort_keys=True) + "\n"
        )
        out.flush()

    return log


# --- collect -------------------------------------------------------------------


def _thread_key(thread: dict[str, Any]) -> tuple[int, str, int]:
    return (int(thread["projectId"]), str(thread["kind"]), int(thread["iid"]))


def collect(cfg: dict, store: Store, gl: ReadOnlyGitLab, log, refresh: bool) -> int:
    projects = set(cfg["projects"])
    ours: dict[tuple[int, int], dict] = {}
    if cfg["intakeStateDir"]:
        ours.update(scan_intake(cfg["intakeStateDir"]))
    ours.update(
        scan_jobs(cfg["jobsDir"], cfg["repoCacheDir"], cfg["maxDiffBytes"], log)
    )
    ours = {k: v for k, v in ours.items() if k[0] in projects}

    pairs = store.pairs()
    verdicts = store.verdicts()
    for key, side in ours.items():
        prev = pairs.get(key)
        pairs[key] = {
            "thread": side["thread"],
            "ours": side,
            "eric": prev["eric"] if prev else None,
        }

    def settled(key: tuple[int, int]) -> bool:
        v, p = verdicts.get(key), pairs[key]
        return bool(
            v and v["final"] and v["fingerprint"] == fingerprint(p["ours"], p["eric"])
        )

    threads = store.threads() | {_thread_key(p["thread"]) for p in pairs.values()}
    errors = 0
    gl.set_budget(cfg["maxRequests"])
    try:
        if cfg["discoverSince"]:
            try:
                found = discover_threads(
                    gl,
                    cfg["sourceUserId"],
                    cfg["discoverSince"],
                    projects,
                    cfg["maxPagesPerList"],
                )
                log("discovered", threads=len(found - threads))
                threads |= found
            except GitLabError as exc:
                if isinstance(exc, BudgetExceeded):
                    raise
                errors += 1
                log("discover-error", status=exc.status)
        for thread in sorted(t for t in threads if t[0] in projects):
            keys = [k for k, p in pairs.items() if _thread_key(p["thread"]) == thread]
            if keys and not refresh and all(settled(k) for k in keys):
                continue
            tdict = thread_of(*thread)
            try:
                found, notes, ignored = read_thread_markers(
                    gl,
                    tdict,
                    cfg["sourceUserId"],
                    cfg["sourceDeployment"],
                    cfg["maxPagesPerList"],
                )
                eric: dict[int, dict] = {}
                for note_id, replies in sorted(found.items()):
                    side = summarize_replies(replies, notes, gl.host)
                    key = (thread[0], note_id)
                    our = pairs.get(key, {}).get("ours")
                    prev = (pairs.get(key) or {}).get("eric")
                    needs_diff = (
                        side["outcome"] == "changed"
                        and our is not None
                        and our.get("outcome") == "changed"
                    )
                    if needs_diff:
                        same_reply = (
                            prev and prev.get("replyNoteIds") == side["replyNoteIds"]
                        )
                        if same_reply and prev.get("diffSource") and not refresh:
                            side.update(
                                mrs=prev["mrs"],
                                repos=prev["repos"],
                                diffSource=prev["diffSource"],
                            )
                        else:
                            fetch_mr_changes(
                                gl,
                                side,
                                our.get("noteCreatedAt"),
                                cfg["maxPagesPerList"],
                                cfg["maxDiffBytes"],
                            )
                    eric[note_id] = side
            except BudgetExceeded:
                raise
            except (GitLabError, KeyError, TypeError, ValueError) as exc:
                errors += 1
                log(
                    "thread-error",
                    project=thread[0],
                    kind=thread[1],
                    iid=thread[2],
                    status=getattr(exc, "status", None),
                    error=type(exc).__name__,
                )
                continue
            for note_id, side in eric.items():
                key = (thread[0], note_id)
                if key not in pairs:
                    pairs[key] = {"thread": tdict, "ours": None, "eric": side}
                pairs[key]["eric"] = side
            for key in keys:
                if key[1] not in eric:
                    pairs[key]["eric"] = None
            log(
                "thread-read",
                project=thread[0],
                kind=thread[1],
                iid=thread[2],
                requests=len(found),
                ignored=ignored,
            )
    except BudgetExceeded:
        log("budget-reached", requests=gl.requests)
    store.save_pairs(pairs)
    store.add_threads({_thread_key(p["thread"]) for p in pairs.values()})
    log("collected", pairs=len(pairs), requests=gl.requests, errors=errors)
    return 1 if errors else 0


# --- compare -------------------------------------------------------------------


def _judge_prompt(cfg: dict, pair: dict) -> str:
    cap = cfg["judge"]["maxPromptBytes"]
    diffs = (
        render(side_files(pair["ours"]), cap // 3)[0],
        render(side_files(pair["eric"]), cap // 3)[0],
    )
    return judge_mod.build_prompt(pair["ours"], pair["eric"], diffs, cap)


def compare(cfg: dict, store: Store, log, use_judge: bool) -> int:
    pairs, verdicts = store.pairs(), store.verdicts()
    jcfg = cfg["judge"]
    for key, pair in sorted(pairs.items()):
        fp = pair["fingerprint"]
        prev = verdicts.get(key)
        if prev and prev["final"] and prev["fingerprint"] == fp:
            continue
        status, dims, reasons = decide(
            pair["ours"], pair["eric"], cfg["thresholds"], cfg["proseExtensions"]
        )
        verdict = {
            "fingerprint": fp,
            "status": status,
            "source": "script",
            "dimensions": dims,
            "reasons": reasons,
            "judgeAttempts": 0,
            "judgeError": None,
            "final": status in FINAL_STATUSES,
        }
        if status == "undecided":
            attempts = (
                prev["judgeAttempts"] if prev and prev["fingerprint"] == fp else 0
            )
            verdict["judgeAttempts"] = attempts
            if prev and prev["fingerprint"] == fp:
                verdict["judgeError"] = prev["judgeError"]
            if use_judge and jcfg["enabled"] and attempts < jcfg["maxAttempts"]:
                result = judge_mod.run_judge(
                    jcfg["command"], _judge_prompt(cfg, pair), jcfg["timeoutSeconds"]
                )
                verdict["judgeAttempts"] = attempts + 1
                verdict["judgeError"] = result.error
                log(
                    "judged",
                    project=key[0],
                    note=key[1],
                    verdict=result.verdict,
                    error=result.error,
                    attempt=attempts + 1,
                )
                if result.verdict in ("same", "different"):
                    verdict.update(
                        status=f"codex-judged-{result.verdict}",
                        source="codex",
                        reasons=result.reasons,
                        final=True,
                    )
                    verdict["dimensions"] = {**dims, "scriptReasons": reasons}
                elif result.verdict == "unsure":
                    verdict.update(
                        source="codex",
                        reasons=reasons + ["judge: unsure"] + result.reasons,
                        final=True,
                    )
            if verdict["status"] == "undecided" and verdict["judgeError"]:
                verdict["final"] = verdict["judgeAttempts"] >= jcfg["maxAttempts"]
        store.save_verdict(key, verdict)
        log("compared", project=key[0], note=key[1], status=verdict["status"])
    return 0


# --- report --------------------------------------------------------------------


def _file_summary(side: dict | None) -> list[dict[str, Any]]:
    if not side:
        return []
    return [
        {
            "repo": repo,
            "path": path,
            "added": len(change.get("added") or []),
            "removed": len(change.get("removed") or []),
            "opaque": bool(change.get("opaque")),
        }
        for repo, files in sorted((side.get("repos") or {}).items())
        for path, change in sorted(files.items())
    ]


def _side_view(side: dict | None, fields: tuple[str, ...]) -> dict[str, Any] | None:
    if side is None:
        return None
    view = {f: side.get(f) for f in fields}
    view["files"] = _file_summary(side)
    return view


OUR_FIELDS = ("state", "job", "rawStatus", "outcome", "reason", "tests", "diffSource")
ERIC_FIELDS = (
    "state",
    "kind",
    "sourceKey",
    "replyNoteIds",
    "outcome",
    "tests",
    "mrs",
    "foreignLinks",
    "diffSource",
)


def build_report(store: Store) -> dict[str, Any]:
    pairs, verdicts = store.pairs(), store.verdicts()
    rows, counts = [], {s: 0 for s in STATUSES}
    for key, pair in sorted(pairs.items()):
        v = verdicts.get(key)
        current = v is not None and v["fingerprint"] == pair["fingerprint"]
        status = v["status"] if current else "uncompared"
        counts[status] = counts.get(status, 0) + 1
        rows.append(
            {
                "projectId": key[0],
                "noteId": key[1],
                "thread": pair["thread"],
                "status": status,
                "verdictSource": v["source"] if current else None,
                "final": bool(current and v["final"]),
                "decidedBy": (v["dimensions"].get("decidedBy") if current else None),
                "reasons": v["reasons"] if current else [],
                "judgeAttempts": v["judgeAttempts"] if current else 0,
                "judgeError": v["judgeError"] if current else None,
                "dimensions": v["dimensions"] if current else {},
                "ours": _side_view(pair["ours"], OUR_FIELDS),
                "eric": _side_view(pair["eric"], ERIC_FIELDS),
            }
        )
    return {"schema": REPORT_SCHEMA, "counts": counts, "pairs": rows}


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# khr shadow comparison", "", "| status | pairs |", "|---|---|"]
    lines += [f"| {s} | {n} |" for s, n in report["counts"].items() if n]
    lines.append("")
    for row in report["pairs"]:
        t = row["thread"]
        where = f"p{t['projectId']} {'issue #' if t['kind'] == 'issue' else 'MR !'}{t['iid']}"
        label = row["status"] + (f" ({row['decidedBy']})" if row["decidedBy"] else "")
        lines += [f"## {where} note {row['noteId']}: {label}", ""]
        if row["verdictSource"] == "codex":
            lines.append("Verdict: codex-judged.")
        for reason in row["reasons"]:
            lines.append(f"- {reason}")
        for name in ("ours", "eric"):
            side = row[name]
            if side is None:
                lines.append(f"- {name}: none")
                continue
            what = side.get("job") or side.get("sourceKey") or ""
            lines.append(
                f"- {name}: {side.get('state')} {side.get('outcome') or side.get('kind') or ''}"
                f" {what} tests={side.get('tests')}".rstrip()
            )
            for f in side["files"]:
                lines.append(
                    f"  - `{f['repo']}: {f['path']}` +{f['added']} -{f['removed']}"
                    + (" (opaque)" if f["opaque"] else "")
                )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _write_private(directory: Path, name: str, text: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(directory, 0o700)
    target = directory / name
    tmp = directory / f".{name}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, text.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, target)
    return target


def write_report(cfg: dict, store: Store, log) -> int:
    report = build_report(store)
    data = json.dumps(report, indent=2, sort_keys=True) + "\n"
    _write_private(cfg["reportDir"], "shadow-report.json", data)
    _write_private(cfg["reportDir"], "shadow-report.md", render_markdown(report))
    log(
        "report-written",
        pairs=len(report["pairs"]),
        **{k: v for k, v in report["counts"].items() if v},
    )
    return 0


def status(store: Store, out: TextIO) -> int:
    report = build_report(store)
    pending_judge = sum(
        1 for r in report["pairs"] if r["status"] == "undecided" and not r["final"]
    )
    out.write(
        json.dumps(
            {
                "pairs": len(report["pairs"]),
                "final": sum(1 for r in report["pairs"] if r["final"]),
                "awaitingJudge": pending_judge,
                "counts": {k: v for k, v in report["counts"].items() if v},
            },
            sort_keys=True,
        )
        + "\n"
    )
    return 0


# --- main ----------------------------------------------------------------------


def main(
    argv: list[str] | None = None,
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
    root: Path | None = None,
    transport=None,
) -> int:
    os.umask(0o077)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="read both sides (local jobs; GitLab GET only)")
    c.add_argument("--refresh", action="store_true", help="re-read pairs already final")
    p = sub.add_parser("compare", help="deterministic comparison, then the judge")
    p.add_argument("--no-judge", action="store_true")
    sub.add_parser("report", help="write the report files")
    r = sub.add_parser("run", help="collect, compare and report")
    r.add_argument("--refresh", action="store_true")
    r.add_argument("--no-judge", action="store_true")
    sub.add_parser("status", help="counts per status (read-only)")
    args = ap.parse_args(argv)
    log = make_logger(err)
    root = root if root is not None else repo_root()
    try:
        cfg = load_config(Path(args.config).expanduser(), root)
        if args.cmd in ("report", "status"):
            store = Store(cfg["stateDir"], readonly=True)
            try:
                if args.cmd == "status":
                    return status(store, out)
                return write_report(cfg, store, log)
            finally:
                store.close()
        store = Store(cfg["stateDir"])
        try:
            code = 0
            if args.cmd in ("collect", "run"):
                gl = ReadOnlyGitLab(cfg["gitlabUrl"], transport=transport)
                code = collect(cfg, store, gl, log, args.refresh)
            if args.cmd in ("compare", "run"):
                compare(cfg, store, log, not args.no_judge)
            if args.cmd == "run":
                write_report(cfg, store, log)
            return code
        finally:
            store.close()
    except (ConfigError, StateError, ReadOnlyError) as exc:
        log("refused", cmd=args.cmd, error=str(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
