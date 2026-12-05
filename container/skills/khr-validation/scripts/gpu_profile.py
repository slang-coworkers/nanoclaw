#!/usr/bin/env python3
"""The GPU validation profile: headless Vulkan on the NVIDIA GPU, reproducibly.

The GPU profile is opt-in and reported separately from the CPU-only checks. It
pins the Vulkan environment so a check can't silently land on another driver.
The image also carries Mesa's software and other-vendor ICDs (lavapipe, Intel,
Radeon) and implicit layers.

- every inherited ``VK_*`` and ``MESA_*`` variable, ``LD_PRELOAD``, ``LD_AUDIT``
  and the display and vendor-selection variables are removed (headless; nothing
  can re-enable a layer, filter drivers or interpose on the loader);
- ``VK_DRIVER_FILES`` names only the profile's own headless NVIDIA manifest
  (``libEGL_nvidia.so.0``, ``api_version`` from the toolkit's
  ``/etc/vulkan/icd.d/nvidia_icd.json``, which names the GLX library);
- ``VK_LOADER_LAYERS_DISABLE=~implicit~`` turns off implicit layers (NVIDIA's,
  Mesa ``device_select``); explicit layers come only from a check's
  ``--gpu-layer-path`` (``VK_LAYER_PATH``);
- the loader is one exact file: ``--loader DIR`` (a pinned build; the image's
  loader 1.3.239 is older than 1.4 test pins) or the image's own. The probe
  copies it, read-only and named by its hash, into the profile and loads that
  copy. Checks put its directory first on ``LD_LIBRARY_PATH``, and its hash is
  re-verified before every check.

Commands::

    gpu_profile.py probe --job JOB_ROOT [--loader DIR]
    gpu_profile.py env   --job JOB_ROOT

``probe`` first invalidates any previous identity. It then creates a Vulkan
instance under exactly that environment and lists the physical devices
(``ctypes``; no ``vulkaninfo`` in the image). It requires at least one NVIDIA
discrete GPU and nothing else, then writes
``$KHR_DEPENDENCY_ROOT/gpu/gpu-identity.json``: device, driver and API version,
nvidia-smi view, the frozen loader and the environment. ``run_check.py
--resource gpu`` refuses to run without it and applies that same environment.

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

NVIDIA_ICD = "/etc/vulkan/icd.d/nvidia_icd.json"  # injected by the container toolkit
# The injected manifest points at libGLX_nvidia.so.0. On 11-29 that failed here
# ("Could not get vkCreateInstance ... Found no drivers"); on 12-04 it worked under
# the same conditions, with no driver change between. The EGL library works
# either way, so the profile writes its own manifest for it and pins that.
HEADLESS_LIBRARY = "libEGL_nvidia.so.0"
HEADLESS_ICD = "nvidia-headless-icd.json"
NVIDIA_VENDOR = 0x10DE
DISCRETE_GPU = 2
IDENTITY = "gpu-identity.json"
# Removed outright, besides every VK_* and MESA_* variable.
REMOVED = (
    "LD_PRELOAD",
    "LD_AUDIT",
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
    "__GLX_VENDOR_LIBRARY_NAME",
    "__EGL_VENDOR_LIBRARY_FILENAMES",
    "__EGL_VENDOR_LIBRARY_DIRS",
)


class GpuError(RuntimeError):
    """The GPU profile is not available as required (an infrastructure_error)."""


def _removed(key: str) -> bool:
    return key.startswith(("VK_", "MESA_")) or key in REMOVED


def dependency_root(job: Path) -> Path:
    return Path(os.environ.get("KHR_DEPENDENCY_ROOT") or job / ".khr-dependencies")


def identity_path(job: Path) -> Path:
    return dependency_root(job) / "gpu" / IDENTITY


def profile_env(
    base: dict[str, str],
    loader_dir: str | None,
    icd: str,
    layer_path: str | None = None,
) -> dict[str, str]:
    """``base`` with the GPU profile's Vulkan environment applied (an allowlist)."""
    env = {k: v for k, v in base.items() if not _removed(k)}
    env["VK_DRIVER_FILES"] = icd
    env["VK_LOADER_LAYERS_DISABLE"] = "~implicit~"
    if layer_path:
        env["VK_LAYER_PATH"] = layer_path
    env["NVIDIA_DRIVER_CAPABILITIES"] = base.get(
        "NVIDIA_DRIVER_CAPABILITIES", "compute,utility,graphics"
    )
    if loader_dir:
        rest = base.get("LD_LIBRARY_PATH")
        env["LD_LIBRARY_PATH"] = loader_dir + (":" + rest if rest else "")
    return env


