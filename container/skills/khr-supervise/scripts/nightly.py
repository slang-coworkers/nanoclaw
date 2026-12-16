"""The khr report: read only, ids and counts only.

    python3 -I nightly.py --config <report.json>

Run by the khr-ops supervisor every hour, inside the khr-ops container, next
to khr-intake (``container/skills/khr-ops``). It can also be run by hand on the
host. With ``mode`` ``shadow`` (the default) it is the stage A report:

1. reads intake's ``status`` (counts, last poll per project, needs-operator);
2. runs ``khr-shadow run`` (the judge only when ``shadowJudge`` is true), then
   reads the shadow report;
3. scans the khrbotnv jobs directory: the outcome of each job, blocked reasons
   as fixed codes, and running jobs that look stuck;
4. reads the intake service's state: the khr-ops supervisor's status file
   (``serviceStatusFile``), else the systemd unit ``intakeUnit``;
5. computes the stage A bars N1 to N7 of CUTOVER.md;
6. writes ``latest.json``, ``latest.md`` and a copy per run into ``reportDir``
   (mode 0700, files 0600, atomic), keeps ``retainDays`` of copies, and
   optionally copies the latest pair into ``publishDir`` for the supervising
   agent.

With ``mode`` ``production`` it is a health report: steps 1, 3 and 4 and the
gateway audit, never khr-shadow and no bars.

"Changes" and "new" jobs are counted against the copy from about
``changesWindowHours`` (24) ago, so a report read once a day shows the day.

The report holds project ids, note ids, job ids, counts, statuses and fixed
reason codes. It never holds note text, diffs, file names, URLs, proxy URLs or
the free text of a job report: the supervising agent must not see Khronos
content. A subprocess's stderr is parsed for JSON events only; nothing else from
it is kept.

Every section carries ``state``: ``ok``, ``error`` or ``unknown``. The exit
code is 0 whenever the report was written, also with partial data; 2 when the
config is refused or the report cannot be written.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA = "khr-supervise-nightly/1"
CONFIG_KEYS = {
    "installRoot",
    "intakeConfig",
    "shadowConfig",
    "jobsDir",
    "reportDir",
    "publishDir",
    "intakeUnit",
    "shadowJudge",
    "stuckHours",
    "retainDays",
    "timeoutSeconds",
    "gatewayAuditCommand",
    "gitlabHost",
    "mode",
    "serviceStatusFile",
    "changesWindowHours",
}
REQUIRED = {"installRoot", "intakeConfig", "jobsDir", "reportDir"}
MODES = ("shadow", "production")
OPS_STATUS = "khr-ops-status/1"
OPS_INTAKE_STATES = frozenset(
    ("starting", "running", "restarting", "refused", "stopped")
)
OPS_STATUS_MAX_AGE = timedelta(minutes=15)
RUN_COPY = re.compile(r"report-(\d{8}T\d{6}Z)\.json")
DAY_COPY = re.compile(r"report-(\d{4}-\d{2}-\d{2})\.(json|md)")
INTAKE = "container/skills/khr-intake/scripts/intake.py"
SHADOW = "container/skills/khr-shadow/scripts/shadow.py"
MAX_READ = 1 << 20
JOB_ID = re.compile(r"^p[0-9]{1,9}-[im][0-9]{1,9}-n[0-9]{1,12}$")
COMPARED = (
    "match",
    "mismatch",
    "codex-judged-same",
    "codex-judged-different",
    "undecided",
)
SAME = ("match", "codex-judged-same")
DIFFERENT = ("mismatch", "codex-judged-different")
# Every status the shadow report can carry; anything else becomes "unknown".
SHADOW_STATUSES = frozenset(
    COMPARED + ("eric-pending", "ours-pending", "eric-only", "ours-only", "uncompared")
)
# Every status a job's outcome.json can carry (khr-implement finish step).
OUTCOME_STATUSES = frozenset(
    ("complete", "complete-with-incidents", "no-change", "blocked", "rejected")
)
# request.json "mode": khr-intake writes live-watch-only (watch-only install)
# or live (install with khr-publisher), the replay injector replay-dry-run.
JOB_MODES = {"live-watch-only": "live", "live": "live", "replay-dry-run": "replay"}
DIMENSIONS = ("outcome", "repos", "files", "identifiers", "tests")
COUNT_KEY = re.compile(r"^[a-z][a-z-]{0,39}$")
N1_DAYS, N2_COMPARED, N2_LIVE, N3_TAIL, N3_DAYS = 14, 30, 10, 10, 7
N4_MIN, N5_MAX = 0.80, 0.15
# Fixed codes for blocked or failed jobs. The text itself is never copied.
REASONS = (
    ("prepare-no-base-commit", re.compile(r"has no commit before")),
    (
        "prepare-mr-not-owned",
        re.compile(r"(does not own|not a Draft MR this install owns)"),
    ),
    ("source-superseded", re.compile(r"KHR_SOURCE_SUPERSEDED")),
    ("source-unverified", re.compile(r"KHR_SOURCE_UNVERIFIED")),
    ("model-override-unsupported", re.compile(r"model[- ]override")),
    (
        "prepare-failed",
        re.compile(r"(KHR_PREPARE_FAILED|[Pp]reparation failed|prepare step)"),
    ),
    ("finish-failed", re.compile(r"(finish step|finish_job)")),
)


class ConfigError(ValueError):
    pass


def as_id(value: Any) -> int | None:
    """An id from a tool's JSON: a non-negative int, or None. Never text."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and value.isdigit() and len(value) <= 15:
        return int(value)
    return None


