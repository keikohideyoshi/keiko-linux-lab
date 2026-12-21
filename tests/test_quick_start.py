"""Offline regression tests; no actual package or service operations."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("keiko_quick_start", ROOT / "Quick Start/quick_start.py")
qs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = qs
SPEC.loader.exec_module(qs)


def plan(**overrides):
    data = dict(desktop="i3", daily=False, audio=False, manager="", microcode="", intel=False,
                amd=False, nvidia="", phone=False, echo=False, care=False, tf=False,
                browser=False, aur=[], trim=False, inventory=False)
    data.update(overrides)
    return qs.Plan(**data)


class PlanTests(unittest.TestCase):
    def test_native_profiles_are_separate_and_deduplicated(self):
        for profile, required, prohibited in (
            ("i3", "i3-wm", "bspwm"),
            ("bspwm", "bspwm", "i3-wm"),
            ("hyprland", "hyprland", "i3-wm"),
            ("xfce4", "xfce4-session", "i3-wm"),
        ):
            with self.subTest(profile=profile):
                packages = qs.native_packages(plan(desktop=profile))
                self.assertIn(required, packages)
                self.assertNotIn(prohibited, packages)
                self.assertIn("base-devel", packages)
                self.assertIn("python", packages)
                self.assertNotIn("libreoffice-fresh", packages)
                self.assertEqual(len(packages), len(set(packages)))

    def test_optional_packages(self):
        packages = qs.native_packages(plan(daily=True, audio=True, manager="lightdm",
                                            microcode="amd-ucode", phone=True, care=True, echo=True))
        for name in ("pipewire-pulse", "lightdm-gtk-greeter", "libreoffice-fresh-hu",
                     "scrcpy", "android-tools", "amd-ucode", "deno", "pyside6"):
            self.assertIn(name, packages)

    def test_step_order(self):
        p = plan(amd=True, aur=["yay"], tf=True, echo=True, manager="lightdm", inventory=True)
        self.assertEqual(qs.planned_steps(p), ["native", "amd", "aur:yay", "desktop",
                                                "display", "tf", "echo", "inventory", "check"])

    def test_invalid_plan(self):
        for p in (plan(desktop="../bad"), plan(manager="sddm"),
                  plan(aur=["--bad"]), plan(browser=True), plan(daily="false")):
            with self.assertRaises(qs.Stop):
                p.validate()

    def test_hardware_detection_multiple_gpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i, (cls, vendor) in enumerate([("0x030000", "0x1002"), ("0x030200", "0x10de"),
                                                 ("0x020000", "0x8086")]):
                d = root / str(i)
                d.mkdir()
                (d / "class").write_text(cls)
                (d / "vendor").write_text(vendor)
            cpu = root / "cpuinfo"
            cpu.write_text("vendor_id : AuthenticAMD")
            self.assertEqual(qs.hardware(root, cpu), ({"0x1002", "0x10de"}, "amd-ucode"))


class CopyTests(unittest.TestCase):
    def test_profile_allowlists_resolve(self):
        for profile in ("bspwm", "hyprland", "xfce4"):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
                    entries = qs.desktop_entries(profile, Path(tmp))
                self.assertGreater(len(entries), 5)
                for source, dest, mode, action in entries:
                    self.assertTrue(source.is_file())
                    self.assertEqual(action, "ÚJ")
                    self.assertNotIn(dest.name, {"session.env", "local.lua", "local.conf", "schedule.json"})
                    self.assertIn(mode, (0o644, 0o755))

    def test_backup_keep_and_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            dest = home / ".config/bspwm/bspwmrc"
            dest.parent.mkdir(parents=True)
            dest.write_text("my old config")
            run = qs.private_dir(home / "run")
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
                entries = qs.desktop_entries("bspwm", home)
                qs.apply_entries(entries, home, run, False)
                self.assertEqual(dest.read_text(), "my old config")
                entries = qs.desktop_entries("bspwm", home)
                qs.apply_entries(entries, home, run, True)
            self.assertNotEqual(dest.read_text(), "my old config")
            self.assertEqual(list(run.glob("desktop-backup-*/.config/bspwm/bspwmrc"))[0].read_text(), "my old config")
            self.assertEqual(dest.stat().st_mode & 0o777, 0o755)

    def test_refuse_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".config").symlink_to(home)
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
                with self.assertRaises(qs.Stop):
                    qs.desktop_entries("bspwm", home)


class ResumeTests(unittest.TestCase):
    def test_resume_and_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = qs.private_dir(root / "run-20260101-000000-test")
            p = plan(amd=True)
            run = qs.Run(path, p, "test-commit", ["native"])
            run.save()
            restored = qs.recent_run(root)
            self.assertEqual(restored.completed, ["native"])
            with patch.object(restored, "step", return_value=True) as step, \
                 patch.object(qs, "choose", return_value="skip"), patch.object(qs, "yes", return_value=True):
                restored.execute()
            self.assertEqual([x.args[0] for x in step.call_args_list], ["desktop", "check"])
            self.assertEqual(json.loads((path / "state.json").read_text())["skipped"], ["amd"])
            self.assertIsNone(qs.recent_run(root))

    def test_failed_step_not_marked_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = qs.private_dir(Path(tmp) / "run")
            run = qs.Run(path, plan(), "commit")
            run.save()
            with patch.object(run, "step", side_effect=qs.Stop("fixture failure")), patch.object(qs, "yes", return_value=True):
                with self.assertRaises(qs.Stop):
                    run.execute()
            self.assertEqual(json.loads((path / "state.json").read_text())["completed"], [])

    def test_dry_run_never_creates_state(self):
        with patch.object(sys, "argv", ["quick_start.py", "--dry-run"]), \
             patch.object(qs, "preflight", return_value="commit"), \
             patch.object(qs, "design", return_value=plan()), \
             patch.object(qs, "state_root", side_effect=AssertionError("state accessed")):
            qs.main()

    def test_driver_delegates_review_then_root_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(nvidia="nvidia-open"), "commit")
            with patch.object(run, "call") as call, patch.object(qs, "yes", return_value=True), patch.object(qs, "installed", return_value=True):
                self.assertTrue(run.step("nvidia"))
            preview = call.call_args_list[0].args[0]
            actual = call.call_args_list[1].args[0]
            self.assertNotIn("--apply", preview)
            self.assertEqual(actual[:2], ["sudo", "bash"])
            self.assertIn("--confirm-compatible", actual)
            self.assertIn("--apply", actual)

    def test_native_declined_does_not_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(), "commit")
            with patch.object(run, "call"), patch.object(qs, "output", return_value="python"):
                with self.assertRaises(qs.Stop):
                    run.step("native")


if __name__ == "__main__":
    unittest.main()
