"""khr-ops supervisor: runs inside the khr-ops container, as its main process.

    python3 -I supervisor.py --config <ops.json> run
    python3 -I supervisor.py --config <ops.json> intake -- <intake args>

Before anything starts, ``preflight`` checks the environment each child will
get: its ``HTTPS_PROXY`` points at the khr gateway (``gateway.host`` and
``gateway.port`` in the ops config), ``NO_PROXY`` does not send GitLab around
it, ``SSL_CERT_FILE`` (the gateway CA) is a non-empty file, the judge's proxy
points at the same gateway, and no config of the mode sets ``directGitLab``.
If anything is wrong it exits 3 and starts nothing (intake, khr-shadow or the
judge).

``run`` keeps two children going:

- **intake**: ``khr-intake poll`` with the active mode's intake config, for as
  long as the container lives. It is restarted after an exit, with a backoff
  (a refusal, exit 2, waits ten minutes).
- **report**: every ``reportEverySeconds``, ``khr-supervise``'s report run with
  the active mode's report config. In shadow mode that run also runs the
  khr-shadow comparison (and its Codex judge, a codex subprocess in this same
  container). In production mode the report config names no khr-shadow config,
  and nothing here starts one.

The two are independent: a report run that fails, hangs (killed at
``reportTimeoutSeconds``) or cannot start never stops, restarts or delays
intake.

Each child gets an environment built from an allowlist, never the container's
own: intake gets ``KHR_INTAKE_PROXY`` as its only proxy; the shadow report run
gets the same proxy for khr-shadow's GitLab reads plus ``KHR_SHADOW_JUDGE_PROXY``
for the judge, and a fresh empty ``CODEX_HOME``; the production report run gets
no proxy at all. A proxy variable that docker put into the container (for
example from the client's ``proxies`` config) reaches no child.

After each report run, whatever it left behind is killed: the judge runs codex
in a session of its own, which a kill of the report's process group misses.

The supervisor writes ``<opsDir>/run/status.json`` (mode 0600): the intake
child's state and restarts in the last 24 hours, and the last report run. The
report reads it as its service section. Proxy values are never logged.

``intake`` runs one intake command (for example ``poll --dry-run``) with the
intake child's environment, then exits with its code.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import deque
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import opsconfig

DEFAULT_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
INTAKE_MIN_BACKOFF = 10
INTAKE_MAX_BACKOFF = 600
INTAKE_REFUSED_BACKOFF = 600
INTAKE_HEALTHY_AFTER = 600
STOP_GRACE = 20
STATUS_EVERY = 30
# The exit code of a preflight refusal: the unit does not restart on it.
PREFLIGHT_EXIT = 3
# The only judge.configOverrides keys allowed in khr-ops: model settings, and
# the endpoint. The judge's no-tools capability gate is the barrier between it
# and everything a process in khr-ops can reach (the install's data/, with the
# host's ncl socket), so no override that could change what the judge may do is
# accepted. `openai_base_url` only says where codex sends its model requests
# (codex does not read OPENAI_BASE_URL), and the judge's gateway identity
# reaches the inference host and nothing else.
JUDGE_OVERRIDE_KEYS = frozenset(
    {
        "model",
        "model_reasoning_effort",
        "model_reasoning_summary",
        "model_verbosity",
        "openai_base_url",
    }
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def log(event: str, **fields: Any) -> None:
    print(
        json.dumps({"event": event, "ts": iso(now_utc()), **fields}, sort_keys=True),
        file=sys.stderr,
        flush=True,
    )


# --- environments -----------------------------------------------------------------


def base_env(cfg: dict, environ: dict[str, str]) -> dict[str, str]:
    env = {k: environ[k] for k in ("LANG", "LC_ALL") if environ.get(k)}
    env["PATH"] = environ.get("PATH") or DEFAULT_PATH
    env["HOME"] = opsconfig.CONTAINER_HOME
    env["TMPDIR"] = opsconfig.CONTAINER_TMP
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["SSL_CERT_FILE"] = str(cfg["caFile"])
    return env


def intake_env(cfg: dict, environ: dict[str, str]) -> dict[str, str] | None:
    """Intake's environment; None when its proxy URL is missing."""
    proxy = environ.get(opsconfig.INTAKE_PROXY)
    if not proxy:
        return None
    env = base_env(cfg, environ)
    env["HTTPS_PROXY"] = env["https_proxy"] = proxy
    return env