# Runs in a child process so the loader variables apply to the loader it loads,
# which is the frozen copy by absolute path. Prints one JSON line.
_QUERY = r"""
import ctypes, json, os, sys
vk = ctypes.CDLL(os.environ["KHR_GPU_LOADER_FILE"])
class AppInfo(ctypes.Structure):
    _fields_ = [("sType", ctypes.c_int), ("pNext", ctypes.c_void_p), ("pApplicationName", ctypes.c_char_p),
                ("applicationVersion", ctypes.c_uint32), ("pEngineName", ctypes.c_char_p),
                ("engineVersion", ctypes.c_uint32), ("apiVersion", ctypes.c_uint32)]
class CreateInfo(ctypes.Structure):
    _fields_ = [("sType", ctypes.c_int), ("pNext", ctypes.c_void_p), ("flags", ctypes.c_uint32),
                ("pApplicationInfo", ctypes.POINTER(AppInfo)), ("enabledLayerCount", ctypes.c_uint32),
                ("ppEnabledLayerNames", ctypes.c_void_p), ("enabledExtensionCount", ctypes.c_uint32),
                ("ppEnabledExtensionNames", ctypes.c_void_p)]
version = ctypes.c_uint32(0)
try:
    vk.vkEnumerateInstanceVersion(ctypes.byref(version))
except AttributeError:
    version.value = 1 << 22  # a 1.0 loader has no vkEnumerateInstanceVersion
app = AppInfo(0, None, b"khr-gpu-probe", 1, b"khr", 1, version.value)
info = CreateInfo(1, None, 0, ctypes.pointer(app), 0, None, 0, None)
inst = ctypes.c_void_p()
rc = vk.vkCreateInstance(ctypes.byref(info), None, ctypes.byref(inst))
if rc != 0:
    print(json.dumps({"error": f"vkCreateInstance returned {rc}", "loaderVersion": version.value})); sys.exit(0)
count = ctypes.c_uint32(0)
vk.vkEnumeratePhysicalDevices(inst, ctypes.byref(count), None)
handles = (ctypes.c_void_p * count.value)()
vk.vkEnumeratePhysicalDevices(inst, ctypes.byref(count), handles)
devices = []
for h in handles:
    buf = ctypes.create_string_buffer(4096)  # VkPhysicalDeviceProperties; only the head is read
    vk.vkGetPhysicalDeviceProperties(ctypes.c_void_p(h), buf)
    u = (ctypes.c_uint32 * 5).from_buffer(buf)
    name = buf.raw[20:276].split(b"\0", 1)[0].decode("utf-8", "replace")
    devices.append({"apiVersion": u[0], "driverVersion": u[1], "vendorID": u[2], "deviceID": u[3],
                    "deviceType": u[4], "deviceName": name})
vk.vkDestroyInstance(inst, None)
print(json.dumps({"loaderVersion": version.value, "devices": devices}))
"""


def vk_version(v: int) -> str:
    return f"{v >> 22 & 0x7F}.{v >> 12 & 0x3FF}.{v & 0xFFF}"


def nvidia_driver(v: int) -> str:
    """NVIDIA packs its driver version as 10.8.8.6 bits."""
    return f"{v >> 22 & 0x3FF}.{v >> 14 & 0xFF}.{v >> 6 & 0xFF}"


def query_devices(env: dict[str, str]) -> dict[str, Any]:
    r = subprocess.run(
        [sys.executable, "-I", "-c", _QUERY],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    if r.returncode != 0:
        raise GpuError(f"Vulkan probe failed: {(r.stderr or r.stdout).strip()[-300:]}")
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise GpuError(f"Vulkan probe printed no result: {r.stdout[-200:]}") from None


def nvidia_smi() -> list[str]:
    if not shutil.which("nvidia-smi"):
        return []
    r = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,uuid,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return (
        [line.strip() for line in r.stdout.splitlines() if line.strip()]
        if r.returncode == 0
        else []
    )


def system_library(name: str) -> Path:
    """The system's ``name`` from the linker cache, by absolute real path."""
    r = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, check=False)
    for line in r.stdout.splitlines():
        if line.strip().startswith(f"{name} ") and "x86-64" in line:
            return Path(line.rsplit("=>", 1)[1].strip()).resolve()
    raise GpuError(f"the image has no {name}")


