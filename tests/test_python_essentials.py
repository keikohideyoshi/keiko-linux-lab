"""Offline regression fixtures for Python Essentials (no pip/network/sudo)."""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import venv


ROOT = Path(__file__).resolve().parents[1]
ESS = ROOT / "Python Essentials"
INSTALL = ESS / "install.sh"


class EssentialsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = dict(os.environ, XDG_DATA_HOME=str(self.root / "xdg"))

    def run_script(self, *args):
        return subprocess.run(
            ["bash", str(INSTALL), *map(str, args)],
            env=self.env, text=True, capture_output=True, timeout=30
        )

    def shell_function(self, code, *args):
        return subprocess.run(
            ["bash", "-c", 'source "$1"; shift; ' + code, "_", str(INSTALL), *map(str, args)],
            env=self.env, text=True, capture_output=True, timeout=30
        )

    def test_default_preview_has_no_side_effects(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ELŐNÉZET", result.stdout)
        self.assertFalse((self.root / "xdg").exists())

    def test_preview_custom_path_with_spaces(self):
        target = self.root / "my app" / ".venv"
        result = self.run_script("--dry-run", "--venv", target, "--no-browser")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(target), result.stdout)
        self.assertIn("Chromium letöltés: ki", result.stdout)
        self.assertFalse(target.exists())

    def test_conflicting_modes_fail(self):
        self.assertNotEqual(self.run_script("--check", "--apply").returncode, 0)

    def test_check_disallows_system_install(self):
        self.assertNotEqual(self.run_script("--check", "--system").returncode, 0)

    def test_missing_argument_fails(self):
        self.assertNotEqual(self.run_script("--venv").returncode, 0)
        self.assertNotEqual(self.run_script("--python", "--apply").returncode, 0)

    def test_unknown_option_fails(self):
        self.assertNotEqual(self.run_script("--bad-option").returncode, 0)

    def test_distro_classification(self):
        for id_, like, expected in (
            ("endeavouros", "arch", "arch"), ("linuxmint", "ubuntu debian", "debian"),
            ("unknown", "arch", "arch"), ("fedora", "", "fedora"),
            ("rocky", "rhel", "fedora"), ("nixos", "", "nixos"),
            ("opensuse", "suse", "other"),
        ):
            with self.subTest(id=id_):
                r = self.shell_function('distro_family "$1" "$2"', id_, like)
                self.assertEqual(r.stdout.strip(), expected)

    def test_arch_plan_full_upgrade(self):
        result = self.shell_function("native_plan arch")
        self.assertEqual(result.returncode, 0)
        self.assertIn("pacman -Syu --needed", result.stdout)
        self.assertIn("tk ", result.stdout)
        self.assertNotIn("--noconfirm", result.stdout)

    def test_debian_plan(self):
        result = self.shell_function("native_plan debian")
        self.assertEqual(result.returncode, 0)
        self.assertIn("apt-get update", result.stdout)
        self.assertIn("python3-venv", result.stdout)
        self.assertIn("libasound2(t64)", result.stdout)

    def test_fedora_plan(self):
        result = self.shell_function("native_plan fedora")
        self.assertEqual(result.returncode, 0)
        self.assertIn("dnf install", result.stdout)
        self.assertIn("python3-tkinter", result.stdout)

    def test_nixos_plan_is_manual(self):
        result = self.shell_function("native_plan nixos")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("sudo ", result.stdout)

    def test_apt_native_name_choice(self):
        result = self.shell_function(
            'apt-cache() { printf "Package: %s\nVersion: 1\n" "$2"; }; apt_choice libasound2t64 libasound2'
        )
        self.assertEqual(result.stdout.strip(), "libasound2t64")
        result = self.shell_function(
            'apt-cache() { return 100; }; apt_choice libasound2t64 libasound2'
        )
        self.assertEqual(result.stdout.strip(), "libasound2")

    def test_symlink_refused(self):
        target = self.root / "real"
        target.mkdir()
        link = self.root / "linked"
        link.symlink_to(target, target_is_directory=True)
        self.assertNotEqual(self.run_script("--dry-run", "--venv", link).returncode, 0)
        self.assertNotEqual(self.run_script("--dry-run", "--venv", str(link) + "/").returncode, 0)

    def test_invalid_existing_directory_is_untouched(self):
        target = self.root / "existing"
        target.mkdir()
        sentinel = target / "important.txt"
        sentinel.write_text("keep")
        result = self.run_script("--apply", "--venv", target, "--no-browser")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(), "keep")
        self.assertEqual(list(target.iterdir()), [sentinel])

    def test_actual_venv_validation_and_stale_abi(self):
        target = self.root / "real venv"
        venv.EnvBuilder(with_pip=False).create(target)
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        result = self.shell_function('validate_venv "$1" "$2"', target, version)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.shell_function('validate_venv "$1" "$2"', target, "3.0")
        self.assertNotEqual(result.returncode, 0)
        cfg = target / "pyvenv.cfg"
        original = cfg.read_text()
        cfg.write_text(re.sub(r"(?m)^version\s*=.*$", "version = 3.0.0", original))
        self.assertNotEqual(self.shell_function('validate_venv "$1"', target).returncode, 0)
        cfg.write_text(re.sub(r"(?m)^include-system-site-packages\s*=.*$",
                              "include-system-site-packages = true", original))
        self.assertNotEqual(self.shell_function('validate_venv "$1"', target).returncode, 0)

    def test_requirements_and_checker_in_sync(self):
        req = {
            re.match(r"[A-Za-z0-9_-]+", line)[0] for line in
            (ESS / "requirements.txt").read_text().splitlines()
            if line.strip() and not line.startswith("#")
        }
        code = ast.parse((ESS / "check.py").read_text())
        modules = next(ast.literal_eval(n.value) for n in code.body
                       if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                       and n.targets[0].id == "MODULES")
        self.assertEqual(req, set(modules))

    @unittest.skipIf(os.geteuid() == 0, "Installer correctly refuses root")
    def test_apply_and_check_flow_with_fake_interpreter(self):
        # The fake interpreter records only the requested commands. No package
        # manager or pip is executed. Real venv rejection is tested separately.
        fake = self.root / "fake-python"
        log = self.root / "calls.jsonl"
        self.env["MOCK_TF_LOG"] = str(log)
        fake.write_text(
            "#!" + sys.executable + "\n" + r'''
import json, os, pathlib, shutil, sys
args = sys.argv[1:]
with open(os.environ["MOCK_TF_LOG"], "a") as f:
    f.write(json.dumps(args) + "\n")
if args[:2] == ["-I", "-c"]:
    if "Select a base interpreter" in args[2]:
        print("3.12")
elif args[:3] == ["-I", "-m", "venv"]:
    path = pathlib.Path(args[3])
    (path / "bin").mkdir(parents=True)
    (path / "pyvenv.cfg").write_text("version = 3.12.0\n")
    shutil.copy2(sys.argv[0], path / "bin/python")
elif args[:2] == ["-Im", "playwright"]:
    pass
''',
            encoding="utf-8",
        )
        fake.chmod(0o755)
        target = self.root / "mock venv"
        result = self.run_script("--apply", "--python", fake, "--venv", target, "--no-browser")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        pip_install = next(a for a in calls if a[:2] == ["-Im", "pip"] and "install" in a)
        self.assertIn("--require-virtualenv", pip_install)
        self.assertIn("--isolated", pip_install)
        self.assertIn("--only-binary=:all:", pip_install)
        self.assertIn("--no-binary=odfpy", pip_install)
        self.assertNotIn("--upgrade", pip_install)
        self.assertFalse(any("playwright" in a for a in calls))
        result = self.run_script("--apply", "--python", fake, "--venv", target, "--upgrade")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertIn(["-Im", "playwright", "install", "chromium"], calls)
        self.assertTrue(any("install" in a and "--upgrade" in a for a in calls))
        log.write_text("")
        result = self.run_script("--check", "--venv", target, "--no-browser")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertFalse(any("install" in a or "venv" in a for a in calls))


if __name__ == "__main__":
    unittest.main()
