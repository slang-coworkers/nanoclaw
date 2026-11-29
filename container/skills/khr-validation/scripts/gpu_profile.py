#!/usr/bin/env python3
"""The GPU validation profile: headless Vulkan on the NVIDIA GPU, reproducibly.

The GPU profile is opt-in and reported separately from the CPU-only checks.
It pins the Vulkan environment so a check can't silently land on another
driver. The image also carries Mesa's software and other-vendor ICDs (lavapipe,
Intel, Radeon) and implicit layers.

- ``VK_DRIVER_FILES`` names only the NVIDIA ICD the container toolkit injects
  (``/etc/vulkan/icd.d/nvidia_icd.json``);
- ``VK_LOADER_LAYERS_DISABLE=~implicit~`` turns off implicit layers (NVIDIA's,
  Mesa ``device_select``);
- ``VK_ICD_FILENAMES``, ``VK_ADD_DRIVER_FILES``, ``DISPLAY``,
  ``WAYLAND_DISPLAY`` and ``XDG_RUNTIME_DIR`` are removed: headless only;
- ``--loader DIR`` puts a pinned Vulkan loader build first on
  ``LD_LIBRARY_PATH``. The image's loader (1.3.239) is older than 1.4 test pins.

Commands::

    gpu_profile.py probe --job JOB_ROOT [--loader DIR]
    gpu_profile.py env   --job JOB_ROOT

``probe`` creates a Vulkan instance under exactly that environment and lists
the physical devices (``ctypes``; no ``vulkaninfo`` in the image). It requires
at least one NVIDIA discrete GPU and nothing else, then writes
``$KHR_DEPENDENCY_ROOT/gpu/gpu-identity.json``: device, driver and API version,
nvidia-smi view, loader path and hash, and the environment. ``run_check.py
--resource gpu`` refuses to run without it and applies that same environment.

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

NVIDIA_ICD = "/etc/vulkan/icd.d/nvidia_icd.json"
NVIDIA_VENDOR = 0x10DE
DISCRETE_GPU = 2
REMOVED = (
    "VK_ICD_FILENAMES",
    "VK_ADD_DRIVER_FILES",
    "VK_INSTANCE_LAYERS",
    "VK_LOADER_LAYERS_ENABLE",
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
)
IDENTITY = "gpu-identity.json"


class GpuError(RuntimeError):
    """The GPU profile is not available as required (an infrastructure_error)."""


def dependency_root(job: Path) -> Path:
    return Path(os.environ.get("KHR_DEPENDENCY_ROOT") or job / ".khr-dependencies")


def identity_path(job: Path) -> Path:
    return dependency_root(job) / "gpu" / IDENTITY


def profile_env(
    base: dict[str, str], loader: str | None = None, icd: str = NVIDIA_ICD
) -> dict[str, str]:
    """``base`` with the GPU profile's Vulkan environment applied."""
    env = {k: v for k, v in base.items() if k not in REMOVED}
    env["VK_DRIVER_FILES"] = icd
    env["VK_LOADER_LAYERS_DISABLE"] = "~implicit~"
    env["NVIDIA_DRIVER_CAPABILITIES"] = base.get(
        "NVIDIA_DRIVER_CAPABILITIES", "compute,utility,graphics"
    )
    if loader:
        env["LD_LIBRARY_PATH"] = loader + (
            ":" + base["LD_LIBRARY_PATH"] if base.get("LD_LIBRARY_PATH") else ""
        )
    return env


# Runs in a child process so LD_LIBRARY_PATH and the loader variables apply to
# the loader it dlopens. Prints one JSON line.
_QUERY = r"""
import ctypes, json, sys
vk = ctypes.CDLL("libvulkan.so.1")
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
    version.value = 1 << 22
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


def probe(job: Path, loader: str | None = None, query=query_devices) -> dict[str, Any]:
    job = job.resolve()
    if not Path(NVIDIA_ICD).is_file() and query is query_devices:
        raise GpuError(
            f"no NVIDIA Vulkan ICD at {NVIDIA_ICD}: the container has no GPU passthrough"
        )
    loader_info = None
    if loader:
        lib = Path(loader).resolve() / "libvulkan.so.1"
        if not lib.is_file():
            raise GpuError(f"--loader {loader} has no libvulkan.so.1")
        loader_info = {
            "dir": str(lib.parent),
            "sha256": hashlib.sha256(lib.read_bytes()).hexdigest(),
        }
        loader = str(lib.parent)
    env = profile_env(dict(os.environ), loader)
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
        "schema": 1,
        "icd": NVIDIA_ICD,
        "loader": loader_info,
        "loaderVersion": vk_version(got.get("loaderVersion", 0)),
        "devices": devices,
        "nvidiaSmi": nvidia_smi(),
        "env": {
            k: env[k]
            for k in ("VK_DRIVER_FILES", "VK_LOADER_LAYERS_DISABLE", "LD_LIBRARY_PATH")
            if k in env
        },
    }
    out = identity_path(job)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return record


def load_identity(job: Path) -> dict[str, Any]:
    path = identity_path(job.resolve())
    if not path.is_file():
        raise GpuError("no GPU identity: run gpu_profile.py probe first")
    return json.loads(path.read_text(encoding="utf-8"))


def env_for(job: Path, base: dict[str, str]) -> dict[str, str]:
    """The environment a GPU check runs under: the probed one, never another."""
    ident = load_identity(job)
    loader = (ident.get("loader") or {}).get("dir")
    return profile_env(base, loader, ident.get("icd", NVIDIA_ICD))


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
                f"loader {rec['loaderVersion']} ({(rec['loader'] or {}).get('dir', 'image loader')})"
            )
            print(f"identity: {identity_path(args.job.resolve())}")
        else:
            env = env_for(args.job, dict(os.environ))
            for k in REMOVED:
                print(f"unset {k}")
            for k in ("VK_DRIVER_FILES", "VK_LOADER_LAYERS_DISABLE", "LD_LIBRARY_PATH"):
                if k in env:
                    print(f"export {k}={json.dumps(env[k])}")
    except GpuError as exc:
        print(f"gpu_profile: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
