from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-deps" / "scripts"))

import khrdeps
import prepare_profile as pp

HEADERS_URL = "https://github.com/KhronosGroup/SPIRV-Headers.git"


def sh(cwd: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "T",
        "GIT_AUTHOR_EMAIL": "t@x",
        "GIT_COMMITTER_NAME": "T",
        "GIT_COMMITTER_EMAIL": "t@x",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    return subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, text=True, env=env
    ).stdout.strip()


def make_repo(path: Path, files: dict[str, str]) -> str:
    path.mkdir(parents=True)
    sh(path, "git", "init", "-q", "-b", "main")
    commit(path, files)
    return sh(path, "git", "rev-parse", "HEAD")


def commit(path: Path, files: dict[str, str], msg: str = "c") -> str:
    for rel, text in files.items():
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        (path / rel).write_text(text)
    sh(path, "git", "add", "-A")
    sh(path, "git", "commit", "-q", "-m", msg)
    return sh(path, "git", "rev-parse", "HEAD")


class PrepareProfile(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="khr-profile-"))
        self.cache = self.tmp / "cache"
        self.job = self.tmp / "agent" / "jobs" / "job-1"
        (self.job / "repos").mkdir(parents=True)
        self.allow = copy.deepcopy(khrdeps.load_allowlist())

        # SPIRV-Headers: the pin, then a newer committed job HEAD (the provider).
        self.headers = self.job / "repos" / "spirv-headers"
        self.pin = make_repo(
            self.headers, {"include/spirv.h": "v1\n", "CMakeLists.txt": "# h\n"}
        )
        self.headers_head = commit(self.headers, {"include/spirv.h": "v2 provider\n"})
        mirror = khrdeps.mirror_path(self.cache, "KhronosGroup/SPIRV-Headers")
        mirror.parent.mkdir(parents=True)
        sh(self.tmp, "git", "clone", "-q", "--bare", str(self.headers), str(mirror))

        # SPIRV-Tools: a DEPS consumer pinning SPIRV-Headers.
        self.tools = self.job / "repos" / "spirv-tools"
        deps = (
            f"vars = {{'h': '{self.pin}'}}\n"
            f"deps = {{'external/spirv-headers': '{HEADERS_URL}@' + Var('h')}}\n"
        )
        self.tools_head = make_repo(
            self.tools, {"DEPS": deps, "source/a.cpp": "int a;\n"}
        )

        self.targets = [
            {
                "name": "spirv-tools",
                "path": str(self.tools),
                "base": self.tools_head,
                "projectPath": "g/spirv-tools",
            },
            {
                "name": "spirv-headers",
                "path": str(self.headers),
                "base": self.pin,
                "projectPath": "g/spirv-headers",
            },
        ]
        self.inventory = [
            {"name": "spirv-tools", "profile": "deps", "declaration": "DEPS"},
            {"name": "spirv-headers", "profile": "toolchain-only"},
        ]
        self.write_job()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_job(self) -> None:
        (self.job / "targets.json").write_text(
            json.dumps({"repositories": self.targets})
        )
        (self.job / "dependency-inventory.json").write_text(
            json.dumps({"repositories": self.inventory})
        )

    def prepare(
        self, consumer: str, mode: str = "pinned-baseline", patches=None
    ) -> dict:
        with mock.patch.dict(
            os.environ, {"KHR_DEPENDENCY_ROOT": str(self.job / ".khr-dependencies")}
        ):
            return pp.prepare(self.job, consumer, mode, patches, self.allow, self.cache)

    def profiles(self) -> list[Path]:
        root = self.job / ".khr-dependencies" / "profiles"
        return sorted(root.iterdir()) if root.exists() else []

    def header_patch(self, files: dict[str, str], mode: str | None = None) -> Path:
        scratch = self.tmp / "port-scratch"
        shutil.rmtree(scratch, ignore_errors=True)
        sh(self.tmp, "git", "clone", "-q", str(self.headers), str(scratch))
        sh(scratch, "git", "checkout", "-q", self.pin)
        for rel, text in files.items():
            (scratch / rel).parent.mkdir(parents=True, exist_ok=True)
            (scratch / rel).write_text(text)
            if mode:
                os.chmod(scratch / rel, int(mode, 8))
        sh(scratch, "git", "add", "-A")
        patch = self.job / "header.patch"
        patch.write_text(sh(scratch, "git", "diff", "--cached", "--binary") + "\n")
        return patch

    # -- pinned baseline -------------------------------------------------------

    def test_baseline_freezes_consumer_and_places_the_declared_pin(self) -> None:
        r = self.prepare("spirv-tools")
        source = Path(r["source"])
        self.assertEqual(r["status"], "ready")
        self.assertEqual(r["consumer"], "SPIRV-Tools")
        self.assertEqual(sh(source, "git", "rev-parse", "HEAD"), self.tools_head)
        placed = source / "external/spirv-headers"
        self.assertEqual(sh(placed, "git", "rev-parse", "HEAD"), self.pin)
        self.assertEqual((placed / "include/spirv.h").read_text(), "v1\n")
        self.assertEqual(
            r["inputs"],
            [
                {
                    "name": "external/spirv-headers",
                    "status": "ready",
                    "role": "pinned-baseline",
                }
            ],
        )
        self.assertTrue(Path(r["dependencyRoot"], "profile.json").is_file())
        self.assertFalse(
            (self.tools / "external").exists(), "the job worktree is never touched"
        )

    def test_uncommitted_consumer_edit_is_refused_and_nothing_is_left(self) -> None:
        (self.tools / "source/a.cpp").write_text("int b;\n")
        with self.assertRaisesRegex(pp.OfflineError, "commit SPIRV-Tools edits"):
            self.prepare("spirv-tools")
        self.assertEqual(self.profiles(), [])

    def test_unknown_consumer_and_mode_are_refused(self) -> None:
        with self.assertRaisesRegex(pp.OfflineError, "not a repository of this job"):
            self.prepare("glslang")
        with self.assertRaisesRegex(pp.OfflineError, "unknown validation mode"):
            self.prepare("spirv-tools", "anything")

    def test_missing_pin_writes_a_request_and_marks_the_profile_partial(self) -> None:
        shutil.rmtree(khrdeps.mirror_path(self.cache, "KhronosGroup/SPIRV-Headers"))
        r = self.prepare("spirv-tools")
        self.assertEqual(r["status"], "partial")
        req = json.loads(Path(r["pinRequest"]).read_text())
        self.assertEqual(
            req,
            {
                "job": "job-1",
                "pins": [{"kind": "git", "url": HEADERS_URL, "ref": self.pin}],
            },
        )

    def test_the_profile_reads_the_committed_head_declaration(self) -> None:
        # The job moved its own pin: the profile follows HEAD, not the base inventory.
        newer = commit(
            self.tools,
            {
                "DEPS": f"vars = {{'h': '{self.headers_head}'}}\ndeps = {{'external/spirv-headers': '{HEADERS_URL}@' + Var('h')}}\n"
            },
        )
        sh(
            self.tmp,
            "git",
            "-C",
            str(khrdeps.mirror_path(self.cache, "KhronosGroup/SPIRV-Headers")),
            "fetch",
            "-q",
            str(self.headers),
            "main",
        )
        r = self.prepare("spirv-tools")
        self.assertEqual(r["consumerHead"], newer)
        self.assertEqual(
            sh(
                Path(r["source"]) / "external/spirv-headers", "git", "rev-parse", "HEAD"
            ),
            self.headers_head,
        )

    def rewrite_deps(
        self, path: str, extra_files: dict[str, str] | None = None
    ) -> None:
        deps = f"vars = {{'h': '{self.pin}'}}\ndeps = {{'{path}': '{HEADERS_URL}@' + Var('h')}}\n"
        self.tools_head = commit(self.tools, {"DEPS": deps, **(extra_files or {})})
        self.targets[0]["base"] = self.tools_head
        self.write_job()

    def test_dot_and_git_paths_are_refused(self) -> None:
        for path in (".", "./", "external/.git", ".git/x", "a//b"):
            with self.subTest(path=path):
                self.rewrite_deps(path)
                with self.assertRaisesRegex(pp.OfflineError, "no safe in-tree path"):
                    self.prepare("spirv-tools")
        self.assertEqual(self.profiles(), [])

    def test_committed_symlink_cannot_redirect_placement(self) -> None:
        (self.tools / "external").symlink_to(self.job / "repos")
        self.rewrite_deps("external/spirv-headers")
        with self.assertRaisesRegex(pp.OfflineError, "through a symlink"):
            self.prepare("spirv-tools")
        self.assertEqual(
            sh(self.headers, "git", "rev-parse", "HEAD"), self.headers_head
        )
        self.assertEqual(
            (self.headers / "include/spirv.h").read_text(), "v2 provider\n"
        )

    def test_profile_root_inside_a_job_repository_is_refused(self) -> None:
        env = {"KHR_DEPENDENCY_ROOT": str(self.tools / ".deps")}
        with (
            mock.patch.dict(os.environ, env),
            self.assertRaisesRegex(pp.OfflineError, "overlaps job repository"),
        ):
            pp.prepare(
                self.job, "spirv-tools", "pinned-baseline", None, self.allow, self.cache
            )
        self.assertFalse((self.tools / ".deps").exists())

    def test_hidden_edit_behind_index_flags_is_refused(self) -> None:
        sh(self.tools, "git", "update-index", "--assume-unchanged", "source/a.cpp")
        (self.tools / "source/a.cpp").write_text("int hidden;\n")
        self.assertEqual(sh(self.tools, "git", "status", "--porcelain"), "")
        with self.assertRaisesRegex(pp.OfflineError, "commit SPIRV-Tools edits"):
            self.prepare("spirv-tools")

    def test_staged_edit_restored_in_the_worktree_is_refused(self) -> None:
        (self.tools / "source/a.cpp").write_text("int staged;\n")
        sh(self.tools, "git", "add", "source/a.cpp")
        sh(self.tools, "git", "restore", "--source=HEAD", "--worktree", "source/a.cpp")
        self.assertEqual((self.tools / "source/a.cpp").read_text(), "int a;\n")
        with self.assertRaisesRegex(pp.OfflineError, "staged changes"):
            self.prepare("spirv-tools")

    def test_sparse_checkout_is_refused_explicitly(self) -> None:
        sh(self.tools, "git", "sparse-checkout", "set", "--no-cone", "/DEPS")
        with self.assertRaisesRegex(
            pp.OfflineError, "sparse checkouts are not supported"
        ):
            self.prepare("spirv-tools")

    # -- integration ---------------------------------------------------------

    def test_integration_uses_the_provider_job_head(self) -> None:
        r = self.prepare("spirv-tools", "integration")
        placed = Path(r["source"]) / "external/spirv-headers"
        self.assertEqual(sh(placed, "git", "rev-parse", "HEAD"), self.headers_head)
        self.assertEqual(r["inputs"][0]["role"], "integration")
        self.assertEqual(r["absentProviderRoles"], [])

    def test_integration_discloses_absent_provider_roles(self) -> None:
        self.targets = self.targets[:1]
        self.write_job()
        r = self.prepare("spirv-tools", "integration")
        self.assertEqual(r["absentProviderRoles"], ["SPIRV-Headers"])
        self.assertEqual(r["inputs"][0]["role"], "pinned-baseline")

    def test_integration_provider_must_be_committed(self) -> None:
        (self.headers / "include/spirv.h").write_text("dirty\n")
        with self.assertRaisesRegex(pp.OfflineError, "commit SPIRV-Headers edits"):
            self.prepare("spirv-tools", "integration")
        self.assertEqual(self.profiles(), [])

    def test_integration_is_unsupported_for_cts(self) -> None:
        cts = self.job / "repos" / "vk-gl-cts"
        head = make_repo(cts, {"external/fetch_sources.py": "PACKAGES = []\n"})
        self.targets.append({"name": "vk-gl-cts", "path": str(cts), "base": head})
        self.write_job()
        with self.assertRaisesRegex(pp.OfflineError, "integration-unsupported"):
            self.prepare("vk-gl-cts", "integration")

    # -- pinned-header workaround --------------------------------------------

    def test_header_port_is_one_reviewed_commit_on_the_declared_pin(self) -> None:
        patch = self.header_patch({"include/spirv.h": "v1 + ported change\n"})
        r = self.prepare(
            "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": patch}
        )
        placed = Path(r["source"]) / "external/spirv-headers"
        self.assertEqual(
            (placed / "include/spirv.h").read_text(), "v1 + ported change\n"
        )
        snap = next(
            s for s in r["snapshots"] if s["role"] == "pinned-header-workaround"
        )
        self.assertEqual(snap["baseSha"], self.pin)
        self.assertEqual(snap["providerHead"], self.headers_head)
        port = Path(r["dependencyRoot"]) / "header-ports/SPIRV-Headers"
        self.assertEqual(
            sh(port, "git", "rev-list", "--parents", "-n", "1", "HEAD").split()[1:],
            [self.pin],
        )
        self.assertTrue(Path(snap["patchPath"]).is_file())
        self.assertEqual(r["workaround"]["testOnly"], True)
        self.assertEqual(r["workaround"]["providers"], ["SPIRV-Headers"])

    def test_header_port_outside_include_or_registry_is_refused(self) -> None:
        patch = self.header_patch({"CMakeLists.txt": "# changed build\n"})
        with self.assertRaisesRegex(pp.OfflineError, "only include/ or registry/"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": patch}
            )
        self.assertEqual(self.profiles(), [])

    def test_header_port_rename_from_outside_include_is_refused(self) -> None:
        scratch = self.tmp / "port-scratch"
        sh(self.tmp, "git", "clone", "-q", str(self.headers), str(scratch))
        sh(scratch, "git", "checkout", "-q", self.pin)
        sh(scratch, "git", "mv", "CMakeLists.txt", "include/ported.h")
        patch = self.job / "header.patch"
        patch.write_text(
            sh(scratch, "git", "diff", "--cached", "-M", "--binary") + "\n"
        )
        self.assertIn("rename from CMakeLists.txt", patch.read_text())
        with self.assertRaisesRegex(pp.OfflineError, "only include/ or registry/"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": patch}
            )

    def test_missing_header_pin_gives_a_pin_request_not_a_failure(self) -> None:
        patch = self.header_patch({"include/spirv.h": "x\n"})
        shutil.rmtree(khrdeps.mirror_path(self.cache, "KhronosGroup/SPIRV-Headers"))
        r = self.prepare(
            "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": patch}
        )
        self.assertEqual(r["status"], "partial")
        self.assertEqual(
            r["inputs"],
            [
                {
                    "name": "external/spirv-headers",
                    "status": "missing",
                    "role": "pinned-header-workaround",
                }
            ],
        )
        self.assertTrue(Path(r["pinRequest"]).is_file())

    def test_header_port_may_not_add_executables(self) -> None:
        patch = self.header_patch({"include/run.sh": "#!/bin/sh\n"}, mode="755")
        with self.assertRaisesRegex(pp.OfflineError, "regular, non-executable"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": patch}
            )

    def test_header_patch_must_live_inside_the_job(self) -> None:
        patch = self.header_patch({"include/spirv.h": "x\n"})
        outside = self.tmp / "outside.patch"
        shutil.move(patch, outside)
        with self.assertRaisesRegex(pp.OfflineError, "inside this job"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"SPIRV-Headers": outside}
            )

    def test_header_mode_and_patches_go_together(self) -> None:
        patch = self.header_patch({"include/spirv.h": "x\n"})
        with self.assertRaisesRegex(
            pp.OfflineError, "need --mode pinned-header-workaround"
        ):
            self.prepare("spirv-tools", "pinned-baseline", {"SPIRV-Headers": patch})
        with self.assertRaisesRegex(
            pp.OfflineError, "at least one reviewed --header-patch"
        ):
            self.prepare("spirv-tools", "pinned-header-workaround")
        with self.assertRaisesRegex(pp.OfflineError, "need --mode"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"Vulkan-Docs": patch}
            )

    def test_header_patch_for_an_undeclared_provider_is_refused(self) -> None:
        patch = self.header_patch({"include/spirv.h": "x\n"})
        with self.assertRaisesRegex(pp.OfflineError, "doesn't declare"):
            self.prepare(
                "spirv-tools", "pinned-header-workaround", {"Vulkan-Headers": patch}
            )

    # -- adapter routes --------------------------------------------------------

    def add_vvl(self) -> Path:
        vvl = self.job / "repos" / "vulkan-validationlayers"
        kg = {
            "repos": [
                {
                    "name": "SPIRV-Headers",
                    "url": HEADERS_URL,
                    "sub_dir": "SPIRV-Headers",
                    "commit": self.pin,
                }
            ]
        }
        head = make_repo(vvl, {"scripts/known_good.json": json.dumps(kg)})
        self.targets.append(
            {"name": "vulkan-validationlayers", "path": str(vvl), "base": head}
        )
        self.inventory.append(
            {
                "name": "vulkan-validationlayers",
                "profile": "known-good",
                "declaration": "scripts/known_good.json",
            }
        )
        self.write_job()
        return vvl

    def test_vvl_profile_records_the_adapter_command(self) -> None:
        self.add_vvl()
        r = self.prepare("vulkan-validationlayers")
        self.assertEqual(r["status"], "adapter-pending")
        cmd = r["adapter"]
        self.assertTrue(cmd[2].endswith("/vvl_offline_deps.py"))
        self.assertEqual(cmd[3], r["source"])
        self.assertIn("--dir", cmd)
        self.assertNotIn("--provider", cmd)

    def test_vvl_integration_passes_a_frozen_provider_to_the_adapter(self) -> None:
        self.add_vvl()
        r = self.prepare("vulkan-validationlayers", "integration")
        cmd = r["adapter"]
        frozen = Path(r["dependencyRoot"]) / "providers/SPIRV-Headers"
        self.assertEqual(cmd[cmd.index("--provider") + 1], f"SPIRV-Headers={frozen}")
        self.assertIn("Vulkan-Headers", r["absentProviderRoles"])
        # A commit in the live provider after preparation changes nothing.
        commit(self.headers, {"include/spirv.h": "v3 later\n"})
        self.assertEqual(sh(frozen, "git", "rev-parse", "HEAD"), self.headers_head)
        self.assertEqual((frozen / "include/spirv.h").read_text(), "v2 provider\n")

    def test_provider_declared_twice_is_captured_once(self) -> None:
        vvl = self.job / "repos" / "vulkan-validationlayers"
        kg = {
            "repos": [
                {
                    "name": "SPIRV-Headers",
                    "url": HEADERS_URL,
                    "sub_dir": "SPIRV-Headers",
                    "commit": self.pin,
                },
                {
                    "name": "SPIRV-Headers-again",
                    "url": HEADERS_URL,
                    "sub_dir": "again",
                    "commit": self.pin,
                },
            ]
        }
        head = make_repo(vvl, {"scripts/known_good.json": json.dumps(kg)})
        self.targets.append(
            {"name": "vulkan-validationlayers", "path": str(vvl), "base": head}
        )
        self.inventory.append(
            {
                "name": "vulkan-validationlayers",
                "profile": "known-good",
                "declaration": "scripts/known_good.json",
            }
        )
        self.write_job()
        real = pp.offline_git.provider_head
        calls = []

        def advancing(khrdeps_mod, path, name):
            got = real(khrdeps_mod, path, name)
            if name == "SPIRV-Headers":
                calls.append(got)
                commit(self.headers, {"include/spirv.h": f"v{len(calls) + 2}\n"})
            return got

        with mock.patch.object(pp.offline_git, "provider_head", advancing):
            r = self.prepare("vulkan-validationlayers", "integration")
        self.assertEqual(len(calls), 1, "the provider HEAD is captured once")
        shas = {s["sha"] for s in r["snapshots"] if s["role"] == "integration"}
        self.assertEqual(shas, {self.headers_head})

    def test_vvl_header_port_reaches_the_adapter_as_a_provider(self) -> None:
        self.add_vvl()
        patch = self.header_patch({"include/spirv.h": "ported\n"})
        r = self.prepare(
            "vulkan-validationlayers",
            "pinned-header-workaround",
            {"SPIRV-Headers": patch},
        )
        port = Path(r["dependencyRoot"]) / "header-ports/SPIRV-Headers"
        cmd = r["adapter"]
        self.assertEqual(cmd[cmd.index("--provider") + 1], f"SPIRV-Headers={port}")

    def test_glslang_commits_form_is_placed_at_its_subdir(self) -> None:
        gl = self.job / "repos" / "glslang"
        kg = {
            "commits": [
                {
                    "name": "spirv-headers",
                    "site": "github",
                    "subrepo": "KhronosGroup/SPIRV-Headers",
                    "subdir": "External/spirv-tools/external/spirv-headers",
                    "commit": self.pin,
                }
            ]
        }
        head = make_repo(gl, {"known_good.json": json.dumps(kg)})
        self.targets.append({"name": "glslang", "path": str(gl), "base": head})
        self.inventory.append(
            {
                "name": "glslang",
                "profile": "known-good",
                "declaration": "known_good.json",
            }
        )
        self.write_job()
        r = self.prepare("glslang")
        self.assertEqual(r["status"], "ready")
        placed = Path(r["source"]) / "External/spirv-tools/external/spirv-headers"
        self.assertEqual(sh(placed, "git", "rev-parse", "HEAD"), self.pin)

    def add_glslang(self, commits: list[dict]) -> None:
        gl = self.job / "repos" / "glslang"
        head = make_repo(gl, {"known_good.json": json.dumps({"commits": commits})})
        self.targets.append({"name": "glslang", "path": str(gl), "base": head})
        self.inventory.append(
            {
                "name": "glslang",
                "profile": "known-good",
                "declaration": "known_good.json",
            }
        )
        self.write_job()

    def test_descendant_declared_first_survives_its_ancestor(self) -> None:
        tools_mirror = khrdeps.mirror_path(self.cache, "KhronosGroup/SPIRV-Tools")
        tools_mirror.parent.mkdir(parents=True, exist_ok=True)
        sh(self.tmp, "git", "clone", "-q", "--bare", str(self.tools), str(tools_mirror))
        self.add_glslang(
            [
                {
                    "name": "spirv-headers",
                    "site": "github",
                    "subrepo": "KhronosGroup/SPIRV-Headers",
                    "subdir": "External/spirv-tools/external/spirv-headers",
                    "commit": self.pin,
                },
                {
                    "name": "spirv-tools",
                    "site": "github",
                    "subrepo": "KhronosGroup/SPIRV-Tools",
                    "subdir": "External/spirv-tools",
                    "commit": self.tools_head,
                },
            ]
        )
        r = self.prepare("glslang")
        self.assertEqual(r["status"], "ready")
        src = Path(r["source"])
        self.assertEqual(
            sh(src / "External/spirv-tools", "git", "rev-parse", "HEAD"),
            self.tools_head,
        )
        self.assertEqual(
            sh(
                src / "External/spirv-tools/external/spirv-headers",
                "git",
                "rev-parse",
                "HEAD",
            ),
            self.pin,
        )

    def test_duplicate_destinations_are_refused(self) -> None:
        entry = {
            "name": "h",
            "site": "github",
            "subrepo": "KhronosGroup/SPIRV-Headers",
            "subdir": "External/h",
            "commit": self.pin,
        }
        self.add_glslang([entry, {**entry, "name": "h2"}])
        with self.assertRaisesRegex(pp.OfflineError, "same path"):
            self.prepare("glslang")

    def test_cli(self) -> None:
        env = {
            "KHR_DEPENDENCY_ROOT": str(self.job / ".khr-dependencies"),
            "KHR_DEPS_ROOT": str(self.cache),
        }
        with (
            mock.patch.dict(os.environ, env),
            mock.patch.object(pp, "prepare", wraps=pp.prepare) as spy,
        ):
            self.assertEqual(
                pp.main(["--job", str(self.job), "--consumer", "spirv-tools"]), 0
            )
        self.assertEqual(spy.call_args.args[2], "pinned-baseline")
        with self.assertRaises(SystemExit):
            pp.main(["--consumer", "spirv-tools"])


if __name__ == "__main__":
    unittest.main()
