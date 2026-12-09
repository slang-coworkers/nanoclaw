"""The khr-ops config: one JSON file, read by the host launcher and the supervisor.

Only validation of the file itself is here, and the loader of khr-intake's
gateway guard (``gitlab_read.py``), which the launcher and the supervisor both
run. The launcher (``khr_ops.py``) also reads the intake, khr-shadow and report
configs to derive the mounts.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

MODES = ("shadow", "production")
TOP_KEYS = {
    "mode",
    "name",
    "image",
    "network",
    "gateway",
    "checkout",
    "envFile",
    "caFile",
    "opsDir",
    "shadow",
    "production",
    "reportEverySeconds",
    "reportFirstDelaySeconds",
    "reportTimeoutSeconds",
    "envPassthrough",
    "memory",
    "pidsLimit",
    "tmpSize",
}
REQUIRED = {
    "mode",
    "image",
    "network",
    "gateway",
    "checkout",
    "envFile",
    "caFile",
    "opsDir",
}
# The configs each mode runs. Production never names a khr-shadow config.
MODE_KEYS = {
    "shadow": ("intakeConfig", "shadowConfig", "reportConfig"),
    "production": ("intakeConfig", "reportConfig"),
}
NAME = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
NETWORK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
# The gateway's address on the network: a container name, alias or IPv4.
HOST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$")
SIZE = re.compile(r"^[1-9][0-9]{0,5}[kmg]$")
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
# The env file's own keys. Proxy URLs are credentials: only these names carry
# them, and the supervisor maps each to the one child that may use it.
INTAKE_PROXY = "KHR_INTAKE_PROXY"
JUDGE_PROXY = "KHR_SHADOW_JUDGE_PROXY"
PROXY_NAMES = {
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "FTP_PROXY",
}
# Names a passthrough may never set: the supervisor fixes them, or they change
# what code runs or where traffic goes.
FIXED_NAMES = {
    "PATH",
    "HOME",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "CODEX_CA_CERTIFICATE",
    "CODEX_HOME",
    "CODEX_SQLITE_HOME",
    "BASH_ENV",
    "ENV",
}
BLOCKED_PREFIXES = ("LD_", "PYTHON", "GIT_", "NODE_", "DOCKER_", "KHR_", "NPM_")
# Paths inside the container that the supervisor owns.
CONTAINER_TMP = "/tmp"
CONTAINER_HOME = "/tmp/home"
CODEX_REQUIREMENTS = "/etc/codex/requirements.toml"
STATUS_SCHEMA = "khr-ops-status/1"


class OpsConfigError(ValueError):
    pass


class GatewayRefusal(OpsConfigError):
    """The path to the khr gateway is wrong (proxy, CA, network): exit 3.

    Not transient, so the unit does not restart on it
    (``RestartPreventExitStatus=3``); an operator must fix it.
    """


def _abs(value: Any, key: str) -> Path:
    if (
        not isinstance(value, str)
        or not value
        or not os.path.isabs(value)
        or os.path.normpath(value) != value
    ):
        raise OpsConfigError(f"{key} must be a normalized absolute path")
    if any(c in value for c in ",=\n\r") or value.startswith("-"):
        raise OpsConfigError(f"{key} must not contain ',', '=' or a line break")
    return Path(value)


def _int(raw: dict, key: str, default: int, low: int, high: int) -> int:
    value = raw.get(key, default)
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not low <= value <= high
    ):
        raise OpsConfigError(f"{key} must be an integer from {low} to {high}")
    return value


def passthrough_allowed(name: str) -> bool:
    upper = name.upper()
    return (
        bool(ENV_NAME.match(name))
        and upper not in PROXY_NAMES
        and name not in FIXED_NAMES
        and not upper.startswith(BLOCKED_PREFIXES)
    )


def load(path: Path) -> dict[str, Any]:
    """Read and validate the ops config. Paths stay as written (no resolving)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OpsConfigError(f"cannot read ops config: {type(exc).__name__}") from None
    if not isinstance(raw, dict):
        raise OpsConfigError("ops config must be a JSON object")
    unknown = set(raw) - TOP_KEYS
    if unknown:
        raise OpsConfigError(f"unknown ops config keys: {sorted(unknown)}")
    missing = REQUIRED - set(raw)
    if missing:
        raise OpsConfigError(f"missing ops config keys: {sorted(missing)}")
    mode = raw["mode"]
    if mode not in MODES:
        raise OpsConfigError("mode must be shadow or production")
    cfg: dict[str, Any] = {"mode": mode, "path": path}
    cfg["name"] = raw.get("name", "khr-ops")
    if not isinstance(cfg["name"], str) or not NAME.match(cfg["name"]):
        raise OpsConfigError("name must match [a-z][a-z0-9-]*")
    image = raw["image"]
    if (
        not isinstance(image, str)
        or not image
        or image.startswith("-")
        or any(c.isspace() for c in image)
    ):
        raise OpsConfigError("image must be an image reference")
    cfg["image"] = image
    network = raw["network"]
    if (
        not isinstance(network, str)
        or not NETWORK.match(network)
        or network in ("host", "none")
    ):
        # One user network where the khr gateway is reachable: never the
        # host's network stack, never none, never another container's.
        raise OpsConfigError("network must be a docker network name (not host or none)")
    cfg["network"] = network
    gw = raw["gateway"]
    if (
        not isinstance(gw, dict)
        or set(gw) != {"container", "host", "port"}
        or not isinstance(gw["container"], str)
        or not NETWORK.match(gw["container"])
        or not isinstance(gw["host"], str)
        or not HOST.match(gw["host"])
        or not isinstance(gw["port"], int)
        or isinstance(gw["port"], bool)
        or not 1 <= gw["port"] <= 65535
    ):
        # Where the khr gateway's proxy is, on that network: every proxy URL
        # in the env file must point exactly there.
        raise OpsConfigError(
            "gateway must be {container, host, port}: the khr gateway container, "
            "its address on the network and its proxy port"
        )
    cfg["gateway"] = {
        "container": gw["container"],
        "host": gw["host"].lower(),
        "port": gw["port"],
    }
    for key in ("checkout", "envFile", "caFile", "opsDir"):
        cfg[key] = _abs(raw[key], key)
    blocks: dict[str, dict[str, Path]] = {}
    for m in MODES:
        block = raw.get(m)
        if block is None:
            continue
        if not isinstance(block, dict):
            raise OpsConfigError(f"{m} must be an object")
        extra = set(block) - set(MODE_KEYS[m])
        if extra:
            # A production block that names a khr-shadow config is refused, so
            # production can never start the comparison.
            raise OpsConfigError(f"{m} has unknown keys: {sorted(extra)}")
        absent = set(MODE_KEYS[m]) - set(block)
        if absent:
            raise OpsConfigError(f"{m} is missing: {sorted(absent)}")
        blocks[m] = {k: _abs(block[k], f"{m}.{k}") for k in MODE_KEYS[m]}
    if mode not in blocks:
        raise OpsConfigError(f"mode is {mode} but there is no {mode} block")
    if mode == "production" and "shadow" not in blocks:
        # The shadow block stays for rollback, and so production can prove it
        # never mounts the shadow state.
        raise OpsConfigError("production mode needs the shadow block (for rollback)")
    cfg["blocks"] = blocks
    cfg["active"] = blocks[mode]
    cfg["reportEverySeconds"] = _int(raw, "reportEverySeconds", 3600, 600, 86400)
    cfg["reportFirstDelaySeconds"] = _int(raw, "reportFirstDelaySeconds", 300, 0, 86400)
    cfg["reportTimeoutSeconds"] = _int(
        raw, "reportTimeoutSeconds", min(3000, cfg["reportEverySeconds"]), 300, 86400
    )
    if cfg["reportTimeoutSeconds"] > cfg["reportEverySeconds"]:
        raise OpsConfigError("reportTimeoutSeconds must not exceed reportEverySeconds")
    names = raw.get("envPassthrough", [])
    if not isinstance(names, list) or not all(
        isinstance(n, str) and passthrough_allowed(n) for n in names
    ):
        raise OpsConfigError(
            "envPassthrough must list plain variable names, never a proxy, "
            "PATH-like or KHR_ name"
        )
    cfg["envPassthrough"] = sorted(set(names))
    for key, default in (("memory", "2g"), ("tmpSize", "256m")):
        value = raw.get(key, default)
        if not isinstance(value, str) or not SIZE.match(value):
            raise OpsConfigError(f"{key} must look like 512m or 2g")
        cfg[key] = value
    cfg["pidsLimit"] = _int(raw, "pidsLimit", 256, 32, 4096)
    return cfg


def expect(cfg: dict) -> tuple[str, int]:
    """The (host, port) every proxy URL must point at."""
    return cfg["gateway"]["host"], cfg["gateway"]["port"]


_GITLAB_READ = (
    Path(__file__).resolve().parents[2] / "khr-intake" / "scripts" / "gitlab_read.py"
)


def gitlab_read():
    """khr-intake's ``gitlab_read`` (the gateway guard), loaded by file path."""
    existing = sys.modules.get("gitlab_read")
    if existing is not None and Path(existing.__file__ or "").resolve() == _GITLAB_READ:
        return existing
    spec = importlib.util.spec_from_file_location("gitlab_read", _GITLAB_READ)
    module = importlib.util.module_from_spec(spec)
    sys.modules["gitlab_read"] = module
    spec.loader.exec_module(module)
    return module


def skill_dir(cfg: dict, name: str) -> Path:
    return cfg["checkout"] / "container" / "skills" / name


def script(cfg: dict, skill: str, name: str) -> Path:
    return skill_dir(cfg, skill) / "scripts" / name


def run_dir(cfg: dict) -> Path:
    return cfg["opsDir"] / "run"


def status_file(cfg: dict) -> Path:
    return run_dir(cfg) / "status.json"