def report_env(
    cfg: dict, environ: dict[str, str], codex_home: Path | None
) -> dict[str, str]:
    env = base_env(cfg, environ)
    if cfg["mode"] != "shadow":
        # Production: the report reads local state only. No proxy, no judge.
        return env
    proxy = environ.get(opsconfig.INTAKE_PROXY)
    if proxy:
        # khr-shadow reads GitLab with the khr-intake identity (GET only).
        env["HTTPS_PROXY"] = env["https_proxy"] = proxy
    judge = environ.get(opsconfig.JUDGE_PROXY)
    if judge:
        env[opsconfig.JUDGE_PROXY] = judge
    env["CODEX_CA_CERTIFICATE"] = str(cfg["caFile"])
    if codex_home is not None:
        env["CODEX_HOME"] = str(codex_home)
    for name in cfg["envPassthrough"]:
        if name in environ:
            env[name] = environ[name]
    return env


# --- preflight --------------------------------------------------------------------


def read_json(path: Path) -> dict | None:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def preflight(
    cfg: dict, environ: Mapping[str, str], intake_only: bool = False
) -> list[str]:
    """Why nothing may start, or []. Never quotes a proxy URL (a credential).

    Checks the environment each child would get, built the same way, with
    khr-intake's gateway guard and the gateway's (host, port) from the config.
    """
    gl = opsconfig.gitlab_read()
    expect = opsconfig.expect(cfg)
    active = cfg["active"]
    shadow = cfg["mode"] == "shadow" and not intake_only
    problems: list[str] = []
    docs: dict[str, dict] = {}
    names = {"intake": active["intakeConfig"]}
    if shadow:
        names["khr-shadow"] = active["shadowConfig"]
        names["report"] = active["reportConfig"]
    for what, path in names.items():
        doc = read_json(path)
        if doc is None:
            problems.append(f"cannot read the {what} config")
            continue
        docs[what] = doc
        if what != "report" and doc.get("directGitLab", False) is not False:
            problems.append(f"the {what} config sets directGitLab (tests only)")

    def gitlab(what: str) -> str:
        url = docs.get(what, {}).get("gitlabUrl")
        return url if isinstance(url, str) else ""

    env = intake_env(cfg, environ)
    if env is None:
        problems.append(f"intake: {opsconfig.INTAKE_PROXY} is not set")
    else:
        problems += [
            f"intake: {p}" for p in gl.gateway_problems(env, gitlab("intake"), expect)
        ]
    if shadow:
        renv = report_env(cfg, environ, None)
        problems += [
            f"khr-shadow: {p}"
            for p in gl.gateway_problems(renv, gitlab("khr-shadow"), expect)
        ]
        judge = docs.get("khr-shadow", {}).get("judge") or {}
        # Checked even with the judge off: an in-place edit of the mounted
        # config could turn it on without a restart.
        overrides = judge.get("configOverrides", []) if isinstance(judge, dict) else []
        for item in overrides if isinstance(overrides, list) else ["?"]:
            key = str(item).split("=", 1)[0].strip()
            if key not in JUDGE_OVERRIDE_KEYS:
                problems.append(
                    f"judge: configOverrides may set only {sorted(JUDGE_OVERRIDE_KEYS)}, "
                    f"not {key[:60]!r} (it could give the judge a tool)"
                )
        codex = judge.get("codex", "codex") if isinstance(judge, dict) else None
        if not isinstance(codex, str) or not codex or "/" in codex:
            problems.append("judge: codex must be the image's codex (a bare name)")
        on = isinstance(judge, dict) and judge.get("enabled", True) is not False
        if on and docs.get("report", {}).get("shadowJudge") is True:
            problem = gl.proxy_problem(
                environ.get(opsconfig.JUDGE_PROXY), opsconfig.JUDGE_PROXY, expect
            )
            if problem:
                problems.append(f"judge: {problem}")
    return problems


