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
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge as judge_mod
from compare import DEFAULT_THRESHOLDS, decide, side_files
from diffnorm import FileChange, render
from ericside import (
    discover_threads,
    fetch_mr_changes,
    group_replies,
    source_notes,
    summarize_replies,
    thread_path,
)
from khrread import (
    BudgetExceeded,
    GitLabError,
    ReadOnlyError,
    ReadOnlyGitLab,
)
from ourside import Limits, scan_intake, scan_jobs, thread_of
from shadow_state import StateError, Store, fingerprint, verdict_fingerprint

SCRIPTS = Path(__file__).resolve().parent
POLICY_CODE = (
    "compare.py",
    "diffnorm.py",
    "markers.py",
    "ericside.py",
    "ourside.py",
    "judge.py",
)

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
    "maxBundleBytes",
    "maxObjectBytes",
    "proseExtensions",
    "thresholds",
    "judge",
}
JUDGE_KEYS = {
    "enabled",
    "command",
    "timeoutSeconds",
    "maxAttempts",
    "maxPromptBytes",
    "configOverrides",
    "envPassthrough",
}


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
    overrides = j.get("configOverrides", [])
    if not isinstance(overrides, list) or not all(
        isinstance(o, str) and re.fullmatch(r"[A-Za-z0-9_.]+=.+", o) for o in overrides
    ):
        raise ConfigError("judge.configOverrides must be a list of key=value strings")
    passthrough = j.get("envPassthrough", [])
    if not isinstance(passthrough, list) or not all(
        isinstance(v, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v)
        for v in passthrough
    ):
        raise ConfigError("judge.envPassthrough must be a list of variable names")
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
        "maxBundleBytes": _int(raw.get("maxBundleBytes", 1 << 30), "maxBundleBytes"),
        "maxObjectBytes": _int(raw.get("maxObjectBytes", 4 << 30), "maxObjectBytes"),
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
            "configOverrides": overrides,
            "envPassthrough": passthrough,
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


# --- policy --------------------------------------------------------------------


