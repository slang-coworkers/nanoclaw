from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import gpu_profile as gp
import run_check

L40S = {
    "apiVersion": (1 << 22) | (4 << 12) | 312,
    "driverVersion": (595 << 22) | (91 << 14) | (7 << 6),
    "vendorID": 0x10DE,
    "deviceID": 0x26B9,
    "deviceType": 2,
    "deviceName": "NVIDIA L40S",
}
LAVAPIPE = {
    **L40S,
    "vendorID": 0x10005,
    "deviceType": 4,
    "deviceName": "llvmpipe (LLVM 15.0.6, 256 bits)",
}


def deqp_output(
    cases: list[tuple[str, str | None]], totals: tuple[int, int, int, int] | None
) -> str:
    out = []
    for name, verdict in cases:
        out.append(f"Test case '{name}'..")
        if verdict:
            out.append(f"  {verdict} (detail)")
    if totals:
        passed, failed, ns, run = totals
        out += [
            "",
            "DONE!",
            "",
            "Test run totals:",
            f"  Passed:        {passed}/{run} (0.0%)",
            f"  Failed:        {failed}/{run} (0.0%)",
            f"  Not supported: {ns}/{run} (0.0%)",
            f"  Warnings:      0/{run} (0.0%)",
            f"  Waived:        0/{run} (0.0%)",
        ]
    return "\n".join(out) + "\n"