# --- leftovers of a report run ----------------------------------------------------


def in_container() -> bool:
    """Inside the khr-ops container: docker's marker, under docker's --init."""
    return Path("/.dockerenv").is_file() and os.getppid() == 1


def container_procs() -> list[tuple[int, int]]:
    """(pid, process group) of each live process in this PID namespace."""
    found = []
    try:
        entries = os.listdir("/proc")
    except OSError:
        return found
    for entry in entries:
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat", "rb") as fh:
                data = fh.read().decode("ascii", "replace")
        except OSError:
            continue
        # pid (comm) state ppid pgrp ...; comm may hold spaces and parentheses.
        fields = data[data.rfind(")") + 2 :].split()
        if len(fields) < 3 or fields[0] in ("Z", "X") or not fields[2].isdigit():
            continue
        found.append((int(entry), int(fields[2])))
    return found


# --- the plan ---------------------------------------------------------------------


def plan(cfg: dict) -> dict[str, list[str]]:
    """The two commands this mode runs. Production names no khr-shadow tool."""
    py = sys.executable or "/usr/bin/python3"
    active = cfg["active"]
    return {
        "intake": [
            py,
            "-I",
            str(opsconfig.script(cfg, "khr-intake", "intake.py")),
            "--config",
            str(active["intakeConfig"]),
            "poll",
        ],
        "report": [
            py,
            "-I",
            str(opsconfig.script(cfg, "khr-supervise", "nightly.py")),
            "--config",
            str(active["reportConfig"]),
        ],
    }


# --- the supervisor ---------------------------------------------------------------


