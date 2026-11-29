from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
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

DEQP_OUT = """Test case 'dEQP-VK.api.smoke.create_sampler'..
  Pass (Creating sampler succeeded)
Test case 'dEQP-VK.api.smoke.triangle'..
  {verdict}

DONE!

Test run totals:
  Passed:        {passed}/2 (50.0%)
  Failed:        {failed}/2 (50.0%)
  Not supported: {ns}/2 (0.0%)
  Warnings:      0/2 (0.0%)
  Waived:        0/2 (0.0%)
"""


class GpuProfile(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="khr-gpu-"))
        self.job = self.tmp / "agent" / "jobs" / "job-1"
        (self.job / "repos" / "r").mkdir(parents=True)
        self.env = mock.patch.dict(
            os.environ, {"KHR_DEPENDENCY_ROOT": str(self.job / ".deps")}
        )
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fake(self, *devices, error=None):
        def query(env):
            self.seen_env = env
            out = {
                "loaderVersion": (1 << 22) | (3 << 12) | 239,
                "devices": list(devices),
            }
            if error:
                out = {"error": error}
            return out

        return query

    def test_profile_env_pins_the_nvidia_icd_headless(self) -> None:
        base = {
            "VK_ICD_FILENAMES": "/x.json",
            "DISPLAY": ":0",
            "WAYLAND_DISPLAY": "w",
            "LD_LIBRARY_PATH": "/old",
            "PATH": "/bin",
        }
        env = gp.profile_env(base, "/pinned/lib")
        self.assertEqual(env["VK_DRIVER_FILES"], gp.NVIDIA_ICD)
        self.assertEqual(env["VK_LOADER_LAYERS_DISABLE"], "~implicit~")
        self.assertEqual(env["LD_LIBRARY_PATH"], "/pinned/lib:/old")
        for k in ("VK_ICD_FILENAMES", "DISPLAY", "WAYLAND_DISPLAY"):
            self.assertNotIn(k, env)
        self.assertEqual(env["PATH"], "/bin")

    def test_probe_records_the_nvidia_device(self) -> None:
        rec = gp.probe(self.job, query=self.fake(L40S))
        d = rec["devices"][0]
        self.assertEqual(
            (d["deviceName"], d["driver"], d["api"]),
            ("NVIDIA L40S", "595.91.7", "1.4.312"),
        )
        self.assertEqual(rec["loaderVersion"], "1.3.239")
        saved = json.loads(gp.identity_path(self.job).read_text())
        self.assertEqual(saved["devices"][0]["deviceName"], "NVIDIA L40S")
        self.assertEqual(self.seen_env["VK_DRIVER_FILES"], gp.NVIDIA_ICD)

    def test_probe_refuses_a_software_or_foreign_device(self) -> None:
        with self.assertRaisesRegex(
            gp.GpuError, "non-NVIDIA or non-discrete.*llvmpipe"
        ):
            gp.probe(self.job, query=self.fake(L40S, LAVAPIPE))
        self.assertFalse(gp.identity_path(self.job).exists())

    def test_probe_refuses_no_device_or_no_instance(self) -> None:
        with self.assertRaisesRegex(gp.GpuError, "no physical device"):
            gp.probe(self.job, query=self.fake())
        with self.assertRaisesRegex(gp.GpuError, "no Vulkan instance"):
            gp.probe(self.job, query=self.fake(error="vkCreateInstance returned -9"))

    def test_pinned_loader_is_hashed_and_required(self) -> None:
        lib = self.tmp / "loader"
        lib.mkdir()
        with self.assertRaisesRegex(gp.GpuError, "no libvulkan.so.1"):
            gp.probe(self.job, str(lib), query=self.fake(L40S))
        (lib / "libvulkan.so.1").write_bytes(b"loader")
        rec = gp.probe(self.job, str(lib), query=self.fake(L40S))
        self.assertEqual(rec["loader"]["dir"], str(lib.resolve()))
        self.assertEqual(len(rec["loader"]["sha256"]), 64)
        self.assertTrue(self.seen_env["LD_LIBRARY_PATH"].startswith(str(lib.resolve())))
        self.assertEqual(
            gp.env_for(self.job, {})["LD_LIBRARY_PATH"], str(lib.resolve())
        )

    def test_env_needs_a_probe(self) -> None:
        with self.assertRaisesRegex(gp.GpuError, "run gpu_profile.py probe first"):
            gp.env_for(self.job, {})

    def test_driver_and_api_decoding(self) -> None:
        self.assertEqual(gp.nvidia_driver(L40S["driverVersion"]), "595.91.7")
        self.assertEqual(gp.vk_version((1 << 22) | (4 << 12) | 7), "1.4.7")

    # -- run_check --resource gpu -------------------------------------------

    def check(self, *extra: str, cmd: list[str] | None = None) -> dict:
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
            "import os;print(os.environ.get('VK_DRIVER_FILES'), os.environ.get('DISPLAY'))",
        ]
        lease = self.tmp / "gpu.lock"
        with mock.patch.dict(
            os.environ, {"KHR_GPU_LEASE": str(lease), "DISPLAY": ":0"}
        ):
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
        gp.probe(self.job, query=self.fake(L40S))
        rec = self.check("--resource", "gpu")
        self.assertEqual(rec["result"], "passed")
        self.assertEqual(Path(rec["log"]).read_text().strip(), f"{gp.NVIDIA_ICD} None")
        self.assertEqual(rec["gpu"]["devices"], ["NVIDIA L40S"])
        self.assertEqual(rec["gpu"]["driver"], ["595.91.7"])
        self.assertTrue((self.tmp / "gpu.lock").exists())

    # -- deqp results ----------------------------------------------------------

    def deqp(
        self,
        verdict: str,
        passed: int,
        failed: int,
        ns: int = 0,
        expect: list[str] | None = None,
    ) -> dict:
        gp.probe(self.job, query=self.fake(L40S))
        out = self.tmp / "deqp.txt"
        out.write_text(
            DEQP_OUT.format(verdict=verdict, passed=passed, failed=failed, ns=ns)
        )
        extra = ["--resource", "gpu", "--test-framework", "deqp"]
        for e in expect or []:
            extra += ["--expect-test", e]
        return self.check(
            *extra, cmd=[sys.executable, "-c", f"print(open({str(out)!r}).read())"]
        )

    def test_deqp_failed_case_fails_the_check_even_on_exit_zero(self) -> None:
        rec = self.deqp("Fail (Image comparison failed)", 1, 1)
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "test-failures")
        )
        self.assertEqual(
            rec["testCounts"], {"run": 2, "passed": 1, "skipped": 0, "failed": 1}
        )

    def test_deqp_crash_fails_the_check(self) -> None:
        rec = self.deqp("Crash (Test process crashed)", 1, 0)
        self.assertEqual(rec["result"], "failed")

    def test_deqp_all_passed_and_expected_case(self) -> None:
        rec = self.deqp("Pass (Rendered)", 2, 0, expect=["dEQP-VK.api.smoke.triangle"])
        self.assertEqual(rec["result"], "passed")

    def test_deqp_expected_case_must_pass(self) -> None:
        rec = self.deqp(
            "NotSupported (no feature)",
            1,
            0,
            ns=1,
            expect=["dEQP-VK.api.smoke.triangle"],
        )
        self.assertEqual(
            (rec["result"], rec["failureKind"]), ("failed", "expected-test-not-passed")
        )

    def test_deqp_all_not_supported_is_skipped_and_none_is_not_run(self) -> None:
        gp.probe(self.job, query=self.fake(L40S))
        out = self.tmp / "ns.txt"
        out.write_text(
            "Test run totals:\n  Passed:        0/3 (0.0%)\n  Failed:        0/3 (0.0%)\n  Not supported: 3/3 (100.0%)\n"
        )
        rec = self.check(
            "--resource",
            "gpu",
            "--test-framework",
            "deqp",
            cmd=[sys.executable, "-c", f"print(open({str(out)!r}).read())"],
        )
        self.assertEqual(rec["result"], "skipped")
        rec = self.check(
            "--resource",
            "gpu",
            "--test-framework",
            "deqp",
            cmd=[sys.executable, "-c", "print('no totals')"],
        )
        self.assertEqual(rec["result"], "not_run")


if __name__ == "__main__":
    unittest.main()