class GpuProfile(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="khr-gpu-"))
        self.job = self.tmp / "agent" / "jobs" / "job-1"
        (self.job / "repos" / "r").mkdir(parents=True)
        self.lock = self.tmp / "shared" / ".khr-gpu.lock"
        self.lock.parent.mkdir()
        self.lock.touch()
        self.image_lib = self.tmp / "image" / "libvulkan.so.1"
        self.image_lib.parent.mkdir()
        self.image_lib.write_bytes(b"image loader 1.3.239")
        self.env = mock.patch.dict(
            os.environ,
            {
                "KHR_DEPENDENCY_ROOT": str(self.job / ".deps"),
                "KHR_GPU_LEASE": str(self.lock),
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        injected = self.tmp / "nvidia_icd.json"
        injected.write_text(
            '{"file_format_version":"1.0.1","ICD":{"library_path":"libGLX_nvidia.so.0","api_version":"1.4.329"}}'
        )
        icd_patch = mock.patch.object(gp, "NVIDIA_ICD", str(injected))
        icd_patch.start()
        self.addCleanup(icd_patch.stop)
        self.egl = self.tmp / "driver" / "libEGL_nvidia.so.595.91.07"
        self.egl.parent.mkdir()
        self.egl.write_bytes(b"nvidia egl driver")
        lib_patch = mock.patch.object(gp, "system_library", lambda name: self.egl)
        lib_patch.start()
        self.addCleanup(lib_patch.stop)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, *devices, error=None):
        def query(env):
            self.seen_env = env
            if error:
                return {"error": error}
            return {
                "loaderVersion": (1 << 22) | (3 << 12) | 239,
                "devices": list(devices),
            }

        return query

    def probe(self, *devices, loader=None, error=None):
        return gp.probe(
            self.job,
            loader,
            query=self.fake(*devices, error=error),
            system_loader=lambda: self.image_lib,
        )

    # -- environment -----------------------------------------------------------

    def test_profile_env_is_an_allowlist(self) -> None:
        base = {
            "VK_ICD_FILENAMES": "/x.json",
            "VK_LOADER_LAYERS_ALLOW": "*",
            "VK_ADD_LAYER_PATH": "/evil",
            "VK_LOADER_DRIVERS_SELECT": "*lvp*",
            "MESA_LOADER_DRIVER_OVERRIDE": "llvmpipe",
            "LD_PRELOAD": "/evil.so",
            "LD_AUDIT": "/audit.so",
            "DISPLAY": ":0",
            "LD_LIBRARY_PATH": "/old",
            "PATH": "/bin",
        }
        env = gp.profile_env(
            base, "/frozen", "/profile/headless.json", layer_path="/job/layers"
        )
        self.assertEqual(env["VK_DRIVER_FILES"], "/profile/headless.json")
        self.assertEqual(env["VK_LOADER_LAYERS_DISABLE"], "~implicit~")
        self.assertEqual(env["VK_LAYER_PATH"], "/job/layers")
        self.assertEqual(env["LD_LIBRARY_PATH"], "/frozen:/old")
        for k in (
            "VK_ICD_FILENAMES",
            "VK_LOADER_LAYERS_ALLOW",
            "VK_ADD_LAYER_PATH",
            "VK_LOADER_DRIVERS_SELECT",
            "MESA_LOADER_DRIVER_OVERRIDE",
            "LD_PRELOAD",
            "LD_AUDIT",
            "DISPLAY",
        ):
            self.assertNotIn(k, env)
        self.assertEqual(env["PATH"], "/bin")

    # -- probe -----------------------------------------------------------------

    def test_probe_records_the_nvidia_device_and_a_frozen_loader(self) -> None:
        rec = self.probe(L40S)
        d = rec["devices"][0]
        self.assertEqual(
            (d["deviceName"], d["driver"], d["api"]),
            ("NVIDIA L40S", "595.91.7", "1.4.312"),
        )
        self.assertEqual(rec["loader"]["kind"], "image")
        frozen = Path(rec["loader"]["path"])
        self.assertEqual(frozen.read_bytes(), b"image loader 1.3.239")
        self.assertTrue(frozen.is_relative_to(gp.identity_path(self.job).parent))
        self.assertEqual(self.seen_env["KHR_GPU_LOADER_FILE"], str(frozen))
        self.assertTrue(
            self.seen_env["LD_LIBRARY_PATH"].startswith(rec["loader"]["dir"])
        )

    def test_probe_refuses_a_software_or_foreign_device(self) -> None:
        with self.assertRaisesRegex(
            gp.GpuError, "non-NVIDIA or non-discrete.*llvmpipe"
        ):
            self.probe(L40S, LAVAPIPE)
        self.assertFalse(gp.identity_path(self.job).exists())

    def test_probe_refuses_no_device_or_no_instance(self) -> None:
        with self.assertRaisesRegex(gp.GpuError, "no physical device"):
            self.probe()
        with self.assertRaisesRegex(gp.GpuError, "no Vulkan instance"):
            self.probe(error="vkCreateInstance returned -9")

    def test_a_failed_reprobe_leaves_no_usable_identity(self) -> None:
        self.probe(L40S)
        self.assertTrue(gp.identity_path(self.job).exists())
        with self.assertRaises(gp.GpuError):
            self.probe()
        with self.assertRaisesRegex(gp.GpuError, "probe first"):
            gp.env_for(self.job, {})

    def test_pinned_loader_is_frozen_and_verified(self) -> None:
        pinned = self.tmp / "pinned"
        pinned.mkdir()
        with self.assertRaisesRegex(gp.GpuError, "no libvulkan.so.1"):
            self.probe(L40S, loader=str(pinned))
        (pinned / "libvulkan.so.1").write_bytes(b"pinned 1.4.363")
        rec = self.probe(L40S, loader=str(pinned))
        self.assertEqual(rec["loader"]["kind"], "pinned")
        (pinned / "libvulkan.so.1").unlink()  # the original going away changes nothing
        self.assertEqual(
            gp.env_for(self.job, {})["LD_LIBRARY_PATH"], rec["loader"]["dir"]
        )
        frozen = Path(rec["loader"]["path"])
        frozen.chmod(0o644)
        frozen.write_bytes(b"swapped")
        with self.assertRaisesRegex(gp.GpuError, "changed or is missing"):
            gp.env_for(self.job, {})

    def test_colocated_loader_dependencies_are_frozen_too(self) -> None:
        pinned = self.tmp / "pinned2"
        pinned.mkdir()
        (pinned / "libvulkan.so.1").write_bytes(b"pinned loader")
        (pinned / "libvkhelper.so.2").write_bytes(b"private helper")
        deps = {"libvkhelper.so.2": (pinned / "libvkhelper.so.2").resolve()}
        with mock.patch.object(gp, "colocated_deps", return_value=deps):
            rec = self.probe(L40S, loader=str(pinned))
        frozen = Path(rec["loader"]["dir"])
        self.assertEqual((frozen / "libvkhelper.so.2").read_bytes(), b"private helper")
        self.assertEqual(
            set(rec["loader"]["files"]), {"libvulkan.so.1", "libvkhelper.so.2"}
        )
        helper = frozen / "libvkhelper.so.2"
        helper.chmod(0o644)
        helper.write_bytes(b"swapped")
        with self.assertRaisesRegex(gp.GpuError, "libvkhelper.so.2"):
            gp.env_for(self.job, {})

    def test_colocated_deps_reads_ldd(self) -> None:
        lib = self.tmp / "l" / "libvulkan.so.1"
        lib.parent.mkdir()
        lib.write_bytes(b"x")
        (lib.parent / "libvkhelper.so.2").write_bytes(b"y")
        out = (
            f"\tlinux-vdso.so.1 (0x00007ffd)\n\tlibvkhelper.so.2 => {lib.parent}/libvkhelper.so.2 (0x7f00)\n"
            "\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x7f01)\n"
        )
        done = mock.Mock(stdout=out)
        with (
            mock.patch.object(gp.shutil, "which", return_value="/usr/bin/ldd"),
            mock.patch.object(gp.subprocess, "run", return_value=done),
        ):
            self.assertEqual(
                gp.colocated_deps(lib),
                {"libvkhelper.so.2": (lib.parent / "libvkhelper.so.2").resolve()},
            )

    def test_headless_icd_manifest_uses_the_egl_library(self) -> None:
        rec = self.probe(L40S)
        manifest = json.loads(Path(rec["icd"]).read_text())
        self.assertEqual(
            manifest["ICD"],
            {"library_path": str(self.egl), "api_version": "1.4.329"},
        )
        self.assertEqual(self.seen_env["VK_DRIVER_FILES"], rec["icd"])
        self.assertEqual(gp.env_for(self.job, {})["VK_DRIVER_FILES"], rec["icd"])

    def test_tampered_headless_manifest_is_refused(self) -> None:
        rec = self.probe(L40S)
        Path(rec["icd"]).write_text(
            '{"ICD":{"library_path":"/tmp/evil.so","api_version":"1.4.329"}}'
        )
        with self.assertRaisesRegex(gp.GpuError, "ICD manifest changed"):
            gp.env_for(self.job, {})

    def test_changed_driver_library_is_refused(self) -> None:
        self.probe(L40S)
        self.egl.write_bytes(b"a different library")
        with self.assertRaisesRegex(gp.GpuError, "driver library changed"):
            gp.env_for(self.job, {})

    def test_missing_injected_manifest_means_no_passthrough(self) -> None:
        Path(gp.NVIDIA_ICD).unlink()
        with self.assertRaisesRegex(gp.GpuError, "no GPU passthrough"):
            self.probe(L40S)
        self.assertFalse(gp.identity_path(self.job).exists())

    def test_driver_and_api_decoding(self) -> None:
        self.assertEqual(gp.nvidia_driver(L40S["driverVersion"]), "595.91.7")
        self.assertEqual(gp.vk_version((1 << 22) | (4 << 12) | 7), "1.4.7")

    # -- run_check --resource gpu -------------------------------------------

    def check(
        self, *extra: str, cmd: list[str] | None = None, env: dict | None = None
    ) -> dict:
        argv = [
            "--job",
            str(self.job),
            "--kind",
            "validation",
            "--name",
            "gpu-smoke",
            "--repository",
            str(self.job / "repos" / "r"),
            *extra,
            "--",
        ]
        argv += cmd or [
            sys.executable,
            "-c",
            "import os;print(os.environ.get('VK_DRIVER_FILES'), os.environ.get('LD_PRELOAD'), os.environ.get('VK_LAYER_PATH'))",
        ]
        with mock.patch.dict(os.environ, {"LD_PRELOAD": "/evil.so", **(env or {})}):
            self.assertEqual(run_check.main(argv), 0)
        line = (
            (self.job / ".khr-validation" / "checks.jsonl").read_text().splitlines()[-1]
        )
        return json.loads(line)

    def test_gpu_check_without_a_probe_is_an_infrastructure_error(self) -> None:
        rec = self.check("--resource", "gpu")
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("infrastructure_error", "gpu-profile")
        )
        self.assertIn("probe first", Path(rec["log"]).read_text())

    def test_gpu_check_runs_under_the_probed_environment(self) -> None:
        self.probe(L40S)
        rec = self.check("--resource", "gpu")
        self.assertEqual(rec["result"], "passed")
        self.assertEqual(
            Path(rec["log"]).read_text().strip(),
            f"{gp.load_identity(self.job)['icd']} None None",
        )
        self.assertEqual(rec["gpu"]["devices"], ["NVIDIA L40S"])
        self.assertEqual(rec["gpu"]["loaderSha256"], gp._sha256(self.image_lib))

    def test_gpu_lock_is_created_when_the_shared_dir_is_writable(self) -> None:
        self.probe(L40S)
        self.lock.unlink()
        rec = self.check("--resource", "gpu")
        self.assertEqual(rec["result"], "passed")
        self.assertTrue(self.lock.is_file())

    def test_gpu_lock_missing_on_a_read_only_shared_dir_fails_closed(self) -> None:
        self.probe(L40S)
        self.lock.unlink()
        self.lock.parent.chmod(0o555)
        try:
            rec = self.check("--resource", "gpu")
        finally:
            self.lock.parent.chmod(0o755)
        self.assertEqual(rec["failureKind"], "gpu-profile")
        self.assertIn("no shared GPU lock", Path(rec["log"]).read_text())

    def test_layer_path_must_be_inside_the_job(self) -> None:
        self.probe(L40S)
        rec = self.check("--resource", "gpu", "--gpu-layer-path", str(self.tmp))
        self.assertEqual(rec["failureKind"], "gpu-profile")
        layers = self.job / "build" / "layers"
        layers.mkdir(parents=True)
        rec = self.check("--resource", "gpu", "--gpu-layer-path", str(layers))
        self.assertTrue(
            Path(rec["log"]).read_text().strip().endswith(str(layers.resolve()))
        )

    def test_deqp_library_override_is_refused(self) -> None:
        self.probe(L40S)
        rec = self.check(
            "--resource",
            "gpu",
            cmd=["./deqp-vk", "--deqp-vk-library-path=/other/libvulkan.so"],
        )
        self.assertEqual(rec["failureKind"], "gpu-profile")

    def test_nested_leased_check_is_refused(self) -> None:
        self.probe(L40S)
        rec = self.check("--resource", "gpu", env={"KHR_LEASE_HELD": "build"})
        self.assertEqual(
            (rec["result"], rec["failureKind"]),
            ("infrastructure_error", "nested-lease"),
        )

    def test_timeout_stops_the_whole_process_group(self) -> None:
        marker = self.tmp / "survivor"
        cmd = ["bash", "-c", f"(sleep 2; touch {marker}) & sleep 30"]
        rec = self.check("--timeout", "1", cmd=cmd)
        self.assertEqual(rec["result"], "timeout")
        time.sleep(3)
        self.assertFalse(marker.exists(), "a descendant outlived the check")

    def test_gpu_check_stops_descendants_left_after_a_normal_exit(self) -> None:
        self.probe(L40S)
        marker = self.tmp / "daemon"
        rec = self.check(
            "--resource",
            "gpu",
            cmd=["bash", "-c", f"(sleep 2; touch {marker}) & exit 0"],
        )
        self.assertEqual(rec["result"], "passed")
        time.sleep(3)
        self.assertFalse(marker.exists())

    def test_failed_build_stops_its_background_work(self) -> None:
        marker = self.tmp / "ninja"
        with mock.patch.dict(
            os.environ, {"KHR_BUILD_LEASE": str(self.tmp / "build.lock")}
        ):
            rec = self.check(
                "--resource",
                "build",
                cmd=["bash", "-c", f"(sleep 2; touch {marker}) & exit 1"],
            )
        self.assertEqual(rec["result"], "failed")
        time.sleep(3)
        self.assertFalse(
            marker.exists(), "a failed build left work running after its lease"
        )

    def test_second_signal_during_cleanup_cannot_orphan_the_command(self) -> None:
        import signal
        import subprocess as sp

        self.probe(L40S)
        marker = self.tmp / "stubborn"
        script = HERE.parent / "scripts" / "run_check.py"
        argv = [
            sys.executable,
            str(script),
            "--job",
            str(self.job),
            "--kind",
            "validation",
            "--name",
            "gpu-stubborn",
            "--repository",
            str(self.job / "repos" / "r"),
            "--resource",
            "gpu",
            "--",
            "bash",
            "-c",
            f"trap '' TERM; sleep 14; touch {marker}",
        ]
        start = time.monotonic()
        wrapper = sp.Popen(
            argv, env={**os.environ}, stdout=sp.DEVNULL, stderr=sp.DEVNULL
        )
        time.sleep(1)
        # The command ignores TERM, so cleanup waits its grace period, then KILLs.
        wrapper.send_signal(signal.SIGTERM)
        time.sleep(1)
        wrapper.send_signal(signal.SIGTERM)  # a second signal during that cleanup
        wrapper.wait(timeout=60)
        # An orphaned command would touch the marker at ~14 s: look past that.
        time.sleep(max(0.0, 17 - (time.monotonic() - start)))
        self.assertFalse(marker.exists(), "the command outlived its cancelled wrapper")

    def args(self, *cmd: str, resource: str | None = None):
        import argparse

        return argparse.Namespace(
            job=str(self.job),
            kind="validation",
            name="in-process",
            repository=str(self.job / "repos" / "r"),
            resource=resource,
            gpu_layer_path=None,
            profile=None,
            test_framework=None,
            expect_test=[],
            timeout=60,
            command=list(cmd),
        )

    def last_record(self) -> dict:
        return json.loads(
            (self.job / ".khr-validation" / "checks.jsonl").read_text().splitlines()[-1]
        )

    def test_signal_at_the_handoff_to_cleanup_still_cleans_up(self) -> None:
        import signal

        marker = self.tmp / "handoff"
        real = run_check._wait_exit

        def exited_then_signalled(proc, timeout, cancel):
            got = real(proc, timeout, cancel)
            os.kill(os.getpid(), signal.SIGTERM)  # lands right before cleanup
            return got

        cmd = ("bash", "-c", f"(sleep 2; touch {marker}) & exit 1")
        patched = mock.patch.object(run_check, "_wait_exit", exited_then_signalled)
        with patched, self.assertRaises(KeyboardInterrupt):
            run_check.run(self.args(*cmd))
        time.sleep(3)
        self.assertFalse(marker.exists(), "cleanup was skipped")
        self.assertEqual(self.last_record()["result"], "failed")  # its real result

    def test_a_cancelled_run_leaves_nothing_pending_for_the_next(self) -> None:
        import signal

        def cancel_soon():
            time.sleep(0.5)
            os.kill(os.getpid(), signal.SIGTERM)

        import threading

        threading.Thread(target=cancel_soon, daemon=True).start()
        with self.assertRaises(KeyboardInterrupt):
            run_check.run(self.args("sleep", "10"))
        rec = run_check.run(self.args(sys.executable, "-c", "print('ok')"))
        self.assertEqual(rec["result"], "passed")

    def test_waiting_for_a_held_lease_can_be_cancelled(self) -> None:
        import fcntl
        import signal
        import subprocess as sp

        self.probe(L40S)
        marker = self.tmp / "ran"
        holder = self.lock.open("r")
        fcntl.flock(holder, fcntl.LOCK_EX)  # another job holds the GPU
        try:
            script = HERE.parent / "scripts" / "run_check.py"
            argv = [
                sys.executable,
                str(script),
                "--job",
                str(self.job),
                "--kind",
                "validation",
                "--name",
                "gpu-queued",
                "--repository",
                str(self.job / "repos" / "r"),
                "--resource",
                "gpu",
                "--",
                "touch",
                str(marker),
            ]
            wrapper = sp.Popen(
                argv, env={**os.environ}, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True
            )
            time.sleep(1.5)
            wrapper.send_signal(signal.SIGTERM)
            out, _ = wrapper.communicate(timeout=20)
        finally:
            fcntl.flock(holder, fcntl.LOCK_UN)
            holder.close()
        self.assertEqual(wrapper.returncode, 130)
        self.assertIn('"cancelled"', out)
        self.assertFalse(marker.exists(), "the queued command ran anyway")
        self.assertEqual(self.last_record()["failureKind"], "cancelled")

    def test_worker_thread_calls_are_refused_before_anything_runs(self) -> None:
        import threading

        marker = self.tmp / "thread-ran"
        out = {}
        worker = threading.Thread(
            target=lambda: out.update(
                rec=run_check.run(self.args("touch", str(marker)))
            )
        )
        worker.start()
        worker.join(30)
        self.assertEqual(out["rec"]["failureKind"], "not-main-thread")
        self.assertFalse(marker.exists())

    def test_interrupted_handler_installation_restores_every_handler(self) -> None:
        import signal

        before = {sig: signal.getsignal(sig) for sig in run_check._Cancellation.SIGNALS}
        real = signal.signal
        calls = []

        def flaky(sig, handler):
            calls.append(sig)
            if len(calls) == 3:  # SIGINT arrives mid-installation
                raise KeyboardInterrupt
            return real(sig, handler)

        with (
            mock.patch.object(run_check.signal, "signal", flaky),
            self.assertRaises(KeyboardInterrupt),
        ):
            run_check._Cancellation().__enter__()
        self.assertEqual({sig: signal.getsignal(sig) for sig in before}, before)

    def test_signal_during_classification_keeps_the_real_record(self) -> None:
        import signal

        real = run_check.classify

        def signalled(*a, **k):
            os.kill(os.getpid(), signal.SIGTERM)
            return real(*a, **k)

        with (
            mock.patch.object(run_check, "classify", signalled),
            self.assertRaises(KeyboardInterrupt),
        ):
            run_check.run(self.args(sys.executable, "-c", "print('done')"))
        self.assertEqual(self.last_record()["result"], "passed")

    def test_signal_recorded_while_restoring_handlers_is_delivered(self) -> None:
        import signal

        c = run_check._Cancellation().__enter__()
        c._record(signal.SIGHUP, None)  # lands during restoration
        with self.assertRaises(KeyboardInterrupt):
            c.__exit__(None, None, None)

    def run_output(
        self, text: str, framework: str, *expect: str, code: int = 0
    ) -> dict:
        out = self.tmp / "out.txt"
        out.write_text(text)
        extra = ["--test-framework", framework]
        for e in expect:
            extra += ["--expect-test", e]
        return self.check(
            *extra,
            cmd=[
                sys.executable,
                "-c",
                f"import sys;print(open({str(out)!r}).read());sys.exit({code})",
            ],
        )

    def test_ctest_not_run_is_a_failure_not_a_skip(self) -> None:
        text = (
            "    Start 1: foo\n1/1 Test #1: foo ..............***Not Run   0.00 sec\n\n"
            "0% tests passed, 1 tests failed out of 1\n\nThe following tests FAILED:\n\t  1 - foo (Not Run)\n"
        )
        rec = self.run_output(text, "ctest", code=8)
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "test-failures")
        )
        self.assertEqual(rec["testCounts"]["skipped"], 0)

    def test_ctest_real_skip_is_skipped(self) -> None:
        text = "1/1 Test #1: foo ..............   ***Skipped   0.00 sec\n\n100% tests passed, 0 tests failed out of 1\n"
        self.assertEqual(self.run_output(text, "ctest")["result"], "skipped")

    def test_expected_test_names_match_exactly(self) -> None:
        gtest = "[==========] 1 test from 1 test suite ran.\n[       OK ] Suite.NotWanted (0 ms)\n[  PASSED  ] 1 test.\n"
        self.assertEqual(
            self.run_output(gtest, "gtest", "Wanted")["failureKind"],
            "expected-test-not-passed",
        )
        param = "[==========] 1 test from 1 test suite ran.\n[       OK ] Suite.Name/0 (0 ms)\n[  PASSED  ] 1 test.\n"
        self.assertEqual(
            self.run_output(param, "gtest", "Suite.Name")["failureKind"],
            "expected-test-not-passed",
        )
        self.assertEqual(
            self.run_output(param, "gtest", "Suite.Name/0")["result"], "passed"
        )
        ctest = "1/1 Test #1: NotWanted ........   Passed    0.01 sec\n\n100% tests passed, 0 tests failed out of 1\n"
        self.assertEqual(
            self.run_output(ctest, "ctest", "Wanted")["failureKind"],
            "expected-test-not-passed",
        )

    def test_env_exports_are_shell_quoted(self) -> None:
        import contextlib
        import io

        self.probe(L40S)
        buf = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"LD_LIBRARY_PATH": "$ORIGIN/../lib"}),
            contextlib.redirect_stdout(buf),
        ):
            self.assertEqual(gp.main(["env", "--job", str(self.job)]), 0)
        line = next(
            x
            for x in buf.getvalue().splitlines()
            if x.startswith("export LD_LIBRARY_PATH=")
        )
        self.assertIn("'", line)
        self.assertTrue(line.endswith(":$ORIGIN/../lib'"), line)

    def test_cpu_check_keeps_a_background_service_it_started(self) -> None:
        marker = self.tmp / "service"
        rec = self.check(cmd=["bash", "-c", f"(sleep 2; touch {marker}) & exit 0"])
        self.assertEqual(rec["result"], "passed")
        time.sleep(3)
        self.assertTrue(
            marker.exists(), "a setup/build command may leave a service running"
        )

    def test_sigterm_to_the_wrapper_stops_the_command_before_the_lease_goes(
        self,
    ) -> None:
        import signal
        import subprocess as sp

        self.probe(L40S)
        marker = self.tmp / "orphan"
        script = HERE.parent / "scripts" / "run_check.py"
        argv = [
            sys.executable,
            str(script),
            "--job",
            str(self.job),
            "--kind",
            "validation",
            "--name",
            "gpu-cancel",
            "--repository",
            str(self.job / "repos" / "r"),
            "--resource",
            "gpu",
            "--",
            "bash",
            "-c",
            f"sleep 3; touch {marker}",
        ]
        wrapper = sp.Popen(
            argv, env={**os.environ}, stdout=sp.DEVNULL, stderr=sp.DEVNULL
        )
        time.sleep(1)
        wrapper.send_signal(signal.SIGTERM)
        wrapper.wait(timeout=30)
        time.sleep(3)
        self.assertFalse(marker.exists(), "the command outlived its cancelled wrapper")

    # -- deqp results ----------------------------------------------------------

    def deqp(self, text: str, expect: list[str] | None = None, code: int = 0) -> dict:
        self.probe(L40S)
        out = self.tmp / "deqp.txt"
        out.write_text(text)
        extra = ["--resource", "gpu", "--test-framework", "deqp"]
        for e in expect or []:
            extra += ["--expect-test", e]
        return self.check(
            *extra,
            cmd=[
                sys.executable,
                "-c",
                f"import sys;print(open({str(out)!r}).read());sys.exit({code})",
            ],
        )

    def test_deqp_failed_case_fails_the_check_even_on_exit_zero(self) -> None:
        rec = self.deqp(
            deqp_output([("a.pass", "Pass"), ("a.fail", "Fail")], (1, 1, 0, 2))
        )
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "test-failures")
        )
        self.assertEqual(rec["testCounts"]["failed"], 1)

    def test_deqp_totals_are_not_double_counted(self) -> None:
        rec = self.deqp(deqp_output([("a.err", "InternalError")], (0, 1, 0, 1)))
        self.assertEqual(
            rec["testCounts"],
            {"run": 1, "passed": 0, "skipped": 0, "failed": 1, "interrupted": 0},
        )

    def test_deqp_crash_without_totals_is_failed_not_not_run(self) -> None:
        rec = self.deqp(
            deqp_output([("a.pass", "Pass"), ("a.crash", None)], None), code=139
        )
        self.assertEqual((rec["result"], rec["failureKind"]), ("failed", "interrupted"))

    def test_deqp_all_passed_and_expected_case(self) -> None:
        rec = self.deqp(
            deqp_output([("a.one", "Pass"), ("a.two", "QualityWarning")], (2, 0, 0, 2)),
            expect=["a.two"],
        )
        self.assertEqual(rec["result"], "passed")

    def test_deqp_expected_not_supported_case_is_skipped(self) -> None:
        rec = self.deqp(
            deqp_output([("a.one", "Pass"), ("a.two", "NotSupported")], (1, 0, 1, 2)),
            expect=["a.two"],
        )
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("skipped", "expected-not-supported")
        )

    def test_deqp_expected_case_missing_fails(self) -> None:
        rec = self.deqp(
            deqp_output([("a.one", "Pass")], (1, 0, 0, 1)), expect=["a.absent"]
        )
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "expected-test-not-passed")
        )

    def test_deqp_partial_summary_keeps_observed_failures(self) -> None:
        text = (
            deqp_output([("a.err", "InternalError")], None)
            + "Test run totals:\n  Passed:        0/1 (0.0%)\n"
        )
        rec = self.deqp(text)
        self.assertEqual(rec["result"], "failed")
        self.assertEqual(rec["testCounts"]["failed"], 1)

    def test_deqp_summary_with_mismatched_denominators_is_not_trusted(self) -> None:
        text = deqp_output([("a.err", "InternalError")], None) + (
            "Test run totals:\n  Passed:        0/1 (0%)\n  Failed:        0/2 (0%)\n  Not supported: 0/1 (0%)\n"
        )
        rec = self.deqp(text)
        self.assertEqual((rec["result"], rec["testCounts"]["failed"]), ("failed", 1))

    def test_deqp_summary_without_a_failed_line_is_not_trusted(self) -> None:
        text = deqp_output([("a.err", "InternalError")], None) + (
            "Test run totals:\n  Passed:        0/1 (0%)\n  Not supported: 0/1 (0%)\n"
        )
        rec = self.deqp(text)
        self.assertEqual((rec["result"], rec["testCounts"]["failed"]), ("failed", 1))

    def test_deqp_crash_before_any_case_is_failed(self) -> None:
        rec = self.deqp("", code=139)
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "no-tests-ran")
        )

    def test_deqp_all_not_supported_is_skipped_and_none_is_not_run(self) -> None:
        rec = self.deqp(deqp_output([("a.one", "NotSupported")], (0, 0, 1, 1)))
        self.assertEqual(rec["result"], "skipped")
        rec = self.deqp("no totals\n")
        self.assertEqual(rec["result"], "not_run")


if __name__ == "__main__":
    unittest.main()