def policy_digest(cfg: dict) -> str:
    """Everything a verdict depends on besides the two sides: settings and comparison code."""
    code = {
        name: hashlib.sha256((SCRIPTS / name).read_bytes()).hexdigest()
        for name in POLICY_CODE
    }
    data = {
        "gitlab": cfg["gitlabUrl"],
        "sourceUserId": cfg["sourceUserId"],
        "sourceDeployment": cfg["sourceDeployment"],
        "thresholds": cfg["thresholds"],
        "proseExtensions": cfg["proseExtensions"],
        "judge": {
            k: cfg["judge"][k]
            for k in ("command", "configOverrides", "maxAttempts", "maxPromptBytes")
        },
        "code": code,
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


# --- collect -------------------------------------------------------------------


def _thread_key(thread: dict[str, Any]) -> tuple[int, str, int]:
    return (int(thread["projectId"]), str(thread["kind"]), int(thread["iid"]))


def _tmp_root(cfg: dict) -> Path:
    tmp = cfg["stateDir"] / "tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(mode=0o700)
    return tmp


class Collector:
    def __init__(self, cfg: dict, store: Store, gl: ReadOnlyGitLab, log, refresh: bool):
        self.cfg, self.store, self.gl, self.log, self.refresh = (
            cfg,
            store,
            gl,
            log,
            refresh,
        )
        self.policy = policy_digest(cfg)
        self.pairs = store.pairs()
        self.verdicts = store.verdicts()
        self.errors = 0

    def settled(self, key: tuple[int, int]) -> bool:
        v, p = self.verdicts.get(key), self.pairs[key]
        fp = verdict_fingerprint(fingerprint(p["ours"], p["eric"]), self.policy)
        return bool(v and v["final"] and v["fingerprint"] == fp)

    def save(self, key: tuple[int, int]) -> None:
        self.store.save_pairs({key: self.pairs[key]})
        if self.pairs[key]["ours"] is None and self.pairs[key]["eric"] is None:
            del self.pairs[key]

    def load_ours(self) -> None:
        cfg = self.cfg
        ours: dict[tuple[int, int], dict] = {}
        if cfg["intakeStateDir"]:
            ours.update(scan_intake(cfg["intakeStateDir"]))
        lim = Limits(cfg["maxDiffBytes"], cfg["maxBundleBytes"], cfg["maxObjectBytes"])
        tmp = _tmp_root(cfg)
        try:
            ours.update(
                scan_jobs(cfg["jobsDir"], cfg["repoCacheDir"], lim, tmp, self.log)
            )
        except OSError as exc:  # jobsDir is not a plain directory (a symlink, a file)
            self.errors += 1
            self.log("jobs-unavailable", error=type(exc).__name__)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        for key, side in sorted(ours.items()):
            if key[0] not in cfg["projects"]:
                continue
            prev = self.pairs.get(key)
            if prev and prev["ours"] == side:
                continue
            self.pairs[key] = {
                "thread": side["thread"],
                "ours": side,
                "eric": prev["eric"] if prev else None,
            }
            self.save(key)
        self.store.add_threads({_thread_key(p["thread"]) for p in self.pairs.values()})

    def run(self) -> int:
        cfg, store = self.cfg, self.store
        self.load_ours()
        threads = store.threads()
        dirty: set[tuple[int, str, int]] = set()
        projects = set(cfg["projects"])
        self.gl.set_budget(cfg["maxRequests"])
        order: list[tuple[int, str, int]] = []
        current = None
        try:
            if cfg["discoverSince"]:
                try:
                    found = discover_threads(
                        self.gl,
                        cfg["sourceUserId"],
                        cfg["discoverSince"],
                        projects,
                        cfg["maxPagesPerList"],
                    )
                    new = {t for t in found if t not in threads}
                    store.add_threads(new)
                    threads = store.threads()
                    dirty = {
                        t for t, nid in found.items() if nid > threads[t]["cursor"]
                    }
                    self.log("discovered", threads=len(new), dirty=len(dirty))
                except GitLabError as exc:
                    if isinstance(exc, BudgetExceeded):
                        raise
                    self.errors += 1
                    self.log("discover-error", status=exc.status)
            order = sorted(t for t in threads if t[0] in projects)
            last = store.get_meta("collect-cursor")
            last_t = tuple(json.loads(last)) if last else None
            start = next((i + 1 for i, t in enumerate(order) if t == last_t), 0)
            for thread in order[start:] + order[:start]:
                current = thread
                self.serve(thread, threads[thread], thread in dirty)
                store.set_meta("collect-cursor", json.dumps(thread))
            current = None
        except BudgetExceeded:
            self.log("budget-reached", requests=self.gl.requests)
            if current is not None:
                i = order.index(current)
                store.set_meta("collect-cursor", json.dumps(order[i - 1]))
        self.log(
            "collected",
            pairs=len(self.pairs),
            requests=self.gl.requests,
            errors=self.errors,
        )
        return 1 if self.errors else 0

    def serve(self, thread: tuple[int, str, int], row: dict, dirty: bool) -> None:
        cfg = self.cfg
        tdict = thread_of(*thread)
        notes_path = thread_path(tdict) + "/notes"
        keys = [k for k, p in self.pairs.items() if _thread_key(p["thread"]) == thread]
        progress = row["progress"]
        try:
            if progress is None:
                if (
                    keys
                    and not self.refresh
                    and not dirty
                    and all(self.settled(k) for k in keys)
                ):
                    items, _ = self.gl.page(
                        notes_path, {"sort": "desc", "order_by": "created_at"}, 1
                    )
                    newest = max((int(n["id"]) for n in items), default=0)
                    if newest <= row["cursor"]:
                        return
                progress = {"phase": "notes", "page": 1, "maxId": 0, "notes": []}
                self.store.set_thread(thread, progress)
            while progress["phase"] == "notes":
                if progress["page"] > cfg["maxPagesPerList"]:
                    raise GitLabError("too many note pages")
                items, nxt = self.gl.page(
                    notes_path,
                    {"sort": "asc", "order_by": "created_at"},
                    progress["page"],
                )
                progress["maxId"] = max(
                    [progress["maxId"], *(int(n["id"]) for n in items)]
                )
                seen = {n["id"] for n in progress["notes"]}
                progress["notes"] += [
                    n
                    for n in source_notes(items, cfg["sourceUserId"])
                    if n["id"] not in seen
                ]
                if nxt:
                    progress["page"] = nxt
                else:
                    progress["phase"] = "diffs"
                self.store.set_thread(thread, progress)
            found, ignored = group_replies(
                progress["notes"], tdict, cfg["sourceDeployment"]
            )
            for note_id in sorted(found):
                self.serve_pair(thread, tdict, note_id, found[note_id])
            for key in keys:
                if (
                    key[1] not in found
                    and key in self.pairs
                    and self.pairs[key]["eric"] is not None
                ):
                    self.pairs[key]["eric"] = None
                    self.save(key)
            self.store.set_thread(thread, None, cursor=progress["maxId"])
            self.log(
                "thread-read",
                project=thread[0],
                kind=thread[1],
                iid=thread[2],
                requests=len(found),
                ignored=ignored,
            )
        except BudgetExceeded:
            raise
        except (GitLabError, KeyError, TypeError, ValueError) as exc:
            self.errors += 1
            self.log(
                "thread-error",
                project=thread[0],
                kind=thread[1],
                iid=thread[2],
                status=getattr(exc, "status", None),
                error=type(exc).__name__,
            )

    def serve_pair(self, thread, tdict, note_id: int, replies) -> None:
        cfg = self.cfg
        key = (thread[0], note_id)
        side = summarize_replies(replies, self.gl.host)
        pair = self.pairs.get(key) or {"thread": tdict, "ours": None, "eric": None}
        ours, prev = pair["ours"], pair["eric"]
        if side["outcome"] == "changed" and ours and ours.get("outcome") == "changed":
            # The fetch limits are part of what was read: a changed limit reads again.
            limits = [cfg["maxPagesPerList"], cfg["maxDiffBytes"]]
            reuse = (
                not self.refresh
                and prev is not None
                and prev.get("fetched") == limits
                and prev.get("replyNoteIds") == side["replyNoteIds"]
            )
            if reuse:
                side.update(mrs=prev["mrs"], repos=prev["repos"], fetched=limits)
            else:
                fetch_mr_changes(
                    self.gl,
                    side,
                    ours.get("noteCreatedAt"),
                    cfg["sourceUserId"],
                    cfg["maxPagesPerList"],
                    cfg["maxDiffBytes"],
                )
                side["fetched"] = limits
        pair["eric"] = side
        self.pairs[key] = pair
        self.save(key)


def collect(cfg: dict, store: Store, gl: ReadOnlyGitLab, log, refresh: bool) -> int:
    return Collector(cfg, store, gl, log, refresh).run()


# --- compare -------------------------------------------------------------------


def _judge_input(cfg: dict, pair: dict, dims: dict) -> tuple[dict, bool]:
    """The judge's data, and whether any of it is incomplete or truncated."""
    cap = cfg["judge"]["maxPromptBytes"]
    incomplete = bool(dims.get("incomplete") or dims.get("opaque"))
    data: dict[str, Any] = {}
    for name, side in (("resultA", pair["ours"]), ("resultB", pair["eric"])):
        diff, cut = render(side_files(side), cap // 3)
        note = str(side.get("note") or "")
        note_cut = len(note) > cap // 8
        incomplete = incomplete or cut or note_cut
        data[name] = {
            "outcome": side.get("outcome"),
            "tests": side.get("tests"),
            "diff": diff,
            "diffTruncated": cut,
            "reply": note[: cap // 8],
            "replyTruncated": note_cut,
        }
    data["incompleteEvidence"] = sorted(
        (dims.get("incomplete") or []) + (dims.get("opaque") or [])
    )
    return data, incomplete


def compare(cfg: dict, store: Store, log, use_judge: bool) -> int:
    pairs, verdicts = store.pairs(), store.verdicts()
    jcfg = cfg["judge"]
    policy = policy_digest(cfg)
    for key, pair in sorted(pairs.items()):
        fp = verdict_fingerprint(pair["fingerprint"], policy)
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
            same_fp = bool(prev and prev["fingerprint"] == fp)
            attempts = prev["judgeAttempts"] if same_fp else 0
            verdict["judgeAttempts"] = attempts
            verdict["judgeError"] = prev["judgeError"] if same_fp else None
            if use_judge and jcfg["enabled"] and attempts < jcfg["maxAttempts"]:
                data, incomplete = _judge_input(cfg, pair, dims)
                result = judge_mod.run_judge(
                    jcfg["command"],
                    judge_mod.build_prompt(data),
                    jcfg["timeoutSeconds"],
                    jcfg["configOverrides"],
                    jcfg["envPassthrough"],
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
                judged = {**dims, "scriptReasons": reasons}
                if result.verdict == "different" or (
                    result.verdict == "same" and not incomplete
                ):
                    verdict.update(
                        status=f"codex-judged-{result.verdict}",
                        source="codex",
                        reasons=result.reasons,
                        dimensions=judged,
                        final=True,
                    )
                elif result.verdict in ("same", "unsure"):
                    note = (
                        "judge: same, refused because its input was incomplete"
                        if result.verdict == "same"
                        else "judge: unsure"
                    )
                    verdict.update(
                        source="codex",
                        reasons=reasons + [note] + result.reasons,
                        dimensions=judged,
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
    out = []
    for repo, entry in sorted((side.get("repos") or {}).items()):
        for path, data in sorted((entry.get("files") or {}).items()):
            change = FileChange.from_json(data)
            added, removed = change.counts()
            out.append(
                {
                    "repo": repo,
                    "path": path,
                    "op": change.op,
                    "added": added,
                    "removed": removed,
                    "opaque": change.opaque,
                }
            )
    return out


def _side_view(side: dict | None, fields: tuple[str, ...]) -> dict[str, Any] | None:
    if side is None:
        return None
    view = {f: side.get(f) for f in fields}
    view["repos"] = {
        repo: {
            k: entry.get(k) for k in ("base", "head", "source", "complete", "reason")
        }
        for repo, entry in sorted((side.get("repos") or {}).items())
    }
    view["files"] = _file_summary(side)
    return view


OUR_FIELDS = ("state", "job", "rawStatus", "outcome", "reason", "tests")
ERIC_FIELDS = (
    "state",
    "kind",
    "sourceKey",
    "replyNoteIds",
    "outcome",
    "tests",
    "mrs",
    "foreignLinks",
)


def build_report(store: Store, policy: str) -> dict[str, Any]:
    pairs, verdicts = store.pairs(), store.verdicts()
    rows, counts = [], {s: 0 for s in STATUSES}
    for key, pair in sorted(pairs.items()):
        v = verdicts.get(key)
        fp = verdict_fingerprint(pair["fingerprint"], policy)
        current = v is not None and v["fingerprint"] == fp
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
            for repo, r in side["repos"].items():
                if not r.get("complete"):
                    lines.append(f"  - `{repo}` incomplete: {r.get('reason')}")
            for f in side["files"]:
                lines.append(
                    f"  - `{f['repo']}: {f['path']}` {f['op']} +{f['added']} -{f['removed']}"
                    + (f" (not text: {f['opaque']})" if f["opaque"] else "")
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
    report = build_report(store, policy_digest(cfg))
    data = json.dumps(report, indent=2, sort_keys=True) + "\n"
    _write_private(cfg["reportDir"], "shadow-report.json", data)
    _write_private(cfg["reportDir"], "shadow-report.md", render_markdown(report))
    log(
        "report-written",
        pairs=len(report["pairs"]),
        **{k: v for k, v in report["counts"].items() if v},
    )
    return 0


def status(cfg: dict, store: Store, out: TextIO) -> int:
    report = build_report(store, policy_digest(cfg))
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
                    return status(cfg, store, out)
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