class Supervisor:
    def __init__(
        self,
        cfg: dict,
        environ: dict[str, str],
        spawn: Callable[..., Any] = subprocess.Popen,
        clock: Callable[[], float] = time.monotonic,
        wall: Callable[[], datetime] = now_utc,
        killpg: Callable[[int, int], None] = os.killpg,
        procs: Callable[[], list[tuple[int, int]]] | None = None,
        kill: Callable[[int, int], None] = os.kill,
    ) -> None:
        self.cfg = cfg
        # Only the container's own main() passes procs: a sweep outside the
        # container's PID namespace would hit unrelated processes.
        self.procs = procs
        self.kill = kill
        self.environ = environ
        self.spawn = spawn
        self.clock = clock
        self.wall = wall
        self.killpg = killpg
        self.commands = plan(cfg)
        self.stopping = False
        start = clock()
        self.started_at = wall()
        self.intake: dict[str, Any] = {
            "proc": None,
            "state": "starting",
            "next": start,
            "failures": 0,
            "since": None,
            "startedAt": None,
            "lastExit": None,
            "lastExitAt": None,
            "restarts": deque(),
            "reason": None,
        }
        self.report: dict[str, Any] = {
            "proc": None,
            "next": start + cfg["reportFirstDelaySeconds"],
            "since": None,
            "codexHome": None,
            "lastStartedAt": None,
            "lastFinishedAt": None,
            "lastExit": None,
            "timeouts": 0,
            "failures": 0,
        }
        self.last_status = -1e18

    # intake -----------------------------------------------------------------

    def _intake_tick(self, now: float) -> None:
        it = self.intake
        proc = it["proc"]
        if proc is not None:
            rc = proc.poll()
            if rc is None:
                return
            it["proc"] = None
            it["lastExit"] = rc
            it["lastExitAt"] = self.wall()
            it["restarts"].append(self.wall())
            ran = now - (it["since"] or now)
            if ran >= INTAKE_HEALTHY_AFTER:
                it["failures"] = 0
            it["failures"] += 1
            if rc == 2:
                # A refusal (config, state, staging anchor): an operator must act.
                it["state"], delay = "refused", INTAKE_REFUSED_BACKOFF
            else:
                it["state"] = "restarting"
                delay = min(
                    INTAKE_MAX_BACKOFF,
                    INTAKE_MIN_BACKOFF * 2 ** min(it["failures"] - 1, 10),
                )
            it["next"] = now + delay
            log("intake-exit", rc=rc, retryIn=delay)
            return
        if now < it["next"]:
            return
        env = intake_env(self.cfg, self.environ)
        if env is None:
            it["state"], it["reason"] = (
                "refused",
                f"{opsconfig.INTAKE_PROXY} is not set",
            )
            it["next"] = now + INTAKE_REFUSED_BACKOFF
            log("intake-not-started", reason=it["reason"])
            return
        try:
            it["proc"] = self.spawn(
                self.commands["intake"],
                stdin=subprocess.DEVNULL,
                env=env,
                cwd=opsconfig.CONTAINER_TMP,
                start_new_session=True,
            )
        except OSError as exc:
            it["state"], it["reason"] = "restarting", type(exc).__name__
            it["next"] = now + INTAKE_MAX_BACKOFF
            log("intake-not-started", reason=it["reason"])
            return
        it["state"], it["reason"] = "running", None
        it["since"], it["startedAt"] = now, self.wall()
        log("intake-started")

    # report -----------------------------------------------------------------

    def _report_done(self, rc: int | None) -> None:
        rp = self.report
        rp["proc"] = None
        rp["lastExit"] = rc
        rp["lastFinishedAt"] = self.wall()
        if rc != 0:
            rp["failures"] += 1
        home = rp["codexHome"]
        rp["codexHome"] = None
        self._sweep()
        if home is not None:
            shutil.rmtree(home, ignore_errors=True)

    def _sweep(self) -> None:
        """Kill what the report run left: anything but us, init and intake."""
        if self.procs is None:
            return
        keep = {1, os.getpid()}
        groups = {os.getpgrp()}
        intake = self.intake["proc"]
        if intake is not None:
            groups.add(intake.pid)  # a session leader: start_new_session
        stray = [
            pid for pid, pgid in self.procs() if pid not in keep and pgid not in groups
        ]
        for pid in stray:
            try:
                self.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        if stray:
            log("report-leftovers-killed", count=len(stray))

    def _report_tick(self, now: float) -> None:
        rp = self.report
        proc = rp["proc"]
        if proc is not None:
            rc = proc.poll()
            if rc is not None:
                self._report_done(rc)
                log("report-finished", rc=rc)
            elif now - rp["since"] > self.cfg["reportTimeoutSeconds"]:
                self._kill(proc)
                rp["timeouts"] += 1
                self._report_done(None)
                log("report-timeout")
            return
        if now < rp["next"]:
            return
        rp["next"] = now + self.cfg["reportEverySeconds"]
        home = None
        if self.cfg["mode"] == "shadow":
            # The judge's CODEX_HOME: empty and private for each run.
            home = Path(
                tempfile.mkdtemp(prefix="codex-home-", dir=opsconfig.CONTAINER_TMP)
            )
        try:
            rp["proc"] = self.spawn(
                self.commands["report"],
                stdin=subprocess.DEVNULL,
                env=report_env(self.cfg, self.environ, home),
                cwd=opsconfig.CONTAINER_TMP,
                start_new_session=True,
            )
        except OSError as exc:
            if home is not None:
                shutil.rmtree(home, ignore_errors=True)
            rp["failures"] += 1
            log("report-not-started", reason=type(exc).__name__)
            return
        rp["since"], rp["codexHome"] = now, home
        rp["lastStartedAt"] = self.wall()
        log("report-started")

    # common -----------------------------------------------------------------

    def _kill(self, proc: Any, grace: float = 0) -> None:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                self.killpg(proc.pid, sig)
            except OSError:
                pass
            try:
                proc.wait(timeout=grace if sig == signal.SIGTERM else 5)
                return
            except subprocess.TimeoutExpired:
                continue

    def status(self) -> dict[str, Any]:
        cutoff = self.wall() - timedelta(hours=24)
        restarts = self.intake["restarts"]
        while restarts and restarts[0] < cutoff:
            restarts.popleft()
        it, rp = self.intake, self.report
        return {
            "schema": opsconfig.STATUS_SCHEMA,
            "mode": self.cfg["mode"],
            "startedAt": iso(self.started_at),
            "updatedAt": iso(self.wall()),
            "intake": {
                "state": it["state"],
                "reason": it["reason"],
                "startedAt": iso(it["startedAt"]),
                "lastExit": it["lastExit"],
                "lastExitAt": iso(it["lastExitAt"]),
                "restarts24h": len(restarts),
            },
            "report": {
                "running": rp["proc"] is not None,
                "lastStartedAt": iso(rp["lastStartedAt"]),
                "lastFinishedAt": iso(rp["lastFinishedAt"]),
                "lastExit": rp["lastExit"],
                "timeouts": rp["timeouts"],
                "failures": rp["failures"],
            },
        }

    def write_status(self) -> None:
        path = opsconfig.status_file(self.cfg)
        text = json.dumps(self.status(), indent=1, sort_keys=True) + "\n"
        try:
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".status.")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except OSError as exc:
            log("status-not-written", reason=type(exc).__name__)

    def tick(self) -> None:
        now = self.clock()
        # Each part is guarded on its own: nothing in the report part can stop
        # or delay intake, and the other way round.
        for part in (self._intake_tick, self._report_tick):
            try:
                part(now)
            except Exception as exc:  # noqa: BLE001
                log("supervisor-error", part=part.__name__, reason=type(exc).__name__)
        if now - self.last_status >= STATUS_EVERY:
            self.last_status = now
            self.write_status()

    def stop(self) -> None:
        for key in ("report", "intake"):
            proc = getattr(self, key)["proc"]
            if proc is not None:
                self._kill(proc, STOP_GRACE)
        if self.report["proc"] is not None:
            self._report_done(None)
        self.intake["proc"] = None
        self.intake["state"] = "stopped"
        self.write_status()

    def run(self, sleep: Callable[[float], None] = time.sleep) -> int:
        def on_signal(signum: int, _frame: Any) -> None:
            self.stopping = True

        signal.signal(signal.SIGTERM, on_signal)
        signal.signal(signal.SIGINT, on_signal)
        log("supervisor-started", mode=self.cfg["mode"])
        while not self.stopping:
            self.tick()
            sleep(1)
        self.stop()
        log("supervisor-stopped")
        return 0