def as_enum(value: Any, allowed: frozenset[str]) -> str:
    return value if isinstance(value, str) and value in allowed else "unknown"


def as_count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def as_counts(value: Any) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    return {
        k: v
        for k, v in value.items()
        if isinstance(k, str) and COUNT_KEY.match(k) and as_count(v) is not None
    }


def as_ts(value: Any) -> str | None:
    ts = parse_ts(value)
    return iso(ts) if ts else None


def as_job(value: Any) -> str | None:
    return value if isinstance(value, str) and JOB_ID.match(value) else None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# --- config ---------------------------------------------------------------------


def load_config(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read config: {type(exc).__name__}") from None
    if not isinstance(raw, dict):
        raise ConfigError("config must be a JSON object")
    unknown = set(raw) - CONFIG_KEYS
    if unknown:
        raise ConfigError(f"unknown config keys: {sorted(unknown)}")
    missing = REQUIRED - set(raw)
    if missing:
        raise ConfigError(f"missing config keys: {sorted(missing)}")
    cfg = dict(raw)
    cfg.setdefault("mode", "shadow")
    if cfg["mode"] not in MODES:
        raise ConfigError("mode must be shadow or production")
    if cfg["mode"] == "shadow" and "shadowConfig" not in cfg:
        raise ConfigError("missing config keys: ['shadowConfig']")
    if cfg["mode"] == "production" and ({"shadowConfig", "shadowJudge"} & set(cfg)):
        # Production never starts khr-shadow: the comparison ends at cutover.
        raise ConfigError("a production report never names khr-shadow")
    for key in (
        "installRoot",
        "intakeConfig",
        "shadowConfig",
        "jobsDir",
        "reportDir",
        "publishDir",
        "serviceStatusFile",
    ):
        if key in cfg:
            if not isinstance(cfg[key], str) or not os.path.isabs(cfg[key]):
                raise ConfigError(f"{key} must be an absolute path")
            # publishDir is in an agent's folder: it is opened without
            # following a symlink when written, so it is not resolved here.
            cfg[key] = Path(
                os.path.normpath(cfg[key])
                if key == "publishDir"
                else os.path.realpath(cfg[key])
            )
    root = cfg["installRoot"]
    report = cfg["reportDir"]
    if report == root or root in report.parents:
        raise ConfigError("reportDir must be outside the install checkout")
    cfg.setdefault("intakeUnit", "khr-intake-shadow")
    cfg.setdefault("shadowJudge", False)
    cfg.setdefault("stuckHours", 6)
    cfg.setdefault("retainDays", 30)
    cfg.setdefault("timeoutSeconds", 1800)
    cfg.setdefault("gitlabHost", None)
    cfg.setdefault("changesWindowHours", 24)
    if not isinstance(cfg["shadowJudge"], bool):
        raise ConfigError("shadowJudge must be true or false")
    for key in ("stuckHours", "retainDays", "timeoutSeconds", "changesWindowHours"):
        if not isinstance(cfg[key], int) or isinstance(cfg[key], bool) or cfg[key] < 1:
            raise ConfigError(f"{key} must be a positive integer")
    audit = cfg.get("gatewayAuditCommand")
    if audit is not None and (
        not isinstance(audit, list)
        or not audit
        or not all(isinstance(a, str) and a for a in audit)
    ):
        raise ConfigError("gatewayAuditCommand must be a non-empty list of strings")
    if audit is not None and not isinstance(cfg["gitlabHost"], str):
        raise ConfigError("gatewayAuditCommand needs gitlabHost")
    return cfg


# --- private files --------------------------------------------------------------


def private_dir(path: Path, mode: int = 0o700) -> None:
    path.mkdir(mode=mode, parents=True, exist_ok=True)
    st = os.lstat(path)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise ConfigError(f"{path.name} must be a directory owned by this user")
    os.chmod(path, mode)


def write_private(directory: Path, name: str, text: str, mode: int = 0o600) -> None:
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=f".{name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, directory / name)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_small(path: Path) -> str | None:
    """Read a regular file without following a symlink, at most 1 MiB."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_READ:
            return None
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            return fh.read(MAX_READ).decode("utf-8", "replace")
    finally:
        if fd >= 0:
            os.close(fd)


def read_json(path: Path) -> Any:
    text = read_small(path)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


# --- subprocesses ---------------------------------------------------------------


def run_tool(cfg: dict, argv: list[str]) -> tuple[int | None, str]:
    """Run a sibling tool. Returns (exit code, stdout). stderr is dropped."""
    try:
        proc = subprocess.run(
            argv,
            cwd=cfg["installRoot"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=cfg["timeoutSeconds"],
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, ""
    return proc.returncode, proc.stdout.decode("utf-8", "replace")


def intake_section(cfg: dict) -> dict[str, Any]:
    script = cfg["installRoot"] / INTAKE
    rc, out = run_tool(
        cfg,
        [
            sys.executable,
            "-I",
            str(script),
            "--config",
            str(cfg["intakeConfig"]),
            "status",
        ],
    )
    if rc != 0:
        return {"state": "error", "reason": f"intake status exit {rc}"}
    try:
        st = json.loads(out)
    except ValueError:
        return {"state": "error", "reason": "intake status is not JSON"}
    if not isinstance(st, dict):
        return {"state": "error", "reason": "intake status is not an object"}
    polls = {}
    last_poll = st.get("lastPoll")
    for pid, row in (last_poll if isinstance(last_poll, dict) else {}).items():
        if isinstance(row, dict) and as_id(pid) is not None:
            polls[str(as_id(pid))] = {
                "lastOk": as_ts(row.get("lastOk")),
                "failures": as_count(row.get("failures")) or 0,
                "hasError": bool(row.get("lastError")),
            }
    raw_needs = st.get("needsOperator")
    needs = [
        {
            "project_id": as_id(r.get("project_id")),
            "note_id": as_id(r.get("note_id")),
            "job_id": as_job(r.get("job_id")),
            "updated_at": as_ts(r.get("updated_at")),
        }
        for r in (raw_needs if isinstance(raw_needs, list) else [])
        if isinstance(r, dict)
    ]
    raw_wd = st.get("watchdog") if isinstance(st.get("watchdog"), dict) else {}
    raw_stalled = raw_wd.get("stalled")
    watch = {
        "resumedJobs": as_count(raw_wd.get("resumedJobs")) or 0,
        "resumes": as_count(raw_wd.get("resumes")) or 0,
        "resumesUncertain": as_count(raw_wd.get("resumesUncertain")) or 0,
        "stalled": [
            {
                "project_id": as_id(r.get("project_id")),
                "note_id": as_id(r.get("note_id")),
                "job_id": as_job(r.get("job_id")),
                "stalled_at": as_ts(r.get("stalled_at")),
            }
            for r in (raw_stalled if isinstance(raw_stalled, list) else [])
            if isinstance(r, dict)
        ],
    }
    return {
        "state": "ok",
        "activationAfter": as_ts(st.get("activationAfter")),
        "watchdog": watch,
        "counts": as_counts(st.get("counts")),
        "queued": as_count(st.get("queued")),
        "lastPoll": polls,
        "pollErrors": sorted(
            p for p, r in polls.items() if r["hasError"] or r["failures"]
        ),
        "needsOperator": needs,
        "pendingReplies": as_count(st.get("pendingReplies")),
        "handoverOpen": len(st["handoverOpen"])
        if isinstance(st.get("handoverOpen"), list)
        else None,
    }


def shadow_section(cfg: dict) -> dict[str, Any]:
    script = cfg["installRoot"] / SHADOW
    argv = [
        sys.executable,
        "-I",
        str(script),
        "--config",
        str(cfg["shadowConfig"]),
        "run",
    ]
    if not cfg["shadowJudge"]:
        argv.append("--no-judge")
    rc, _ = run_tool(cfg, argv)
    shadow_cfg = read_json(cfg["shadowConfig"])
    report_dir = shadow_cfg.get("reportDir") if isinstance(shadow_cfg, dict) else None
    report = (
        read_json(Path(report_dir) / "shadow-report.json")
        if isinstance(report_dir, str)
        else None
    )
    if not isinstance(report, dict) or not isinstance(report.get("pairs"), list):
        return {
            "state": "error",
            "reason": f"no shadow report (run exit {rc})",
            "pairs": [],
        }
    pairs = []
    for row in report["pairs"]:
        if not isinstance(row, dict):
            continue
        if not isinstance(row, dict):
            continue
        ours = row.get("ours") if isinstance(row.get("ours"), dict) else {}
        dims = row.get("dimensions") if isinstance(row.get("dimensions"), dict) else {}
        status = as_enum(row.get("status"), SHADOW_STATUSES)
        # The differing dimension is the one the comparison decided on; the
        # other dimensions in the row may well match. Its name only, never values.
        decided = dims.get("decidedBy")
        pairs.append(
            {
                "projectId": as_id(row.get("projectId")),
                "noteId": as_id(row.get("noteId")),
                "status": status,
                "final": bool(row.get("final")),
                "job": as_job(ours.get("job")),
                "dimensions": [decided]
                if status in DIFFERENT and decided in DIMENSIONS
                else [],
                "reasonCount": len(row.get("reasons") or []),
            }
        )
    # rc 1 is "a GitLab failure; the run still compares and reports what it has".
    state = "ok" if rc == 0 else "error"
    return {
        "state": state,
        "runExit": rc,
        "counts": {
            k: v
            for k, v in as_counts(report.get("counts")).items()
            if k in SHADOW_STATUSES
        },
        "pairs": pairs,
    }


def ops_service_section(cfg: dict, now: datetime) -> dict[str, Any]:
    """The intake child's state, from the khr-ops supervisor's status file."""
    doc = read_json(cfg["serviceStatusFile"])
    unit = "khr-ops intake"
    if not isinstance(doc, dict) or doc.get("schema") != OPS_STATUS:
        return {"state": "unknown", "unit": unit}
    updated = parse_ts(doc.get("updatedAt"))
    if updated is None or now - updated > OPS_STATUS_MAX_AGE:
        return {"state": "unknown", "unit": unit, "reason": "status file is stale"}
    intake = doc.get("intake") if isinstance(doc.get("intake"), dict) else {}
    state = as_enum(intake.get("state"), OPS_INTAKE_STATES)
    return {
        "state": "ok",
        "unit": unit,
        "active": "active" if state == "running" else state,
        "restarts": as_count(intake.get("restarts24h")),
    }


def service_section(cfg: dict, now: datetime | None = None) -> dict[str, Any]:
    if cfg.get("serviceStatusFile"):
        return ops_service_section(cfg, now or now_utc())
    try:
        proc = subprocess.run(
            [
                "systemctl",
                "--user",
                "show",
                "-p",
                "ActiveState",
                "-p",
                "NRestarts",
                cfg["intakeUnit"],
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "unknown", "unit": cfg["intakeUnit"]}
    props = dict(
        line.split("=", 1) for line in proc.stdout.decode().splitlines() if "=" in line
    )
    if proc.returncode != 0 or "ActiveState" not in props:
        return {"state": "unknown", "unit": cfg["intakeUnit"]}
    restarts = props.get("NRestarts", "")
    return {
        "state": "ok",
        "unit": cfg["intakeUnit"],
        "active": props["ActiveState"],
        "restarts": int(restarts) if restarts.isdigit() else None,
    }


def audit_section(cfg: dict) -> dict[str, Any]:
    """N7: non-GET GitLab requests in the gateway audit. Unknown without a source."""
    argv = cfg.get("gatewayAuditCommand")
    if not argv:
        return {"state": "unknown", "reason": "no gatewayAuditCommand configured"}
    try:
        proc = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=cfg["timeoutSeconds"],
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "unknown", "reason": "audit command did not run"}
    if proc.returncode != 0:
        return {"state": "unknown", "reason": f"audit command exit {proc.returncode}"}
    host = cfg["gitlabHost"].lower()
    writes = gitlab = fetches = 0
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict) or str(rec.get("host", "")).lower() != host:
            continue
        gitlab += 1
        method = str(rec.get("method", "")).upper()
        path = str(rec.get("path", ""))
        # A read-only fetch is a POST to git-upload-pack (PORT.md go-live list).
        # It is counted on its own, so the operator sees it, and not as a write.
        if method == "POST" and path.endswith("/git-upload-pack"):
            fetches += 1
        elif method != "GET":
            writes += 1
    return {
        "state": "ok",
        "gitlabRequests": gitlab,
        "nonGetWrites": writes,
        "uploadPackPosts": fetches,
    }


# --- jobs -----------------------------------------------------------------------


def reason_code(text: Any) -> str:
    if not text:
        return "unspecified"
    if not isinstance(text, str):
        return "other"
    for code, pattern in REASONS:
        if pattern.search(text):
            return code
    return "other"


def job_mtime(path: Path) -> float:
    newest = 0.0
    try:
        with os.scandir(path) as it:
            for entry in it:
                try:
                    newest = max(newest, entry.stat(follow_symlinks=False).st_mtime)
                except OSError:
                    continue
    except OSError:
        pass
    return newest


def jobs_section(cfg: dict, since: datetime | None, now: datetime) -> dict[str, Any]:
    root = cfg["jobsDir"]
    try:
        st = os.lstat(root)
    except OSError:
        return {"state": "error", "reason": "jobs directory missing", "jobs": []}
    if not stat.S_ISDIR(st.st_mode):
        return {"state": "error", "reason": "jobs path is not a directory", "jobs": []}
    jobs = []
    stuck_after = cfg["stuckHours"] * 3600
    try:
        with os.scandir(root) as it:
            entries = sorted(
                (e for e in it if JOB_ID.match(e.name)), key=lambda e: e.name
            )
    except OSError:
        return {"state": "error", "reason": "jobs directory unreadable", "jobs": []}
    for entry in entries:
        if not entry.is_dir(follow_symlinks=False):
            continue
        job_root = Path(entry.path)
        request = read_json(job_root / "request.json")
        # Only the modes the injectors write; a missing or refused
        # request.json is "unknown" and never counts toward the live minimum.
        mode = JOB_MODES.get(
            request.get("mode") if isinstance(request, dict) else None, "unknown"
        )
        outcome = read_json(job_root / "outcome.json")
        report = read_json(job_root / "report.json")
        changed_at = job_mtime(job_root)
        age = now.timestamp() - changed_at if changed_at else None
        if isinstance(outcome, dict) and isinstance(outcome.get("status"), str):
            status = as_enum(outcome["status"], OUTCOME_STATUSES)
            reason = (
                reason_code(
                    report.get("blockedReason") if isinstance(report, dict) else None
                )
                if status in ("blocked", "rejected")
                else None
            )
        elif isinstance(report, dict) and report.get("blockedReason"):
            # Preparation failed before the finish step: no outcome is written.
            status = "blocked-no-outcome"
            reason = reason_code(report.get("blockedReason"))
        else:
            status = "stuck" if age is not None and age > stuck_after else "running"
            reason = None
        jobs.append(
            {
                "job": entry.name,
                "mode": mode,
                "status": status,
                "reason": reason,
                "changedAt": iso(datetime.fromtimestamp(changed_at, timezone.utc))
                if changed_at
                else None,
                "new": since is None or changed_at > since.timestamp(),
            }
        )
    return {"state": "ok", "jobs": jobs}


# --- stage A bars ---------------------------------------------------------------


def bars(
    intake: dict, shadow: dict, jobs: dict, audit: dict, now: datetime
) -> dict[str, Any]:
    modes = {j["job"]: j["mode"] for j in jobs.get("jobs", [])}
    pairs = [p for p in shadow.get("pairs", []) if p.get("status") in COMPARED]
    for p in pairs:
        # A pair whose job dir is gone or unreadable is "unknown", never live.
        p["mode"] = modes.get(p.get("job") or "", "unknown")
    live = sum(1 for p in pairs if p["mode"] == "live")
    replay = sum(1 for p in pairs if p["mode"] == "replay")
    same = sum(1 for p in pairs if p["status"] in SAME)
    diff = sum(1 for p in pairs if p["status"] in DIFFERENT)
    undecided = sum(1 for p in pairs if p["status"] == "undecided")
    start = parse_ts(intake.get("activationAfter"))
    days = (now - start).days if start else None
    tail = sorted(pairs, key=lambda p: p.get("noteId") or 0)[-N3_TAIL:]
    eric_only = (shadow.get("counts") or {}).get("eric-only")
    out = {
        "N1": {
            "days": days,
            "need": N1_DAYS,
            "met": days is not None and days >= N1_DAYS,
        },
        "N2": {
            "compared": len(pairs),
            "live": live,
            "replay": replay,
            "need": N2_COMPARED,
            "needLive": N2_LIVE,
            "unknownMode": len(pairs) - live - replay,
            "met": len(pairs) >= N2_COMPARED and live >= N2_LIVE,
        },
        "N3": {
            "tail": len(tail),
            "mismatchesInTail": sum(1 for p in tail if p["status"] in DIFFERENT),
            "need": f"{N3_TAIL} compared and {N3_DAYS} days with no unexplained mismatch",
            "note": "a mismatch counts as explained only with an owner ruling, which this report cannot see",
        },
        "N4": {
            "matchRate": round(same / (same + diff), 3) if same + diff else None,
            "need": N4_MIN,
            "met": (same / (same + diff) >= N4_MIN) if same + diff else None,
        },
        "N5": {
            "undecidedShare": round(undecided / len(pairs), 3) if pairs else None,
            "need": N5_MAX,
            "met": (undecided / len(pairs) <= N5_MAX) if pairs else None,
        },
        "N6": {
            "ericOnly": eric_only,
            "need": 0,
            "met": eric_only == 0 if isinstance(eric_only, int) else None,
        },
        "N7": {
            "nonGetWrites": audit.get("nonGetWrites"),
            "uploadPackPosts": audit.get("uploadPackPosts"),
            "need": 0,
            "met": audit.get("nonGetWrites") == 0
            if audit.get("state") == "ok"
            else None,
            "state": audit.get("state"),
        },
    }
    return out


# --- report ---------------------------------------------------------------------


def load_previous(report_dir: Path) -> dict[str, Any] | None:
    prev = read_json(report_dir / "latest.json")
    return prev if isinstance(prev, dict) and prev.get("schema") == SCHEMA else None


def run_copies(report_dir: Path) -> list[tuple[datetime, Path]]:
    out = []
    try:
        entries = list(os.scandir(report_dir))
    except OSError:
        return []
    for entry in entries:
        m = RUN_COPY.fullmatch(entry.name)
        if m and entry.is_file(follow_symlinks=False):
            ts = datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc
            )
            out.append((ts, Path(entry.path)))
    return sorted(out)


def load_baseline(cfg: dict, now: datetime) -> dict[str, Any] | None:
    """The report to count changes against: the newest copy at least
    ``changesWindowHours`` old, else the oldest one there is."""
    copies = run_copies(cfg["reportDir"])
    target = now - timedelta(hours=cfg["changesWindowHours"])
    older = [c for c in copies if c[0] <= target]
    pick = older[-1] if older else (copies[0] if copies else None)
    doc = read_json(pick[1]) if pick else load_previous(cfg["reportDir"])
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != SCHEMA
        or doc.get("mode", "shadow") != cfg["mode"]
    ):
        return None
    return doc


def changes_since(prev: dict | None, shadow: dict) -> list[dict[str, Any]]:
    before = {}
    for p in (prev or {}).get("shadow", {}).get("pairs", []):
        before[(p.get("projectId"), p.get("noteId"))] = p.get("status")
    out = []
    for p in shadow.get("pairs", []):
        key = (p.get("projectId"), p.get("noteId"))
        if before.get(key) != p.get("status"):
            out.append(
                {
                    "projectId": key[0],
                    "noteId": key[1],
                    "was": before.get(key),
                    "now": p.get("status"),
                }
            )
    return out


def attention(report: dict) -> list[str]:
    items = []
    svc = report["service"]
    if svc.get("state") == "ok" and svc.get("active") != "active":
        items.append(f"intake unit is {svc.get('active')}")
    if svc.get("restarts"):
        items.append(f"intake restarted {svc['restarts']} times")
    intake = report["intake"]
    if intake.get("state") != "ok":
        items.append("intake status could not be read")
    for pid in intake.get("pollErrors", []):
        items.append(f"intake poll errors on project {pid}")
    for row in intake.get("needsOperator", []):
        items.append(
            f"needs operator: project {row.get('project_id')} note {row.get('note_id')}"
        )
    if intake.get("handoverOpen"):
        items.append(f"handover-open requests: {intake['handoverOpen']}")
    watch = intake.get("watchdog") or {}
    for row in watch.get("stalled", []):
        items.append(
            f"stalled job {row.get('job_id')}: project {row.get('project_id')} "
            f"note {row.get('note_id')} (resumes did not help)"
        )
    if watch.get("resumesUncertain"):
        items.append(f"unconfirmed resume lines: {watch['resumesUncertain']}")
    if report["jobs"].get("state") != "ok":
        items.append("jobs directory could not be read")
    production = report.get("mode") == "production"
    if not production and report["shadow"].get("state") != "ok":
        items.append("shadow comparison did not complete")
    for p in [] if production else report["shadow"].get("pairs", []):
        if p.get("status") == "eric-only":
            # N6: the source bot handled it and intake never injected it.
            items.append(
                f"missed by intake: project {p['projectId']} note {p['noteId']}"
            )
        if p.get("status") in DIFFERENT:
            items.append(
                f"mismatch: project {p['projectId']} note {p['noteId']} ({', '.join(p['dimensions']) or 'see report'})"
            )
    for j in report["jobs"].get("jobs", []):
        if j["status"] == "stuck":
            items.append(f"stuck job {j['job']} (no change since {j['changedAt']})")
        elif j["new"] and j["status"] in ("blocked", "blocked-no-outcome", "rejected"):
            items.append(f"{j['status']} job {j['job']}: {j['reason']}")
    writes = report["audit"].get("nonGetWrites")
    if writes and not production:
        items.append(f"N7: {writes} non-GET GitLab requests in the gateway audit")
    return items


def _watch_line(intake: dict) -> str:
    """The stalled-job watchdog's counts: resumed jobs, resume lines, stalled jobs."""
    watch = intake.get("watchdog")
    if not isinstance(watch, dict):
        return "unknown"
    return (
        f"{watch.get('resumedJobs', 0)} jobs resumed ({watch.get('resumes', 0)} lines), "
        f"{len(watch.get('stalled', []))} stalled"
    )


def render_health_md(report: dict) -> str:
    audit = report["audit"]
    svc = report["service"]
    lines = [
        f"# khr production health, {report['generatedAt']}",
        "",
        f"- intake: {svc.get('active', 'unknown')}, restarts {svc.get('restarts')}",
        f"- needs operator: {len(report['intake'].get('needsOperator', []))}",
        f"- handover-open: {report['intake'].get('handoverOpen')}",
        "- watchdog: " + _watch_line(report["intake"]),
        "- GitLab non-GET requests in the gateway audit: "
        + str(audit.get("nonGetWrites") if audit.get("state") == "ok" else "unknown"),
        "",
        "## Needs attention",
        "",
    ]
    lines += [f"- {a}" for a in report["attention"]] or ["- none"]
    lines += ["", "## Jobs", ""]
    lines += [
        f"- {j['job']} ({j['mode']}): {j['status']}"
        + (f", {j['reason']}" if j["reason"] else "")
        for j in report["jobs"].get("jobs", [])
    ] or ["- none"]
    return "\n".join(lines) + "\n"


def render_md(report: dict) -> str:
    if report.get("mode") == "production":
        return render_health_md(report)
    b = report["bars"]
    lines = [
        f"# khr stage A nightly, {report['generatedAt']}",
        "",
        f"- N1 day {b['N1']['days']} of {b['N1']['need']}",
        f"- N2 compared {b['N2']['compared']} of {b['N2']['need']} (live {b['N2']['live']}, replay {b['N2']['replay']}, job unknown {b['N2']['unknownMode']}; live needed {b['N2']['needLive']})",
        f"- N3 mismatches in the last {b['N3']['tail']}: {b['N3']['mismatchesInTail']}",
        f"- N4 match rate: {b['N4']['matchRate']} (need {b['N4']['need']})",
        f"- N5 undecided share: {b['N5']['undecidedShare']} (max {b['N5']['need']})",
        f"- N6 source-only (missed): {b['N6']['ericOnly']}",
        f"- N7 non-GET GitLab requests: {b['N7']['nonGetWrites'] if b['N7']['state'] == 'ok' else 'unknown'}"
        + (
            f" (read-only upload-pack fetches apart: {b['N7']['uploadPackPosts']})"
            if b["N7"]["state"] == "ok"
            else ""
        ),
        f"- watchdog: {_watch_line(report['intake'])}",
        "",
        "## Needs attention",
        "",
    ]
    lines += [f"- {a}" for a in report["attention"]] or ["- none"]
    lines += ["", f"## Changed since {report.get('previousAt') or 'the start'}", ""]
    lines += [
        f"- project {c['projectId']} note {c['noteId']}: {c['was']} -> {c['now']}"
        for c in report["changes"]
    ] or ["- none"]
    lines += ["", "## Jobs", ""]
    lines += [
        f"- {j['job']} ({j['mode']}): {j['status']}"
        + (f", {j['reason']}" if j["reason"] else "")
        for j in report["jobs"].get("jobs", [])
    ] or ["- none"]
    return "\n".join(lines) + "\n"


def guarded(fn, cfg: dict, list_key: str | None = None) -> dict[str, Any]:
    """Run one section. A crash marks only that section as error."""
    try:
        return fn(cfg)
    except Exception as exc:  # noqa: BLE001 - one bad section must not drop the report
        out: dict[str, Any] = {
            "state": "error",
            "reason": f"collector failed ({type(exc).__name__})",
        }
        if list_key:
            out[list_key] = []
        return out


def build(cfg: dict, now: datetime | None = None) -> dict[str, Any]:
    now = now or now_utc()
    prev = load_baseline(cfg, now)
    since = parse_ts(prev.get("generatedAt")) if prev else None
    production = cfg["mode"] == "production"
    intake = guarded(intake_section, cfg)
    jobs = guarded(lambda c: jobs_section(c, since, now), cfg, "jobs")
    service = guarded(lambda c: service_section(c, now), cfg)
    audit = guarded(audit_section, cfg)
    report = {
        "schema": SCHEMA,
        "mode": cfg["mode"],
        "generatedAt": iso(now),
        "previousAt": iso(since) if since else None,
        "intake": intake,
        "jobs": jobs,
        "service": service,
        "audit": audit,
    }
    if not production:
        # Stage A only. Production never runs khr-shadow and has no bars.
        shadow = guarded(shadow_section, cfg, "pairs")
        report["shadow"] = shadow
        report["bars"] = bars(intake, shadow, jobs, audit, now)
        report["changes"] = changes_since(prev, shadow)
    report["attention"] = attention(report)
    sections = ("intake", "jobs", "service") + (() if production else ("shadow",))
    report["allGreen"] = not report["attention"] and all(
        report[s].get("state") == "ok" for s in sections
    )
    return report


def save(cfg: dict, report: dict, now: datetime) -> None:
    out = cfg["reportDir"]
    private_dir(out)
    text = json.dumps(report, indent=1, sort_keys=True) + "\n"
    md = render_md(report)
    write_private(out, f"report-{now.strftime('%Y%m%dT%H%M%SZ')}.json", text)
    write_private(out, "latest.json", text)
    write_private(out, "latest.md", md)
    cutoff = now - timedelta(days=cfg["retainDays"])
    for ts, path in run_copies(out):
        if ts < cutoff:
            os.unlink(path)
    day_cutoff = cutoff.strftime("%Y-%m-%d")
    for entry in os.scandir(out):
        # Daily copies from before the per-run copies.
        m = DAY_COPY.fullmatch(entry.name)
        if m and m.group(1) < day_cutoff and entry.is_file(follow_symlinks=False):
            os.unlink(entry.path)
    pub = cfg.get("publishDir")
    if pub:
        # The agent container may run as another uid. The copy holds ids and
        # counts only, inside the agent's own group folder.
        publish(pub, {"latest.json": text, "latest.md": md})


def publish(pub: Path, files: dict[str, str]) -> None:
    """Write into ``publishDir`` without following a symlink.

    The directory is in an agent's group folder, which that agent can write:
    every directory from ``/`` down to ``publishDir`` is opened with O_NOFOLLOW
    relative to the one above it (so a directory the agent replaced with a
    symlink is refused, not followed), and each file is written and renamed
    relative to the last descriptor.
    """
    uid = os.getuid()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    if not pub.is_absolute():
        raise ConfigError("publishDir must be an absolute path")
    parent = os.open("/", flags)
    try:
        for part in pub.parent.parts[1:]:
            child = os.open(part, flags, dir_fd=parent)
            os.close(parent)
            parent = child
    except OSError:
        os.close(parent)
        raise ConfigError(
            "publishDir's parents must be directories, none of them a symlink"
        ) from None
    try:
        if os.fstat(parent).st_uid != uid:
            raise ConfigError("publishDir's parent must be owned by this user")
        try:
            fd = os.open(pub.name, flags, dir_fd=parent)
        except FileNotFoundError:
            os.mkdir(pub.name, 0o755, dir_fd=parent)
            fd = os.open(pub.name, flags, dir_fd=parent)
        except OSError:
            raise ConfigError("publishDir is a symlink or not a directory") from None
    finally:
        os.close(parent)
    try:
        if os.fstat(fd).st_uid != uid:
            raise ConfigError("publishDir must be owned by this user")
        os.fchmod(fd, 0o755)
        for name, text in files.items():
            tmp = f".{name}.{os.getpid()}.tmp"
            try:
                os.unlink(tmp, dir_fd=fd)  # a leftover, or something planted
            except FileNotFoundError:
                pass
            out = os.open(
                tmp,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o644,
                dir_fd=fd,
            )
            try:
                with os.fdopen(out, "w", encoding="utf-8") as fh:
                    fh.write(text)
                    fh.flush()
                    os.fsync(fh.fileno())
                    os.fchmod(fh.fileno(), 0o644)
                os.replace(tmp, name, src_dir_fd=fd, dst_dir_fd=fd)
            except BaseException:
                try:
                    os.unlink(tmp, dir_fd=fd)
                except OSError:
                    pass
                raise
    finally:
        os.close(fd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        now = now_utc()
        report = build(cfg, now)
        save(cfg, report, now)
    except (ConfigError, OSError) as exc:
        print(
            json.dumps({"event": "refused", "reason": str(exc)[:200]}), file=sys.stderr
        )
        return 2
    print(
        json.dumps(
            {
                "event": "report-written",
                "allGreen": report["allGreen"],
                "attention": len(report["attention"]),
                "ts": iso(now),
            }
        ),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
