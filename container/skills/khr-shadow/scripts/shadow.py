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
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge as judge_mod
from compare import DEFAULT_THRESHOLDS, decide, side_files
from diffnorm import DEFAULT_MAX_ALIGN_TOKENS, FileChange, render
from ericside import (
    discover_page,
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
from ourside import Limits, empty_side, scan_intake, scan_jobs, thread_of
from shadow_state import StateError, Store, verdict_fingerprint

SCRIPTS = Path(__file__).resolve().parent
# Bump on any change to what makes a verdict, beyond the code hash below.
POLICY_VERSION = 10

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
    "maxAlignTokens",
    "maxBundleBytes",
    "maxObjectBytes",
    "thresholds",
    "judge",
}
JUDGE_KEYS = {
    "enabled",
    "codex",
    "container",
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
    if "proseExtensions" in raw:
        raise ConfigError(
            "proseExtensions was removed: every file compares exactly, "
            "and re-wrapping goes to the judge"
        )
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
    codex = j.get("codex")
    if codex is not None and (
        not isinstance(codex, str) or not codex or codex.startswith("-")
    ):
        raise ConfigError("judge.codex must be the codex executable (a name or a path)")
    container = None
    if j.get("container") is not None:
        try:
            container = judge_mod.Container.from_config(j["container"])
        except ValueError as exc:
            raise ConfigError(str(exc)) from None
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
        "maxAlignTokens": _int(
            raw.get("maxAlignTokens", DEFAULT_MAX_ALIGN_TOKENS), "maxAlignTokens"
        ),
        "maxObjectBytes": _int(raw.get("maxObjectBytes", 4 << 30), "maxObjectBytes"),
        "thresholds": thresholds,
        "judge": {
            "enabled": bool(j.get("enabled", True)),
            "codex": codex,
            "container": container,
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
    """Everything a verdict depends on besides the two sides: settings and all the code.

    Every script in this directory is hashed (the coordinator decides judge
    input, completeness and acceptance too), plus ``POLICY_VERSION``.
    """
    code = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(SCRIPTS.glob("*.py"))
    }
    data = {
        "gitlab": cfg["gitlabUrl"],
        "sourceUserId": cfg["sourceUserId"],
        "sourceDeployment": cfg["sourceDeployment"],
        "thresholds": cfg["thresholds"],
        "projects": sorted(cfg["projects"]),
        "maxAlignTokens": cfg["maxAlignTokens"],
        "judge": {
            **{
                k: cfg["judge"][k]
                for k in ("codex", "configOverrides", "maxAttempts", "maxPromptBytes")
            },
            # The image decides the codex that judges; the rest is plumbing.
            "containerImage": cfg["judge"]["container"].image
            if cfg["judge"]["container"]
            else None,
        },
        "version": POLICY_VERSION,
        "code": code,
        # Both collection identities: a report never shows a verdict made
        # under another account, host, directory or limit as current.
        "sourceIdentity": source_identity(cfg, None),
        "ourIdentity": our_identity(cfg),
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


def _digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def source_identity(cfg: dict, thread: tuple[int, str, int] | None) -> str:
    """The source bot's collection identity: what its saved progress, cached
    reads and collected side are bound to."""
    return _digest(
        {
            "host": urllib.parse.urlsplit(cfg["gitlabUrl"]).netloc,
            "thread": list(thread) if thread else None,
            "sourceUserId": cfg["sourceUserId"],
            "sourceDeployment": cfg["sourceDeployment"],
            "limits": [cfg["maxPagesPerList"], cfg["maxDiffBytes"]],
            "version": POLICY_VERSION,
        }
    )


def our_identity(cfg: dict) -> str:
    """Our side's collection identity: where and how our results were read."""
    return _digest(
        {
            "jobsDir": str(cfg["jobsDir"]),
            "repoCacheDir": str(cfg["repoCacheDir"] or ""),
            "intakeStateDir": str(cfg["intakeStateDir"] or ""),
            "limits": [
                cfg["maxDiffBytes"],
                cfg["maxBundleBytes"],
                cfg["maxObjectBytes"],
            ],
            "version": POLICY_VERSION,
        }
    )


def identity_problems(cfg: dict, pair: dict) -> list[str]:
    """Sides collected under another identity than the current config's."""
    out = []
    ours, eric = pair.get("ours"), pair.get("eric")
    if ours is not None and ours.get("identity") != our_identity(cfg):
        out.append("ours")
    thread = pair.get("thread")
    if eric is not None and (
        thread is None
        or eric.get("identity") != source_identity(cfg, _thread_key(thread))
    ):
        out.append("eric")
    return out


class CachingGitLab:
    """GET through ``gl``, remembering every answer in ``cache`` and persisting it.

    A thread's MR, versions and compare reads run inside one of these, with the
    cache kept in the thread's progress row: when the request budget runs out
    half way, the next run replays the answers it already has and spends its
    budget only on what is still missing.
    """

    def __init__(self, gl: ReadOnlyGitLab, cache: dict[str, Any], persist) -> None:
        self.gl, self.cache, self.persist, self.host = gl, cache, persist, gl.host

    @staticmethod
    def _key(kind: str, path: str, params: dict | None, page: int = 0) -> str:
        return json.dumps([kind, path, sorted((params or {}).items()), page])

    def get(self, path: str, params: dict | None = None) -> Any:
        key = self._key("get", path, params)
        if key not in self.cache:
            self.cache[key] = self.gl.get(path, params)
            self.persist()
        return self.cache[key]

    def page(self, path: str, params: dict | None, page: int) -> tuple[list, int]:
        key = self._key("page", path, params, page)
        if key not in self.cache:
            self.cache[key] = list(self.gl.page(path, params, page))
            self.persist()
        items, nxt = self.cache[key]
        return items, nxt

    def paged(
        self, path: str, params: dict | None = None, max_pages: int | None = None
    ):
        page = 1
        for _ in range(max_pages or self.gl.max_pages):
            items, page = self.page(path, params, page)
            yield from items
            if not page:
                return
        raise GitLabError(
            f"more than {max_pages or self.gl.max_pages} pages from {path}"
        )


DISCOVER = ("discover",)


class Collector:
    def __init__(self, cfg: dict, store: Store, gl: ReadOnlyGitLab, log, refresh: bool):
        self.cfg, self.store, self.gl, self.log, self.refresh = (
            cfg,
            store,
            gl,
            log,
            refresh,
        )
        self.pairs = store.pairs()
        self.errors = 0

    def save(self, key: tuple[int, int]) -> None:
        self.store.save_pairs({key: self.pairs[key]})
        if self.pairs[key]["ours"] is None and self.pairs[key]["eric"] is None:
            del self.pairs[key]

    def load_ours(self) -> None:
        cfg = self.cfg
        ours: dict[tuple[int, int], dict] = {}
        if cfg["intakeStateDir"]:
            ours.update(scan_intake(cfg["intakeStateDir"]))
        lim = Limits(
            cfg["maxDiffBytes"],
            cfg["maxBundleBytes"],
            cfg["maxObjectBytes"],
        )
        tmp = _tmp_root(cfg)
        refused: dict[tuple[int, int], str] = {}
        unavailable = False
        try:
            jobs, refused = scan_jobs(
                cfg["jobsDir"], cfg["repoCacheDir"], lim, tmp, self.log
            )
            ours.update(jobs)
        except OSError as exc:  # jobsDir is not a plain directory (a symlink, a file)
            self.errors += 1
            unavailable = True
            self.log("jobs-unavailable", error=type(exc).__name__)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        ident = our_identity(cfg)
        # A job collected before that is now refused, missing or unreadable no
        # longer stands behind its stored snapshot: it becomes "invalid", and
        # the pair stays undecided (not final) until the job reads again.
        for key, pair in sorted(self.pairs.items()):
            prev_ours = pair["ours"]
            if key in ours or not prev_ours or not prev_ours.get("job"):
                continue
            reason = refused.get(key) or (
                "jobs directory unreadable" if unavailable else "job no longer present"
            )
            invalid = {
                **empty_side(prev_ours["job"], prev_ours["thread"], "invalid"),
                "state": "invalid",
                "reason": reason,
                "identity": ident,
            }
            if prev_ours != invalid:
                pair["ours"] = invalid
                self.save(key)
        for key, side in sorted(ours.items()):
            if key[0] not in cfg["projects"]:
                continue
            side["identity"] = ident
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
        """Serve every item once, round robin from after the last one finished.

        The items are discovery (when ``discoverSince`` is set) and every known
        thread. When the request budget runs out, the interrupted item keeps
        its persisted progress (notes, pages, and every MR, version and compare
        answer already fetched) and the next run starts with it. Each attempt
        therefore moves it forward, it finishes in a bounded number of runs,
        and the rotation then moves on: no item starves another.
        """
        cfg, store = self.cfg, self.store
        self.load_ours()
        projects = set(cfg["projects"])
        self.gl.set_budget(cfg["maxRequests"])
        threads = store.threads()
        order: list[tuple] = ([DISCOVER] if cfg["discoverSince"] else []) + sorted(
            t for t in threads if t[0] in projects
        )
        last = store.get_meta("collect-cursor")
        cursor = json.loads(last) if last else {}
        resume = tuple(cursor["resume"]) if cursor.get("resume") else None
        done = tuple(cursor["done"]) if cursor.get("done") else None
        if resume in order:
            start = order.index(resume)
        else:
            start = next((i + 1 for i, t in enumerate(order) if t == done), 0)
        try:
            for item in order[start:] + order[:start]:
                if item == DISCOVER:
                    self.discover(projects)
                else:
                    self.serve(item, store.threads()[item])
                done = item
                store.set_meta("collect-cursor", json.dumps({"done": item}))
        except BudgetExceeded:
            self.log("budget-reached", requests=self.gl.requests)
            # The interrupted item keeps its progress and the next run starts
            # with it, even when discovery has since added threads before it.
            store.set_meta("collect-cursor", json.dumps({"done": done, "resume": item}))
        self.log(
            "collected",
            pairs=len(self.pairs),
            requests=self.gl.requests,
            errors=self.errors,
        )
        return 1 if self.errors else 0

    def discover(self, projects: set[int]) -> None:
        """Read the source bot's comment events from the persisted page onwards.

        New events append at the end, so a finished pass keeps its last page
        and the next run starts there. Every known thread is read on its turn,
        so discovery only adds threads. The saved page is bound to the source
        identity, the project set and the window: any change starts again from
        page 1. ``--refresh`` starts a refresh traversal from page 1 and marks
        it in the saved state; a budget-limited refresh resumes it on the next
        ``--refresh`` run, and a new one starts only after it completed.
        """
        cfg, store = self.cfg, self.store
        raw = store.get_meta("discover")
        state = json.loads(raw) if raw else {}
        # Bound to the source identity and the project set: a project added
        # later may have events on pages already passed. --refresh restarts.
        ident = _digest(
            {"source": self.identity(None), "projects": sorted(cfg["projects"])}
        )
        if state.get("since") != cfg["discoverSince"] or state.get("identity") != ident:
            state = {
                "since": cfg["discoverSince"],
                "identity": ident,
                "page": 1,
                "refreshing": self.refresh,
            }
        elif self.refresh and not state.get("refreshing"):
            state.update(page=1, refreshing=True)
        found_new = 0
        try:
            for _ in range(cfg["maxPagesPerList"]):
                found, nxt = discover_page(
                    self.gl,
                    cfg["sourceUserId"],
                    cfg["discoverSince"],
                    projects,
                    state["page"],
                )
                threads = store.threads()
                fresh = {t for t in found if t not in threads}
                store.add_threads(fresh)
                found_new += len(fresh)
                if not nxt:
                    state["refreshing"] = False  # the traversal is complete
                    break
                state["page"] = nxt
                store.set_meta("discover", json.dumps(state))
            store.set_meta("discover", json.dumps(state))
            self.log("discovered", threads=found_new, page=state["page"])
        except BudgetExceeded:
            store.set_meta("discover", json.dumps(state))
            raise
        except (GitLabError, KeyError, TypeError, ValueError) as exc:
            self.errors += 1
            self.log("discover-error", status=getattr(exc, "status", None))

    def serve(self, thread: tuple[int, str, int], row: dict) -> None:
        cfg = self.cfg
        tdict = thread_of(*thread)
        notes_path = thread_path(tdict) + "/notes"
        keys = [k for k, p in self.pairs.items() if _thread_key(p["thread"]) == thread]
        progress = row["progress"]
        ident = self.identity(thread)
        try:
            # Progress (notes read, cached GET answers) belongs to one source
            # identity and collection policy; anything else, or --refresh,
            # starts over. Every thread is read in full on its turn: a newest-id
            # probe cannot see an edited or deleted reply.
            if (
                progress is None
                or progress.get("identity") != ident
                or (self.refresh and not progress.get("refreshed"))
            ):
                progress = _fresh_progress(ident)
                progress["refreshed"] = self.refresh
                self.store.set_thread(thread, progress)
            uid = cfg["sourceUserId"]
            progress["notes"] = [
                n for n in progress["notes"] if n.get("authorId") == uid
            ]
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
                    progress["fetch"] = {}
                self.store.set_thread(thread, progress)
            cache = progress.get("fetch") or {}  # cached GET answers of the MR reads
            progress["fetch"] = cache
            gl = CachingGitLab(
                self.gl,
                cache,
                lambda: self.store.set_thread(thread, progress),
            )
            found, ignored = group_replies(
                progress["notes"], tdict, cfg["sourceDeployment"]
            )
            # Phase A, before any artifact read: parse every request's replies
            # and drop each stored side whose reply evidence changed, for all
            # pairs of the thread at once. A budget stop in phase B can then
            # never leave a verdict standing on evidence already superseded.
            sides = {n: summarize_replies(found[n], self.gl.host, tdict) for n in found}
            digests = {n: reply_digest(side) for n, side in sides.items()}
            for key in keys:
                if (
                    key[1] not in found
                    and key in self.pairs
                    and self.pairs[key]["eric"] is not None
                ):
                    self.pairs[key]["eric"] = None
                    self.save(key)
            for note_id in sorted(found):
                self.invalidate_if_changed(
                    (thread[0], note_id), digests[note_id], sides[note_id]
                )
            # Phase B: read the artifacts, one request at a time.
            for note_id in sorted(found):
                self.serve_pair(gl, thread, note_id, sides[note_id], digests[note_id])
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
            # The thread's current source evidence could not be read or parsed
            # in full, so no earlier snapshot from it still stands: each pair's
            # source side becomes "invalid" (undecided, not final), and the
            # next run reads the thread afresh.
            reason = f"source thread unreadable ({type(exc).__name__})"
            for key, pair in sorted(self.pairs.items()):
                if _thread_key(pair["thread"]) != thread or pair["eric"] is None:
                    continue
                invalid = {
                    "state": "invalid",
                    "reason": reason,
                    "outcome": None,
                    "identity": ident,
                }
                if pair["eric"] != invalid:
                    pair["eric"] = invalid
                    self.save(key)
            self.store.set_thread(thread, None)

    def identity(self, thread: tuple[int, str, int] | None) -> str:
        return source_identity(self.cfg, thread)

    def evidence_key(self, thread, side: dict, ours: dict) -> str:
        """What the fetched MR evidence was read for: any change reads it again."""
        cfg = self.cfg
        data = {
            "host": self.gl.host,
            "thread": list(thread),
            "sourceUserId": cfg["sourceUserId"],
            "sourceDeployment": cfg["sourceDeployment"],
            "sourceKey": side.get("sourceKey"),
            "replyNoteIds": side.get("replyNoteIds"),
            "replyAt": side.get("replyAt"),
            "ackAt": side.get("ackAt"),
            "triggerAt": ours.get("noteCreatedAt"),
            "mrs": side.get("mrs"),
            "limits": [cfg["maxPagesPerList"], cfg["maxDiffBytes"]],
            "version": POLICY_VERSION,
        }
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    def invalidate_if_changed(self, key: tuple[int, int], digest: str, side) -> None:
        """Mark the stored source side invalid when its reply evidence changed.

        What the fetched artifacts were (``mrs``, ``repos`` under their
        ``evidenceKey``) is kept aside, so unchanged artifacts need not be
        read again; it never counts as evidence.
        """
        pair = self.pairs.get(key)
        prev = pair["eric"] if pair else None
        if prev is None or prev.get("replyDigest") == digest:
            return
        cache = prev.get("artifacts") or (
            {k: prev.get(k) for k in ("evidenceKey", "mrs", "repos")}
            if prev.get("evidenceKey")
            else None
        )
        pair["eric"] = {
            "state": "invalid",
            "reason": "a newer or edited source reply is still being read",
            "outcome": None,
            "replyNoteIds": side["replyNoteIds"],
            "identity": prev.get("identity"),
            "artifacts": cache,
        }
        self.save(key)

    def serve_pair(self, gl, thread, note_id: int, side: dict, digest: str) -> None:
        cfg = self.cfg
        key = (thread[0], note_id)
        pair = self.pairs.get(key) or {
            "thread": thread_of(*thread),
            "ours": None,
            "eric": None,
        }
        ours, prev = pair["ours"], pair["eric"]
        if side["outcome"] == "changed" and ours and ours.get("outcome") == "changed":
            evidence = self.evidence_key(thread, side, ours)
            known = (prev or {}).get("artifacts") or prev or {}
            if not self.refresh and known.get("evidenceKey") == evidence:
                side.update(mrs=known["mrs"], repos=known["repos"])
            else:
                fetch_mr_changes(
                    gl,
                    side,
                    ours.get("noteCreatedAt"),
                    cfg["sourceUserId"],
                    cfg["maxPagesPerList"],
                    cfg["maxDiffBytes"],
                )
            side["evidenceKey"] = evidence
        side["identity"] = source_identity(cfg, thread)
        side["replyDigest"] = digest
        pair["eric"] = side
        self.pairs[key] = pair
        self.save(key)


def reply_digest(side: dict) -> str:
    """A digest of everything parsed from a request's replies (no artifacts).

    Any edit to a reply (its text included, through a hash), a new reply, or a
    change in what the reply says (kind, outcome, tests, conflicts, MR links
    and actions) changes it.
    """
    data = {k: side.get(k) for k in (
        "state", "kind", "sourceKey", "replyNoteIds", "ackAt", "replyAt",
        "outcome", "tests", "conflicts", "mrs", "foreignLinks",
    )}  # fmt: skip
    data["body"] = hashlib.sha256((side.get("note") or "").encode()).hexdigest()
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _fresh_progress(identity: str) -> dict[str, Any]:
    return {
        "identity": identity,
        "phase": "notes",
        "page": 1,
        "maxId": 0,
        "notes": [],
        "fetch": {},
    }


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
    conflicts = list(dims.get("conflicts") or [])
    incomplete = incomplete or bool(conflicts)
    data["incompleteEvidence"] = sorted(
        (dims.get("incomplete") or []) + (dims.get("opaque") or []) + conflicts
    )
    return data, incomplete


def compare(cfg: dict, store: Store, log, use_judge: bool) -> int:
    pairs, verdicts = store.pairs(), store.verdicts()
    jcfg = cfg["judge"]
    policy = policy_digest(cfg)
    container = jcfg["container"]
    command = judge_mod.codex_command(
        judge_mod.CONTAINER_CODEX if container else (jcfg["codex"] or "codex")
    )
    mode_problem = judge_mod.mode_problem(jcfg["codex"], container)
    gate: judge_mod.Gate | None = (
        None  # checked once, before the batch's first judgment
    )
    for key, pair in sorted(pairs.items()):
        if key[0] not in cfg["projects"]:
            continue  # outside the configured allow-list: neither compared nor reported
        fp = verdict_fingerprint(pair["fingerprint"], policy)
        prev = verdicts.get(key)
        stale = identity_problems(cfg, pair)
        if prev and prev["final"] and prev["fingerprint"] == fp and not stale:
            continue
        invalid = [
            (name, side.get("reason"))
            for name, side in (("our", pair.get("ours")), ("source", pair.get("eric")))
            if side and side.get("state") == "invalid"
        ]
        if not stale and invalid:
            store.save_verdict(
                key,
                {
                    "fingerprint": fp,
                    "status": "undecided",
                    "source": "script",
                    "dimensions": {"invalid": {n: r for n, r in invalid}},
                    "reasons": [
                        f"{n}-side-invalid: {r}; its earlier result no longer stands"
                        for n, r in invalid
                    ],
                    "judgeAttempts": 0,
                    "judgeError": None,
                    "final": False,
                },
            )
            log("compared", project=key[0], note=key[1], status="undecided")
            continue
        if stale:
            # A side collected under another source or our-side identity (a
            # changed account, host, deployment, directory or limit) decides
            # nothing until it is collected again under the current one.
            store.save_verdict(
                key,
                {
                    "fingerprint": fp,
                    "status": "undecided",
                    "source": "script",
                    "dimensions": {"identityChanged": stale},
                    "reasons": [
                        "identity-changed: "
                        + ", ".join(stale)
                        + " collected under another configuration; collect again"
                    ],
                    "judgeAttempts": 0,
                    "judgeError": None,
                    "final": False,
                },
            )
            log("compared", project=key[0], note=key[1], status="undecided")
            continue
        status, dims, reasons = decide(
            pair["ours"],
            pair["eric"],
            cfg["thresholds"],
            cfg["maxAlignTokens"],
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
            wants_judge = (
                use_judge and jcfg["enabled"] and attempts < jcfg["maxAttempts"]
            )
            if wants_judge and gate is None:
                gate = (
                    judge_mod.Gate(False, mode_problem, [], [])
                    if mode_problem
                    else judge_mod.check_capabilities(
                        jcfg["codex"] or "",
                        jcfg["configOverrides"],
                        jcfg["envPassthrough"],
                        container=container,
                    )
                )
                log("judge-gate", ok=gate.ok, reason=gate.reason)
            if wants_judge and gate is not None and not gate.ok:
                # Fail closed: no judgment, no attempt spent, the pair stays open.
                verdict.update(
                    judgeError="judge-capabilities",
                    reasons=reasons + [f"judge-capabilities: {gate.reason}"],
                    final=False,
                )
                wants_judge = False
            if wants_judge:
                data, incomplete = _judge_input(cfg, pair, dims)
                result = judge_mod.run_judge(
                    command,
                    judge_mod.build_request(data),
                    jcfg["timeoutSeconds"],
                    jcfg["configOverrides"],
                    jcfg["envPassthrough"],
                    container=container,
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
            if verdict["status"] == "undecided" and verdict["judgeError"] not in (
                None,
                "judge-capabilities",
            ):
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


def build_report(store: Store, policy: str, projects: list[int]) -> dict[str, Any]:
    pairs, verdicts = store.pairs(), store.verdicts()
    rows, counts = [], {s: 0 for s in STATUSES}
    for key, pair in sorted(pairs.items()):
        if key[0] not in projects:
            continue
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
    report = build_report(store, policy_digest(cfg), cfg["projects"])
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
    report = build_report(store, policy_digest(cfg), cfg["projects"])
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