def image_loader() -> Path:
    """The image's own ``libvulkan.so.1``, as the dynamic linker would find it."""
    return system_library("libvulkan.so.1")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def colocated_deps(lib: Path) -> dict[str, Path]:
    """Libraries ``lib`` loads from its own directory (``$ORIGIN``), by soname.

    System libraries (libc, libdl, ...) resolve the same way from anywhere and
    are not copied. Without ``ldd`` (not a Linux host) there is nothing to add.
    """
    if not shutil.which("ldd"):
        return {}
    r = subprocess.run(["ldd", str(lib)], capture_output=True, text=True, check=False)
    deps = {}
    for line in r.stdout.splitlines():
        if "=>" not in line:
            continue
        name, rest = (x.strip() for x in line.split("=>", 1))
        path = rest.split(" (", 1)[0].strip()
        if (
            path
            and path != "not"
            and Path(path).resolve().parent == lib.resolve().parent
        ):
            deps[name] = Path(path).resolve()
    return deps


def _freeze_loader(job: Path, lib: Path) -> dict[str, Any]:
    """Copy the loader (and its colocated libraries) read-only into the profile.

    The directory is named by a hash over every copied file, so a different
    loader or dependency can never reuse an existing copy.
    """
    files = {"libvulkan.so.1": lib, **colocated_deps(lib)}
    hashes = {name: _sha256(path) for name, path in sorted(files.items())}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    dest_dir = identity_path(job).parent / "loader" / digest
    for name, path in files.items():
        dest = dest_dir / name
        if dest.is_file() and _sha256(dest) == hashes[name]:
            continue
        dest_dir.mkdir(parents=True, exist_ok=True)
        tmp = dest_dir / f".{name}.tmp"
        tmp.unlink(missing_ok=True)
        shutil.copyfile(path, tmp)
        tmp.chmod(0o444)
        tmp.replace(dest)
    return {
        "path": str(dest_dir / "libvulkan.so.1"),
        "dir": str(dest_dir),
        "sha256": hashes["libvulkan.so.1"],
        "files": hashes,
        "source": str(lib),
    }


def headless_icd(job: Path) -> tuple[Path, str, Path, str]:
    """Write the profile's headless ICD manifest.

    Returns (manifest, its sha256, driver library, its sha256). The manifest
    names the toolkit-injected ``libEGL_nvidia.so.0`` by its absolute real path,
    never a bare name that ``LD_LIBRARY_PATH`` (which starts with the
    job-writable frozen-loader directory) could redirect, and keeps the
    injected manifest's ``api_version``.
    """
    try:
        injected = json.loads(Path(NVIDIA_ICD).read_text(encoding="utf-8"))
        api = str(injected["ICD"]["api_version"])
    except (OSError, ValueError, KeyError, TypeError):
        raise GpuError(
            f"no usable NVIDIA ICD manifest at {NVIDIA_ICD}: the container has no GPU passthrough"
        ) from None
    library = system_library(HEADLESS_LIBRARY)
    body = {
        "file_format_version": "1.0.1",
        "ICD": {"library_path": str(library), "api_version": api},
    }
    data = (json.dumps(body, indent=2) + "\n").encode()
    out = identity_path(job).parent / HEADLESS_ICD
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(out)
    return out, hashlib.sha256(data).hexdigest(), library, _sha256(library)


