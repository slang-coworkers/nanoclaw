"""khr-ops launcher: builds the one ``docker run`` for the khr-ops container.

    python3 -I khr_ops.py --config <ops.json> check     # validate, print the argv
    python3 -I khr_ops.py --config <ops.json> run       # exec docker run (systemd)
    python3 -I khr_ops.py --config <ops.json> cleanup   # remove a leftover container
    python3 -I khr_ops.py --config <ops.json> intake -- poll --dry-run
    python3 -I khr_ops.py --config <ops.json> status    # print the supervisor status

Runs on the install host as the host user. It reads the ops config and the
intake, khr-shadow and report configs of the active mode, and derives the
mounts from the paths they name. Every path is mounted at the same path inside
the container, so the configs need no change and a rollback to the host unit
uses them as they are.

What the container gets, and nothing else:

- the install's agent image, ``--pull never``, run as the host user's uid:gid;
- one network (``network``): an ``--internal`` docker network (no route out)
  that the khr gateway is attached to, as ``gateway.host``. So the gateway's
  proxy is the only way out, whatever a child's environment says;
- ``--read-only``, a ``/tmp`` tmpfs (also ``HOME`` and codex's ``CODEX_HOME``),
  ``--cap-drop ALL``, ``no-new-privileges``, ``--pids-limit``, ``--memory``,
  ``--init``;
- the env file (``--env-file``, mode 0600): the proxy URLs, never on argv;
- bind mounts: the skill scripts (read only); the configs (read only); intake's
  state, khr-shadow's state and report, the report directory and the
  supervisor's run directory (read-write); the agent group folders the configs
  name (read-write, under a host-owned anchor, see below); the install's
  ``data/`` directory (read only: the CLI socket and the confirmation reads);
  the gateway CA (read only); in shadow mode an empty codex requirements file
  over the image's ``/etc/codex/requirements.toml``. No docker socket.

**Group folders.** Intake and the report write inside agent group folders
(``groups/<name>``), and those folders are writable by their agents. A bind
mount follows symlinks in its source, so the launcher never mounts a path
*inside* a group folder: it mounts whole group folders, whose parent
(``groups/``) the agents cannot change, at ``<checkout>/groups/<name>``. Their
parent in the container is ``<opsDir>/groups``, an empty host-owned directory,
so intake's staging anchor check (parent and folder owned by the host user)
holds, and no other group is visible.

**Modes.** ``shadow`` runs the shadow intake and the khr-shadow comparison;
``production`` runs only the production intake and a health report. Each mode
mounts only its own state: the launcher refuses to start when a mount of the
active mode is, contains or is inside a state or report directory of the other
mode.

**Before the start** (``check``, ``run``, ``intake``) the launcher refuses
unless the network is internal and ``gateway.host`` is the gateway container's
name, alias or address on it, and runs the supervisor's preflight on the env
file: every proxy URL points at ``gateway.host:gateway.port``, the CA is a
non-empty file, no config sets ``directGitLab``. The supervisor runs the same
preflight again inside the container.

The docker CLI runs with a scrubbed environment and a private ``DOCKER_CONFIG``
that holds only the operator's current context, so the client's ``proxies``
and registry credentials never reach the container.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import opsconfig
import supervisor
from opsconfig import OpsConfigError

LABEL = "io.nanoclaw.khr-ops"
DOCKER_ENV = (
    "PATH",
    "HOME",
    "XDG_RUNTIME_DIR",
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_CERT_PATH",
    "DOCKER_TLS_VERIFY",
)
FORBIDDEN_PREFIXES = ("/proc", "/sys", "/dev", "/run", "/var/run", "/etc", "/boot")
REQUIREMENTS_FILE = "codex-requirements.toml"


@dataclass(frozen=True)
class Mount:
    src: Path
    dst: Path
    rw: bool
    kind: str  # "dir" or "file"
    why: str


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def read_tool_config(path: Path, what: str) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OpsConfigError(f"cannot read {what}: {type(exc).__name__}") from None
    if not isinstance(raw, dict):
        raise OpsConfigError(f"{what} must be a JSON object")
    return raw


def _path(raw: dict, key: str, what: str, required: bool = True) -> Path | None:
    value = raw.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not os.path.isabs(value):
        # "~" would expand to the container's HOME, not the operator's.
        raise OpsConfigError(f"{what}.{key} must be an absolute path (no ~)")
    norm = os.path.normpath(value)
    if any(c in norm for c in ",=\n\r"):
        raise OpsConfigError(f"{what}.{key} must not contain ',', '=' or a line break")
    return Path(norm)


class Plan:
    """The mounts of one mode, derived from its configs."""

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.checkout: Path = cfg["checkout"]
        self.groups_root = self.checkout / "groups"
        self.data_dir = self.checkout / "data"
        self.plain: dict[Path, Mount] = {}
        self.groups: dict[str, bool] = {}
        self.group_why: dict[str, set[str]] = {}

    # classification ---------------------------------------------------------

    def need(self, path: Path, rw: bool, kind: str, why: str) -> None:
        if _inside(path, self.groups_root):
            rel = path.relative_to(self.groups_root).parts
            if not rel:
                raise OpsConfigError(
                    f"{why}: the whole groups/ directory is never mounted"
                )
            name = rel[0]
            self.groups[name] = self.groups.get(name, False) or rw
            self.group_why.setdefault(name, set()).add(why)
            return
        if _inside(path, self.checkout):
            if _inside(path, self.data_dir) and not rw:
                path, kind = self.data_dir, "dir"
            else:
                raise OpsConfigError(
                    f"{why}: {path} is inside the checkout; only group folders and "
                    "data/ (read only) are mounted from it"
                )
        old = self.plain.get(path)
        if old is not None:
            if old.kind != kind:
                raise OpsConfigError(f"{why}: {path} is used as a file and a directory")
            self.plain[path] = Mount(
                path, path, old.rw or rw, kind, old.why + ", " + why
            )
        else:
            self.plain[path] = Mount(path, path, rw, kind, why)

    def collect(self) -> None:
        cfg, active, mode = self.cfg, self.cfg["active"], self.cfg["mode"]
        intake = read_tool_config(active["intakeConfig"], "intake config")
        report = read_tool_config(active["reportConfig"], "report config")
        self.need(active["intakeConfig"], False, "file", "intake config")
        self.need(active["reportConfig"], False, "file", "report config")
        self.need(cfg["path"], False, "file", "ops config")
        self.need(cfg["caFile"], False, "file", "gateway CA")
        self.need(opsconfig.run_dir(cfg), True, "dir", "supervisor run dir")

        self.need(_path(intake, "stateDir", "intake"), True, "dir", "intake state")
        group_dir = _path(intake, "groupDir", "intake")
        self.need(group_dir, True, "dir", "intake staging (groupDir)")
        reply = _path(intake, "replyGroupDir", "intake", required=False)
        if reply is not None:
            self.need(reply, True, "dir", "intake reply queue (replyGroupDir)")
        sock = _path(intake, "cliSocket", "intake")
        data = _path(intake, "dataDir", "intake", required=False) or sock.parent
        self.need(sock.parent, False, "dir", "CLI socket")
        self.need(data, False, "dir", "intake confirmation reads (dataDir)")

        if mode == "shadow":
            shadow_path = active["shadowConfig"]
            shadow = read_tool_config(shadow_path, "khr-shadow config")
            self.need(shadow_path, False, "file", "khr-shadow config")
            self.need(
                _path(shadow, "stateDir", "shadow"), True, "dir", "khr-shadow state"
            )
            self.need(
                _path(shadow, "reportDir", "shadow"), True, "dir", "khr-shadow report"
            )
            self.need(
                _path(shadow, "jobsDir", "shadow"), False, "dir", "khr-shadow jobs"
            )
            for key, why in (
                ("repoCacheDir", "khr-shadow repo cache"),
                ("intakeStateDir", "khr-shadow intake state"),
            ):
                p = _path(shadow, key, "shadow", required=False)
                if p is not None:
                    self.need(p, False, "dir", why)
            judge = shadow.get("judge") or {}
            codex = judge.get("codex", "codex") if isinstance(judge, dict) else None
            if not isinstance(codex, str) or "/" in codex or not codex:
                # The judge runs the image's codex (on PATH), never a host binary.
                raise OpsConfigError(
                    "khr-shadow judge.codex must be a bare name, e.g. codex"
                )
            if isinstance(judge, dict) and "container" in judge:
                raise OpsConfigError(
                    "khr-shadow judge.container is not used inside khr-ops"
                )

        self._check_report(report, intake)

    def _check_report(self, report: dict, intake: dict) -> None:
        cfg, active, mode = self.cfg, self.cfg["active"], self.cfg["mode"]
        if report.get("mode", "shadow") != mode:
            raise OpsConfigError(f"the report config's mode must be {mode}")
        if _path(report, "installRoot", "report") != self.checkout:
            raise OpsConfigError("report installRoot must be the ops checkout")
        if _path(report, "intakeConfig", "report") != active["intakeConfig"]:
            raise OpsConfigError(
                "report intakeConfig must be this mode's intake config"
            )
        if mode == "shadow":
            if _path(report, "shadowConfig", "report") != active["shadowConfig"]:
                raise OpsConfigError(
                    "report shadowConfig must be this mode's shadow config"
                )
        elif "shadowConfig" in report or "shadowJudge" in report:
            raise OpsConfigError("a production report config never names khr-shadow")
        if _path(report, "serviceStatusFile", "report") != opsconfig.status_file(cfg):
            raise OpsConfigError(
                f"report serviceStatusFile must be {opsconfig.status_file(cfg)}"
            )
        if "gatewayAuditCommand" in report:
            raise OpsConfigError(
                "gatewayAuditCommand cannot run inside khr-ops (no gateway log there)"
            )
        if _path(report, "jobsDir", "report") != _path(intake, "jobsDir", "intake"):
            raise OpsConfigError("report jobsDir must be intake's jobsDir")
        self.need(_path(report, "jobsDir", "report"), False, "dir", "report jobs")
        self.need(_path(report, "reportDir", "report"), True, "dir", "report dir")
        pub = _path(report, "publishDir", "report", required=False)
        if pub is not None:
            self.need(pub, True, "dir", "report publish dir")

    # the other mode ---------------------------------------------------------

    def other_mode_paths(self) -> list[tuple[Path, str]]:
        """State and report dirs of the mode that is not running."""
        cfg = self.cfg
        other = "production" if cfg["mode"] == "shadow" else "shadow"
        block = cfg["blocks"].get(other)
        if block is None:
            return []
        out: list[tuple[Path, str]] = []
        intake = read_tool_config(block["intakeConfig"], f"{other} intake config")
        report = read_tool_config(block["reportConfig"], f"{other} report config")
        out.append((_path(intake, "stateDir", other), f"{other} intake state"))
        out.append((_path(report, "reportDir", other), f"{other} report dir"))
        if other == "shadow":
            shadow = read_tool_config(block["shadowConfig"], "shadow khr-shadow config")
            out.append((_path(shadow, "stateDir", "shadow"), "khr-shadow state"))
            out.append((_path(shadow, "reportDir", "shadow"), "khr-shadow report"))
        return out

    # result -----------------------------------------------------------------

    def mounts(self) -> list[Mount]:
        self.collect()
        plain = self._collapse()
        for other, what in self.other_mode_paths():
            for m in plain:
                if _inside(m.src, other) or _inside(other, m.src):
                    raise OpsConfigError(
                        f"{self.cfg['mode']} mode would mount {what} ({m.why}); "
                        "each mode mounts only its own state"
                    )
        ops = self.cfg["opsDir"]
        for m in plain:
            if m.src != opsconfig.run_dir(self.cfg) and (
                _inside(m.src, ops) or _inside(ops, m.src)
            ):
                raise OpsConfigError(f"{m.why} ({m.src}) overlaps opsDir")
        out = list(plain)
        out.append(
            Mount(
                skeleton(self.cfg),
                self.groups_root,
                False,
                "dir",
                "group folder anchor",
            )
        )
        for name in sorted(self.groups):
            src = self.groups_root / name
            out.append(
                Mount(
                    src,
                    src,
                    self.groups[name],
                    "dir",
                    ", ".join(sorted(self.group_why[name])),
                )
            )
        skills = ["khr-intake", "khr-supervise", "khr-ops"]
        if self.cfg["mode"] == "shadow":
            skills.append("khr-shadow")
            out.append(
                Mount(
                    opsconfig.skill_dir(self.cfg, "khr-ops") / REQUIREMENTS_FILE,
                    Path(opsconfig.CODEX_REQUIREMENTS),
                    False,
                    "file",
                    "empty codex managed layer for the judge",
                )
            )
        for s in sorted(skills):
            d = opsconfig.skill_dir(self.cfg, s)
            out.append(Mount(d, d, False, "dir", "skill scripts"))
        return out

    def _collapse(self) -> list[Mount]:
        """Drop a mount that another one already covers; refuse rw inside ro."""
        items = sorted(self.plain.values(), key=lambda m: len(m.src.parts))
        kept: list[Mount] = []
        for m in items:
            parent = next((k for k in kept if _inside(m.src, k.src)), None)
            if parent is None:
                kept.append(m)
                continue
            if m.rw and not parent.rw:
                raise OpsConfigError(
                    f"{m.why} ({m.src}) needs write access inside a read-only mount "
                    f"({parent.why})"
                )
        return kept


def skeleton(cfg: dict) -> Path:
    return cfg["opsDir"] / "groups"


# --- host checks ----------------------------------------------------------------


def check_source(m: Mount, uid: int, home: Path | None) -> None:
    src = m.src
    if (
        str(src) == "/"
        or (home is not None and src == home)
        or src.name == "docker.sock"
    ):
        raise OpsConfigError(f"{m.why}: {src} is never mounted")
    if any(_inside(src, Path(p)) for p in FORBIDDEN_PREFIXES):
        raise OpsConfigError(f"{m.why}: {src} is a system path")
    try:
        st = os.lstat(src)
    except OSError:
        raise OpsConfigError(f"{m.why}: {src} does not exist") from None
    if os.path.realpath(src) != str(src):
        # A symlink anywhere in the path: the mount would follow it.
        raise OpsConfigError(f"{m.why}: {src} is or goes through a symlink")
    if m.kind == "dir" and not stat.S_ISDIR(st.st_mode):
        raise OpsConfigError(f"{m.why}: {src} is not a directory")
    if m.kind == "file" and not stat.S_ISREG(st.st_mode):
        raise OpsConfigError(f"{m.why}: {src} is not a regular file")
    if m.rw and st.st_uid != uid:
        raise OpsConfigError(f"{m.why}: {src} is not owned by this user")


def read_env_file(cfg: dict, uid: int) -> dict[str, str]:
    """Check the env file; return its values (never printed or logged)."""
    path = cfg["envFile"]
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        raise OpsConfigError("envFile does not exist or is a symlink") from None
    with os.fdopen(fd, "r", encoding="utf-8") as fh:
        st = os.fstat(fh.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != uid or st.st_mode & 0o077:
            raise OpsConfigError(
                "envFile must be a regular file of this user, mode 0600"
            )
        text = fh.read(1 << 16)
    allowed = {opsconfig.INTAKE_PROXY, opsconfig.JUDGE_PROXY, *cfg["envPassthrough"]}
    values: dict[str, str] = {}
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or key not in allowed:
            # Report the line number only: the line may hold a credential.
            raise OpsConfigError(
                f"envFile line {n}: only {sorted(allowed)} may be set "
                "(no HTTPS_PROXY or other proxy names)"
            )
        if "\r" in value:
            raise OpsConfigError(f"envFile line {n}: carriage return in the value")
        values[key] = value
    if not values.get(opsconfig.INTAKE_PROXY):
        raise opsconfig.GatewayRefusal(f"envFile must set {opsconfig.INTAKE_PROXY}")
    return values


def prepare(cfg: dict, mounts: list[Mount], uid: int) -> None:
    """Create the run dir and the group anchor; check every mount source."""
    ops = cfg["opsDir"]
    for d in (ops, opsconfig.run_dir(cfg), skeleton(cfg)):
        d.mkdir(mode=0o700, exist_ok=True)
        st = os.lstat(d)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != uid:
            raise OpsConfigError(f"{d} must be a directory of this user")
    wanted = {m.src.name for m in mounts if m.dst.parent == cfg["checkout"] / "groups"}
    wanted.discard("")
    for entry in os.scandir(skeleton(cfg)):
        if entry.name not in wanted:
            try:
                os.rmdir(entry.path)  # an empty mount point of an older config
            except OSError:
                raise OpsConfigError(
                    f"{skeleton(cfg)} holds {entry.name}, which is not an empty dir"
                ) from None
    for name in wanted:
        d = skeleton(cfg) / name
        d.mkdir(mode=0o700, exist_ok=True)
        st = os.lstat(d)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != uid:
            raise OpsConfigError(f"{d} must be a directory of this user")


def plan_mounts(cfg: dict) -> list[Mount]:
    return Plan(cfg).mounts()


def check_all(
    cfg: dict, uid: int, home: Path | None, intake_only: bool = False
) -> list[Mount]:
    mounts = plan_mounts(cfg)
    values = read_env_file(cfg, uid)
    problems = supervisor.preflight(cfg, values, intake_only=intake_only)
    if problems:
        raise opsconfig.GatewayRefusal("; ".join(problems))
    prepare(cfg, mounts, uid)
    for m in mounts:
        check_source(m, uid, home)
    return mounts


# --- docker ---------------------------------------------------------------------


def docker_argv(
    cfg: dict, mounts: list[Mount], uid: int, gid: int, command: list[str], name: str
) -> list[str]:
    argv = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "--label",
        f"{LABEL}={cfg['name']}",
        "--init",
        "--pull",
        "never",
        "--user",
        f"{uid}:{gid}",
        "--read-only",
        "--tmpfs",
        f"{opsconfig.CONTAINER_TMP}:rw,nosuid,nodev,noexec,size={cfg['tmpSize']},mode=1777",
        "--network",
        cfg["network"],
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        str(cfg["pidsLimit"]),
        "--memory",
        cfg["memory"],
        "--memory-swap",
        cfg["memory"],
        "--env-file",
        str(cfg["envFile"]),
        "-e",
        f"HOME={opsconfig.CONTAINER_HOME}",
        "-e",
        f"TMPDIR={opsconfig.CONTAINER_TMP}",
        "-e",
        "LANG=C.UTF-8",
    ]
    for m in mounts:
        spec = f"type=bind,source={m.src},target={m.dst}"
        argv += ["--mount", spec + ("" if m.rw else ",readonly")]
    argv += [
        "--workdir",
        opsconfig.CONTAINER_TMP,
        "--entrypoint",
        "/usr/bin/python3",
        cfg["image"],
        "-I",
        str(opsconfig.script(cfg, "khr-ops", "supervisor.py")),
        "--config",
        str(cfg["path"]),
        *command,
    ]
    return argv


def docker_env(cfg: dict, environ: dict[str, str]) -> dict[str, str]:
    """The docker CLI's own environment, with a private DOCKER_CONFIG.

    Only the current context is carried over, so ``proxies`` (which the CLI
    would put into the container's environment) and registry credentials in
    the operator's client config never apply.
    """
    original = Path(
        environ.get("DOCKER_CONFIG") or Path(environ.get("HOME", "/")) / ".docker"
    )
    private = cfg["opsDir"] / "docker"
    private.mkdir(mode=0o700, exist_ok=True)
    current = None
    try:
        doc = json.loads((original / "config.json").read_text(encoding="utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("currentContext"), str):
            current = doc["currentContext"]
    except (OSError, ValueError):
        pass
    target = private / "config.json"
    tmp = private / ".config.json.tmp"
    tmp.write_text(json.dumps({"currentContext": current} if current else {}) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, target)
    link = private / "contexts"
    if link.is_symlink() or link.exists():
        if not link.is_symlink():
            raise OpsConfigError(f"{link} must be a symlink")
        link.unlink()
    if (original / "contexts").is_dir():
        link.symlink_to(original / "contexts")
    env = {k: environ[k] for k in DOCKER_ENV if environ.get(k)}
    env["DOCKER_CONFIG"] = str(private)
    if env.get("DOCKER_TLS_VERIFY") and "DOCKER_CERT_PATH" not in env:
        env["DOCKER_CERT_PATH"] = str(original)
    return env


Query = Callable[[list[str]], tuple[int, str]]


def docker_query(env: dict[str, str]) -> Query:
    def run(argv: list[str]) -> tuple[int, str]:
        try:
            proc = subprocess.run(
                ["docker", *argv],
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return 1, ""
        return proc.returncode, proc.stdout

    return run


def check_network(cfg: dict, query: Query) -> None:
    """The network has no route out, and gateway.host is the khr gateway on it."""
    net, gw = cfg["network"], cfg["gateway"]
    rc, out = query(["network", "inspect", net, "--format", "{{json .Internal}}"])
    if rc != 0:
        raise OpsConfigError(f"network {net} cannot be inspected (does it exist?)")
    if out.strip() != "true":
        # A normal bridge routes out: a child without the proxy would reach
        # GitLab directly. Only an internal network makes the gateway the
        # one way out.
        raise opsconfig.GatewayRefusal(
            f"network {net} is not internal (docker network create --internal)"
        )
    rc, out = query(
        [
            "container",
            "inspect",
            gw["container"],
            "--format",
            "{{json .NetworkSettings.Networks}}",
        ]
    )
    try:
        networks = json.loads(out) if rc == 0 else None
    except ValueError:
        networks = None
    if not isinstance(networks, dict):
        raise OpsConfigError(f"gateway container {gw['container']} cannot be inspected")
    entry = networks.get(net)
    if not isinstance(entry, dict):
        raise opsconfig.GatewayRefusal(
            f"the khr gateway {gw['container']} is not on {net}"
        )
    names = {gw["container"], entry.get("IPAddress")}
    for key in ("Aliases", "DNSNames"):
        names.update(entry.get(key) or [])
    if gw["host"] not in {str(n).lower() for n in names if n}:
        raise opsconfig.GatewayRefusal(
            f"gateway.host {gw['host']} is not the name, an alias or the address "
            f"of {gw['container']} on {net}"
        )


def leftover(cfg: dict, env: dict[str, str]) -> bool:
    """True when a container with this name exists and carries our label."""
    proc = subprocess.run(
        [
            "docker",
            "inspect",
            "--format",
            '{{ index .Config.Labels "' + LABEL + '" }}',
            cfg["name"],
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0 and proc.stdout.strip() == cfg["name"]


def cleanup(cfg: dict, env: dict[str, str]) -> None:
    if leftover(cfg, env):
        subprocess.run(
            ["docker", "rm", "-f", cfg["name"]],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            check=False,
        )


def main(argv: list[str] | None = None, query: Query | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", required=True, type=Path)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate and print the docker argv (no secrets)")
    sub.add_parser("run", help="exec docker run in the foreground (for systemd)")
    sub.add_parser("cleanup", help="remove a leftover khr-ops container of this name")
    sub.add_parser("status", help="print the supervisor's status file")
    one = sub.add_parser("intake", help="one intake command in a one-off container")
    one.add_argument("args", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    uid, gid = os.getuid(), os.getgid()
    home = Path(os.environ["HOME"]) if os.environ.get("HOME") else None
    try:
        cfg = opsconfig.load(args.config)
        if args.cmd == "status":
            print(opsconfig.status_file(cfg).read_text(encoding="utf-8"), end="")
            return 0
        if args.cmd == "cleanup":
            cleanup(cfg, docker_env(cfg, dict(os.environ)))
            return 0
        mounts = check_all(cfg, uid, home, intake_only=args.cmd == "intake")
        env = docker_env(cfg, dict(os.environ))
        check_network(cfg, query or docker_query(env))
        if args.cmd == "intake":
            rest = args.args[1:] if args.args[:1] == ["--"] else args.args
            if not rest:
                raise OpsConfigError("give the intake command, e.g. -- poll --dry-run")
            command = ["intake", "--", *rest]
            name = f"{cfg['name']}-intake-{os.getpid()}"
        else:
            command, name = ["run"], cfg["name"]
        argv_out = docker_argv(cfg, mounts, uid, gid, command, name)
        if args.cmd == "check":
            print(json.dumps({"mode": cfg["mode"], "argv": argv_out}, indent=1))
            return 0
        if args.cmd == "run":
            cleanup(cfg, env)
        os.execvpe("docker", argv_out, env)
    except opsconfig.GatewayRefusal as exc:
        # Exit 3, as the supervisor's own preflight: the unit stays stopped.
        print(
            json.dumps({"event": "preflight-refused", "reason": str(exc)[:600]}),
            file=sys.stderr,
        )
        return supervisor.PREFLIGHT_EXIT
    except (OpsConfigError, OSError) as exc:
        print(
            json.dumps({"event": "refused", "reason": str(exc)[:300]}), file=sys.stderr
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