def prepare_home() -> None:
    os.makedirs(opsconfig.CONTAINER_HOME, mode=0o700, exist_ok=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", required=True, type=Path)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="keep intake and the periodic report running")
    one = sub.add_parser("intake", help="run one intake command, e.g. poll --dry-run")
    one.add_argument("args", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    try:
        cfg = opsconfig.load(args.config)
    except opsconfig.OpsConfigError as exc:
        log("refused", reason=str(exc)[:200])
        return 2
    os.umask(0o077)
    environ = dict(os.environ)
    # Before any loop: every GitLab read and the judge go through the khr
    # gateway, or nothing starts.
    problems = preflight(cfg, environ, intake_only=args.cmd == "intake")
    if problems:
        log("preflight-refused", problems=problems)
        return PREFLIGHT_EXIT
    prepare_home()
    if args.cmd == "intake":
        rest = args.args[1:] if args.args[:1] == ["--"] else args.args
        env = intake_env(cfg, environ)
        command = plan(cfg)["intake"][:-1] + rest
        return subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            env=env,
            cwd=opsconfig.CONTAINER_TMP,
            check=False,
        ).returncode
    # The sweep kills every process but intake and us: never outside the
    # container's own PID namespace.
    procs = container_procs if in_container() else None
    return Supervisor(cfg, environ, procs=procs).run()


if __name__ == "__main__":
    sys.exit(main())