def probe(
    job: Path,
    loader: str | None = None,
    query=query_devices,
    system_loader=image_loader,
) -> dict[str, Any]:
    job = job.resolve()
    out = identity_path(job)
    out.unlink(missing_ok=True)  # a failed probe must leave no usable identity
    icd, icd_sha, driver, driver_sha = headless_icd(job)
    if loader:
        lib = Path(loader).resolve() / "libvulkan.so.1"
        if not lib.is_file():
            raise GpuError(f"--loader {loader} has no libvulkan.so.1")
    else:
        lib = system_loader()
    frozen = {
        **_freeze_loader(job, lib.resolve()),
        "kind": "pinned" if loader else "image",
    }
    env = profile_env(dict(os.environ), frozen["dir"], str(icd))
    env["KHR_GPU_LOADER_FILE"] = frozen["path"]
    got = query(env)
    if got.get("error"):
        raise GpuError(f"no Vulkan instance under the GPU profile: {got['error']}")
    devices = got.get("devices") or []
    if not devices:
        raise GpuError("the NVIDIA ICD enumerated no physical device")
    others = [
        d
        for d in devices
        if d["vendorID"] != NVIDIA_VENDOR or d["deviceType"] != DISCRETE_GPU
    ]
    if others:
        names = ", ".join(d["deviceName"] for d in others)
        raise GpuError(
            f"the GPU profile selected a non-NVIDIA or non-discrete device: {names}"
        )
    for d in devices:
        d["api"] = vk_version(d["apiVersion"])
        d["driver"] = nvidia_driver(d["driverVersion"])
    record = {
        "schema": 3,
        "icd": str(icd),
        "icdSha256": icd_sha,
        "driverLibrary": str(driver),
        "driverSha256": driver_sha,
        "icdSource": NVIDIA_ICD,
        "loader": frozen,
        "loaderVersion": vk_version(got.get("loaderVersion", 0)),
        "devices": devices,
        "nvidiaSmi": nvidia_smi(),
        "env": {
            k: env[k]
            for k in ("VK_DRIVER_FILES", "VK_LOADER_LAYERS_DISABLE", "LD_LIBRARY_PATH")
            if k in env
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return record


def load_identity(job: Path) -> dict[str, Any]:
    path = identity_path(job.resolve())
    if not path.is_file():
        raise GpuError("no GPU identity: run gpu_profile.py probe first")
    ident = json.loads(path.read_text(encoding="utf-8"))
    if ident.get("schema") != 3:
        raise GpuError("the GPU identity is from an older profile: probe again")
    return ident


def env_for(
    job: Path, base: dict[str, str], layer_path: str | None = None
) -> dict[str, str]:
    """The environment a GPU check runs under: the probed one, never another.

    Every frozen loader file is re-verified by hash first; a changed or missing
    file is an infrastructure error, never a silent fallback to another loader.
    """
    ident = load_identity(job)
    loader = ident.get("loader") or {}
    folder = Path(loader.get("dir", ""))
    files = loader.get("files") or {"libvulkan.so.1": loader.get("sha256")}
    for name, digest in files.items():
        path = folder / name
        if not path.is_file() or _sha256(path) != digest:
            raise GpuError(
                f"the probed Vulkan loader changed or is missing ({name}): probe again"
            )
    icd = Path(ident.get("icd", ""))
    if not icd.is_file() or _sha256(icd) != ident.get("icdSha256"):
        raise GpuError("the probed ICD manifest changed or is missing: probe again")
    driver = Path(ident.get("driverLibrary", ""))
    if not driver.is_file() or _sha256(driver) != ident.get("driverSha256"):
        raise GpuError(
            "the probed NVIDIA driver library changed or is missing: probe again"
        )
    return profile_env(base, loader["dir"], str(icd), layer_path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--job", type=Path, required=True)
    p.add_argument("--loader", help="directory holding a pinned libvulkan.so.1")
    e = sub.add_parser("env")
    e.add_argument("--job", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "probe":
            rec = probe(args.job, args.loader)
            for d in rec["devices"]:
                print(f"GPU: {d['deviceName']} driver {d['driver']} Vulkan {d['api']}")
            print(
                f"loader {rec['loaderVersion']} ({rec['loader']['kind']}: {rec['loader']['source']})"
            )
            print(f"identity: {identity_path(args.job.resolve())}")
        else:
            env = env_for(args.job, dict(os.environ))
            for k in sorted(k for k in os.environ if _removed(k)):
                print(f"unset {k}")
            for k in ("VK_DRIVER_FILES", "VK_LOADER_LAYERS_DISABLE", "LD_LIBRARY_PATH"):
                if k in env:
                    print(f"export {k}={shlex.quote(env[k])}")
    except GpuError as exc:
        print(f"gpu_profile: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
