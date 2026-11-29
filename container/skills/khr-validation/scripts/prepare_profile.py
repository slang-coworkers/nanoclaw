#!/usr/bin/env python3
"""Freeze a committed consumer into a separate validation profile; never fetch or publish.

Port of khrbotnv's ``offline_profile.py``. A profile is a fresh tree under
``$KHR_DEPENDENCY_ROOT/profiles/<id>/``, so builds never run inside an editable
job repository and baseline and integration results stay separate:

- ``source/``: the consumer at its committed ``HEAD``, a depth-1 snapshot taken
  without hooks or filters;
- each dependency in one role:
  - ``pinned-baseline``: the consumer's own declared pin, from the shared cache;
  - ``integration``: a configured provider job repository at its committed
    ``HEAD`` (``--mode integration``, providers from ``INTEGRATION``);
  - ``pinned-header-workaround``: the declared Vulkan-Headers or SPIRV-Headers
    pin plus one reviewed test-only patch (``include/`` and ``registry/``
    regular files only), built in ``header-ports/<provider>``;
- ``profile.json``: the record, with ``profileId`` for ``run_check.py --profile``.

Where dependencies go depends on how the consumer declares them:

- ``DEPS``, ``.gitmodules`` and the ``known_good.json`` commits form (glslang): the
  pins are placed in the frozen tree here, at their declared paths;
- ``known_good.json`` repos form (validation layers, utility libraries) and CTS
  ``fetch_sources.py``: the profile records the exact adapter command
  (``vvl_offline_deps.py`` / ``cts_offline_deps.py``) to run on ``source/``.
  Integration and header ports reach the adapter as ``--provider`` entries.

Usage::

    prepare_profile.py --job JOB_ROOT --consumer NAME \\
        [--mode pinned-baseline|integration|pinned-header-workaround] \\
        [--header-patch PROVIDER=ABS_PATCH ...]

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline_git
from offline_git import OfflineError

MODES = ("pinned-baseline", "integration", "pinned-header-workaround")
HEADER_MODE = "pinned-header-workaround"
HEADERS = {"Vulkan-Headers", "SPIRV-Headers"}
# Job repository names (lower case) -> canonical names, as in khrbotnv.
CANONICAL = {
    "vulkan-docs": "Vulkan-Docs",
    "vulkan-validationlayers": "Vulkan-ValidationLayers",
    "vulkan-validation-layers": "Vulkan-ValidationLayers",
    "vulkan-utility-libraries": "Vulkan-Utility-Libraries",
    "spirv-tools": "SPIRV-Tools",
    "glslang": "glslang",
    "vk-gl-cts": "Vulkan-CTS",
    "vulkan-cts": "Vulkan-CTS",
    "spirv": "SPIR-V",
    "spir-v": "SPIR-V",
    "vulkan-headers": "Vulkan-Headers",
    "spirv-headers": "SPIRV-Headers",
    "spirv-registry": "SPIRV-Registry",
    "glsl": "GLSL",
}
# Dependency URL -> the provider repository it can be integrated from.
PROVIDER_URLS = {
    "https://github.com/KhronosGroup/Vulkan-Headers.git": "Vulkan-Headers",
    "https://github.com/KhronosGroup/Vulkan-Utility-Libraries.git": "Vulkan-Utility-Libraries",
    "https://github.com/KhronosGroup/SPIRV-Headers.git": "SPIRV-Headers",
    "https://github.com/KhronosGroup/SPIRV-Tools.git": "SPIRV-Tools",
    "https://github.com/KhronosGroup/glslang.git": "glslang",
    "https://github.com/KhronosGroup/Vulkan-Docs.git": "Vulkan-Docs",
}
# Reviewed integration roles per consumer. CTS stays pinned-only, as in khrbotnv.
INTEGRATION = {
    "SPIRV-Tools": {"SPIRV-Headers"},
    "glslang": {"SPIRV-Tools", "SPIRV-Headers"},
    "Vulkan-Utility-Libraries": {"Vulkan-Headers"},
    "Vulkan-ValidationLayers": {
        "Vulkan-Headers",
        "Vulkan-Utility-Libraries",
        "SPIRV-Headers",
        "SPIRV-Tools",
        "glslang",
    },
    "SPIR-V": {"SPIRV-Headers"},
}


def canonical(name: str) -> str:
    return CANONICAL.get(name.lower(), name)


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise OfflineError(
            f"missing {path.name}; run the khr-job-prep prepare step"
        ) from None


def _dependency_root(job: Path) -> Path:
    return Path(os.environ.get("KHR_DEPENDENCY_ROOT") or job / ".khr-dependencies")


def _route(kind: str, pins: list[dict]) -> str:
    """``in-tree`` (placed here), ``vvl`` or ``cts`` (adapter), or ``none``."""
    if kind == "cts":
        return "cts"
    if kind == "known-good":
        git_pins = [p for p in pins if p["kind"] == "git"]
        return "in-tree" if git_pins and all("subdir" in p for p in git_pins) else "vvl"
    if kind in ("deps", "gitmodules"):
        return "in-tree"
    return "none"


_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def _place_at(pin: dict) -> str:
    """Where an in-tree pin goes: its declared subdir, or its DEPS/.gitmodules path.

    Every component must be a plain name: no empty part, ``.``, ``..`` or ``.git``.
    """
    path = pin.get("subdir") or pin.get("name", "")
    parts = path.split("/")
    if not path or any(
        not _PART.fullmatch(x) or x in (".", "..", ".git") for x in parts
    ):
        raise OfflineError(f"{pin.get('name')}: no safe in-tree path for this pin")
    return path


def _dest_in(source: Path, rel: str) -> Path:
    """``source/rel``, strictly inside ``source``, reached through no symlink.

    Checked at placement time, so a symlink left by an earlier placement (or
    committed in the consumer) can't redirect a later one.
    """
    base = source.resolve()
    cur = base
    for part in rel.split("/"):
        cur = cur / part
        if cur.is_symlink():
            raise OfflineError(
                f"{rel}: path goes through a symlink ({cur.relative_to(base)})"
            )
    if cur == base or not cur.resolve().is_relative_to(base):
        raise OfflineError(f"{rel}: path escapes the profile source")
    return cur


def _header_port(
    khrdeps, mirror, base_sha, provider_name, provider, patch, root, job
) -> tuple[Path, dict[str, str]]:
    """``header-ports/<provider>``: the declared pin plus one reviewed patch commit."""
    patch = patch.resolve(strict=True)
    if (
        not patch.is_relative_to(job.resolve())
        or not patch.is_file()
        or patch.is_symlink()
    ):
        raise OfflineError("a header patch must be a regular file inside this job")
    data = patch.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    saved = root / "header-patches" / f"{digest}.patch"
    saved.parent.mkdir(parents=True, exist_ok=True)
    offline_git.write_new(saved, data)
    provider_head = offline_git.provider_head(khrdeps, provider["path"], provider_name)
    env = offline_git.git_env(khrdeps, [provider["path"]])
    if not offline_git.git_ok(
        env,
        "-C",
        str(provider["path"]),
        "merge-base",
        "--is-ancestor",
        provider["base"],
        provider_head,
    ):
        raise OfflineError(
            f"{provider_name}: HEAD does not descend from its configured base"
        )
    port = root / "header-ports" / provider_name
    offline_git.snapshot(khrdeps, mirror, port, base_sha)
    penv = offline_git.git_env(khrdeps, [port])
    offline_git.git(penv, "-C", str(port), "apply", "--check", "--index", str(saved))
    offline_git.git(
        penv, "-C", str(port), "apply", "--index", "--whitespace=error-all", str(saved)
    )
    # --no-renames: a rename's source is a change too. Raw NUL-split output, never
    # stripped, so a name with leading whitespace is checked as it is.
    paths = offline_git.git_z(
        penv, "-C", str(port), "diff", "--cached", "--name-only", "--no-renames", "-z"
    )
    if not paths or any(not p.startswith(("include/", "registry/")) for p in paths):
        raise OfflineError("a header port may change only include/ or registry/ files")
    for entry in offline_git.git_z(
        penv, "-C", str(port), "ls-files", "--stage", "-z", "--", *paths
    ):
        if entry.split(" ", 1)[0] != "100644":
            raise OfflineError(
                "a header port may add only regular, non-executable files"
            )
    tree = offline_git.git(penv, "-C", str(port), "write-tree")
    offline_git.git(
        penv,
        "-C",
        str(port),
        "-c",
        "user.name=khr test-only header port",
        "-c",
        "user.email=khr-header-port@invalid",
        "-c",
        "commit.gpgSign=false",
        "commit",
        "--no-verify",
        "-q",
        "-m",
        "Test-only manual header port (never publish)",
    )
    return port, {
        "provider": provider_name,
        "baseSha": base_sha,
        "sha": offline_git.git(penv, "-C", str(port), "rev-parse", "HEAD"),
        "portedTree": tree,
        "patchPath": str(saved),
        "patchSha256": digest,
        "providerBase": provider["base"],
        "providerHead": provider_head,
        "providerJobPath": str(provider["path"]),
    }


def prepare(
    job: Path,
    consumer: str,
    mode: str = "pinned-baseline",
    header_patches: dict[str, Path] | None = None,
    allow: dict[str, Any] | None = None,
    cache_root: Path | None = None,
) -> dict[str, Any]:
    sys.dont_write_bytecode = True
    khrdeps = offline_git.deps_modules()
    import pins as pins_mod

    allow = allow or khrdeps.load_allowlist()
    cache = (cache_root or khrdeps.deps_root()).resolve()
    header_patches = header_patches or {}
    job = job.resolve()
    if mode not in MODES:
        raise OfflineError(f"unknown validation mode {mode}")
    if header_patches and (mode != HEADER_MODE or not set(header_patches) <= HEADERS):
        raise OfflineError(
            "header patches need --mode pinned-header-workaround and a Vulkan-Headers or SPIRV-Headers provider"
        )
    if mode == HEADER_MODE and not header_patches:
        raise OfflineError(
            "the header workaround needs at least one reviewed --header-patch"
        )

    targets = {
        canonical(t["name"]): t for t in _read(job / "targets.json")["repositories"]
    }
    inventory = {
        canonical(r["name"]): r
        for r in _read(job / "dependency-inventory.json").get("repositories", [])
    }
    name = canonical(consumer)
    if name not in targets:
        raise OfflineError(f"{consumer} is not a repository of this job")
    if mode == "integration" and name not in INTEGRATION:
        raise OfflineError(f"integration-unsupported for {name}")
    target = targets[name]
    worktree = Path(target["path"]).resolve()
    head = offline_git.provider_head(
        khrdeps, worktree, name
    )  # committed, clean, no filters
    inv = inventory.get(name, {})
    kind = inv.get("profile") or "toolchain-only"

    profile_id = uuid.uuid4().hex
    root = (_dependency_root(job).resolve() / "profiles").resolve() / profile_id
    for other, t in targets.items():
        if offline_git.overlaps(root, Path(t["path"]).resolve()):
            raise OfflineError(
                f"the profile root overlaps job repository {other}; use another KHR_DEPENDENCY_ROOT"
            )
    root.mkdir(parents=True)
    source = root / "source"
    try:
        offline_git.snapshot(khrdeps, worktree, source, head)
        declared: list[dict] = []
        if kind not in ("toolchain-only", "npm") and inv.get("declaration"):
            # The committed HEAD's own declaration: a job may have changed a pin.
            try:
                declared = pins_mod.extract(
                    {"kind": kind, "path": inv["declaration"]}, source, head, allow
                )["pins"]
            except (khrdeps.PinError, ValueError) as exc:
                raise OfflineError(f"{name}: {exc}") from None
        route = _route(kind, declared)
        declared_providers = {PROVIDER_URLS.get(p.get("url", "")) for p in declared}
        if not set(header_patches) <= declared_providers:
            raise OfflineError(
                "a header patch names a provider this consumer doesn't declare"
            )

        providers_for_adapter: dict[str, Path] = {}
        snapshots = [
            {
                "role": "consumer",
                "name": name,
                "sha": head,
                "path": str(source),
                "jobPath": str(worktree),
            }
        ]
        outcomes, used, missing, ports, placements = [], set(), [], [], []
        frozen: dict[
            str, tuple[Path, str]
        ] = {}  # provider -> (snapshot, captured HEAD)
        for pin in declared:
            label = pin.get("subdir") or pin.get("name")
            if pin["kind"] == "unavailable":
                outcomes.append(
                    {"name": label, "status": "unavailable", "reason": pin["reason"]}
                )
                continue
            if pin["kind"] != "git":
                status = "adapter" if route in ("vvl", "cts") else "not-placed"
                outcomes.append({"name": label, "status": status, "kind": pin["kind"]})
                continue
            provider_name = PROVIDER_URLS.get(pin["url"])
            role, src, sha, extra = "pinned-baseline", None, None, {}
            if mode == HEADER_MODE and provider_name in header_patches:
                if provider_name not in targets:
                    raise OfflineError(
                        f"{provider_name} is not a repository of this job"
                    )
                try:  # the declared pin first: a cache miss is a pin request
                    mirror, base_sha = offline_git.resolve_pin(
                        khrdeps, cache, pin, label
                    )
                except OfflineError:
                    missing.append(pin)
                    outcomes.append(
                        {"name": label, "status": "missing", "role": HEADER_MODE}
                    )
                    continue
                provider = {
                    "path": Path(targets[provider_name]["path"]).resolve(),
                    "base": targets[provider_name]["base"],
                }
                src, extra = _header_port(
                    khrdeps,
                    mirror,
                    base_sha,
                    provider_name,
                    provider,
                    header_patches[provider_name],
                    root,
                    job,
                )
                role, sha = HEADER_MODE, extra["sha"]
                ports.append(provider_name)
            elif (
                mode == "integration"
                and provider_name in INTEGRATION.get(name, set())
                and provider_name in targets
            ):
                live = Path(targets[provider_name]["path"]).resolve()
                if provider_name not in frozen:
                    # Captured and frozen once: a later commit can't change the build,
                    # and every declaration of this provider records the same commit.
                    head_now = offline_git.provider_head(khrdeps, live, provider_name)
                    snap = root / "providers" / provider_name
                    offline_git.snapshot(khrdeps, live, snap, head_now)
                    frozen[provider_name] = (snap, head_now)
                src, sha = frozen[provider_name]
                extra = {"jobPath": str(live)}
                role = "integration"
                used.add(provider_name)
            if route == "in-tree":
                if src is None:
                    try:
                        src, sha = offline_git.resolve_pin(khrdeps, cache, pin, label)
                    except OfflineError:
                        missing.append(pin)
                        outcomes.append({"name": label, "status": "missing"})
                        continue
                placements.append(
                    (_place_at(pin), pin, label, provider_name, role, src, sha, extra)
                )
            elif route in ("vvl", "cts"):
                if src is not None:
                    key = pin.get("subdir") if route == "cts" else pin.get("name")
                    providers_for_adapter[key] = src
                    snapshots.append(
                        {
                            "role": role,
                            "name": provider_name,
                            "sha": sha,
                            "path": str(src),
                            **extra,
                        }
                    )
                outcomes.append({"name": label, "status": "adapter", "role": role})

        # Ancestors before descendants, so placing one never erases another.
        rels = [x[0] for x in placements]
        if len(rels) != len(set(rels)):
            raise OfflineError("two dependencies are declared at the same path")
        for rel, pin, label, provider_name, role, src, sha, extra in sorted(
            placements, key=lambda x: (x[0].count("/"), x[0])
        ):
            dest = _dest_in(source, rel)
            offline_git.replace(dest)
            offline_git.snapshot(khrdeps, src, dest, sha)
            snapshots.append(
                {
                    "role": role,
                    "name": provider_name or label,
                    "sha": sha,
                    "path": str(dest),
                    **extra,
                }
            )
            outcomes.append({"name": label, "status": "ready", "role": role})

        req = offline_git.write_pin_request(root, job.name, missing)
        adapter = None
        provider_args = [
            a
            for k, v in sorted(providers_for_adapter.items())
            for a in ("--provider", f"{k}={v}")
        ]
        scripts = "/app/skills/khr-validation/scripts"
        if route == "vvl":
            adapter = [
                "python3",
                "-B",
                f"{scripts}/vvl_offline_deps.py",
                str(source),
                "--job",
                str(job),
                *provider_args,
                "--dir",
                str(root / "dependencies"),
            ]
        elif route == "cts":
            adapter = [
                "python3",
                "-B",
                f"{scripts}/cts_offline_deps.py",
                "--job",
                str(job),
                "--repository",
                str(source),
                "--dependency-root",
                str(root / "cts"),
                *provider_args,
            ]
        ready = all(o["status"] in ("ready", "adapter") for o in outcomes)
        result = {
            "schemaVersion": 1,
            "profileId": profile_id,
            "mode": mode,
            "consumer": name,
            "consumerHead": head,
            "projectPath": target.get("projectPath"),
            "declaration": inv.get("declaration"),
            "dependencyProfile": kind,
            "source": str(source),
            "build": str(root / "build"),
            "dependencyRoot": str(root),
            "snapshots": snapshots,
            "inputs": outcomes,
            "adapter": adapter,
            "pinRequest": str(req) if req else None,
            "status": ("adapter-pending" if adapter else "ready")
            if ready
            else "partial",
            "absentProviderRoles": sorted(INTEGRATION.get(name, set()) - used)
            if mode == "integration"
            else [],
        }
        if mode == HEADER_MODE:
            result["workaround"] = {
                "reason": "server-mirror-compatibility",
                "testOnly": True,
                "neverPublish": True,
                "providers": sorted(ports),
            }
        offline_git.write_new(
            root / "profile.json", (json.dumps(result, indent=2) + "\n").encode()
        )
        return result
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--job", type=Path, required=True)
    ap.add_argument("--consumer", required=True)
    ap.add_argument("--mode", choices=MODES, default="pinned-baseline")
    ap.add_argument(
        "--header-patch", action="append", default=[], metavar="PROVIDER=PATH"
    )
    args = ap.parse_args(argv)
    patches: dict[str, Path] = {}
    for value in args.header_patch:
        provider, sep, path = value.partition("=")
        if not sep or not path or provider in patches:
            ap.error("--header-patch takes distinct PROVIDER=PATH entries")
        patches[provider] = Path(path)
    try:
        print(
            json.dumps(prepare(args.job, args.consumer, args.mode, patches), indent=2)
        )
    except OfflineError as exc:
        print(f"prepare_profile: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
