"""Offline regression tests; no actual package or service operations."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, call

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
        self.assertEqual(qs.planned_steps(p), ["system", "visual-packages", "desktop", "refresh-desktop",
                                                "display", "amd", "echo-packages", "tf", "echo",
                                                "aur:yay", "inventory", "check"])
        self.assertIn("otf-font-awesome", qs.visual_packages(p))
        self.assertNotIn("ttf-font-awesome", qs.native_packages(p))
        self.assertNotIn("vlc", qs.visual_packages(p))
        self.assertIn("vlc", qs.application_groups(p)["echo-packages"])

    def test_yay_before_dependents(self):
        p = plan(aur=["vmware-horizon-client", "yay"])
        self.assertLess(qs.planned_steps(p).index("aur:yay"),
                        qs.planned_steps(p).index("aur:vmware-horizon-client"))

    def test_inherited_font_alias_is_normalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "packages.txt"
            file.write_text("ttf-font-awesome otf-font-awesome\n")
            self.assertEqual(qs.read_packages(file), ["otf-font-awesome"])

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


    def test_initial_optional_choice_distinguishes_later_and_no(self):
        postponed = []
        with patch.object(qs, "choose", side_effect=["later", "no", "now"]):
            self.assertTrue(qs.optional_choice("Echo VLC", ("echo-packages", "echo"), postponed))
            self.assertFalse(qs.optional_choice("Cisco", ("aur:cisco-secure-client",), postponed))
            self.assertTrue(qs.optional_choice("yay", ("aur:yay",), postponed))
        self.assertEqual(postponed, ["echo-packages", "echo"])

    def test_initial_wizard_retains_postponed_aur_and_app_steps(self):
        postponed = []
        def select(question, options, default):
            if question.startswith("\nMelyik"):
                return "i3"
            if question in {"AUR: cisco-secure-client", "AUR: vmware-horizon-client"}:
                return "later"
            if question == "AUR: yay":
                return "now"
            if question.startswith("Echo VLC"):
                return "later"
            return "no"
        with patch.object(qs, "hardware", return_value=(set(), "")), \
             patch.object(qs, "installed", return_value=False), \
             patch.object(qs.shutil, "which", return_value=None), \
             patch.object(qs, "yes", return_value=False), \
             patch.object(qs, "choose", side_effect=select):
            p = qs.design(postponed)
        self.assertEqual(p.aur, ["yay", "cisco-secure-client", "vmware-horizon-client"])
        self.assertEqual(postponed, ["echo-packages", "echo", "aur:cisco-secure-client", "aur:vmware-horizon-client"])
        self.assertNotIn("aur:madbfs-bin", qs.planned_steps(p))
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), p, "commit", skipped=postponed)
            run.save()
            self.assertEqual(run.retryable(), postponed)
            self.assertFalse(set(run.remaining()) & set(postponed))

    def test_already_installed_aur_is_not_offered(self):
        with patch.object(qs.shutil, "which", return_value="/usr/bin/yay"), \
             patch.object(qs, "installed", side_effect=lambda pkg: pkg == "madbfs-bin"):
            self.assertEqual(qs.aur_candidates(plan(aur=["vmware-horizon-client"])),
                             ["cisco-secure-client"])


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
            run = qs.Run(path, p, "test-commit", ["system", "visual-packages"])
            run.save()
            restored = qs.recent_run(root)
            self.assertEqual(restored.completed, ["system", "visual-packages"])
            with patch.object(restored, "step", return_value=True) as step, \
                 patch.object(qs, "choose", side_effect=["run", "run", "skip", "run"]):
                restored.execute()
            self.assertEqual([x.args[0] for x in step.call_args_list], ["desktop", "refresh-desktop", "check"])
            self.assertEqual(json.loads((path / "state.json").read_text())["skipped"], ["amd"])
            self.assertIsNone(qs.recent_run(root))
            restored = qs.recent_run(root, include_finished=True)
            with patch.object(restored, "step", return_value=True) as step, patch.object(qs, "choose", return_value="run"):
                restored.execute(retry_only=True)
            step.assert_called_once_with("amd")
            self.assertEqual(restored.skipped, [])
            self.assertFalse(restored.remaining())

    def test_failed_step_not_marked_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = qs.private_dir(Path(tmp) / "run")
            run = qs.Run(path, plan(), "commit")
            run.save()
            with patch.object(run, "step", side_effect=qs.Stop("fixture failure")), \
                 patch.object(qs, "choose", side_effect=["run", "pause"]):
                with self.assertRaises(qs.Stop):
                    run.execute()
            state = json.loads((path / "state.json").read_text())
            self.assertEqual(state["completed"], [])
            self.assertIn("system", state["failures"])
            self.assertNotIn("system", state["skipped"])

    def test_error_skip_does_not_block_independent_steps_and_retry_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(daily=True), "commit", ["system"])
            def fail_visual(key):
                if key == "visual-packages":
                    raise qs.Stop("missing font")
                return True
            with patch.object(run, "step", side_effect=fail_visual) as step, \
                 patch.object(qs, "choose", side_effect=["run", "skip", "run", "run"]):
                run.execute()
            self.assertEqual(step.call_args_list, [call("visual-packages"), call("applications"), call("check")])
            self.assertEqual(run.skipped, ["visual-packages"])
            self.assertEqual(set(run.blocked), {"desktop", "refresh-desktop"})
            self.assertEqual(run.failures, {"visual-packages": "missing font"})
            self.assertEqual(run.remaining(), [])
            with patch.object(run, "step", return_value=True) as step, patch.object(qs, "choose", return_value="run"):
                run.execute(retry_only=True)
            self.assertEqual(step.call_args_list, [call("visual-packages"), call("desktop"), call("refresh-desktop")])
            self.assertFalse(run.blocked)
            self.assertFalse(run.skipped)
            self.assertFalse(run.failures)

    def test_retry_after_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = plan()
            run = qs.Run(Path(tmp), p, "commit", qs.planned_steps(p)[:-1])
            with patch.object(run, "step", side_effect=[OSError("test"), True]) as step, \
                 patch.object(qs, "choose", side_effect=["run", "retry"]):
                run.execute()
            self.assertEqual(step.call_args_list, [call("check"), call("check")])
            self.assertIn("check", run.completed)
            self.assertFalse(run.failures)

    def test_system_cannot_be_skipped_at_error_menu(self):
        run = qs.Run(Path("/unused"), plan(), "commit")
        with patch.object(qs, "choose", return_value="pause") as choose:
            self.assertEqual(run.error_menu("system"), "pause")
            self.assertNotIn("skip", [value for value, _ in choose.call_args.args[1]])

    def test_deferred_refresh_is_retryable(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = plan()
            run = qs.Run(Path(tmp), p, "commit", ["system", "visual-packages", "desktop"])
            with patch.object(run, "step", side_effect=["TTY", True]), patch.object(qs, "choose", return_value="run"):
                run.execute()
            self.assertEqual(run.deferred, {"refresh-desktop": "TTY"})
            self.assertEqual(run.retryable(), ["refresh-desktop"])
            with patch.object(run, "step", return_value=True) as step, patch.object(qs, "choose", return_value="run"):
                run.execute(retry_only=True)
            step.assert_called_once_with("refresh-desktop")
            self.assertFalse(run.deferred)

    def test_legacy_state_migration_and_commit_rebase_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = qs.private_dir(root / "run-test")
            p = plan(amd=True, aur=["yay"], daily=True)
            legacy = {"schema": 1, "repository": str(qs.REPO), "plan": qs.asdict(p),
                      "commit": "old", "completed": ["native", "amd", "aur:yay"],
                      "skipped": ["amd"]}
            (path / "state.json").write_text(json.dumps(legacy))
            old = qs.recent_run(root)
            self.assertTrue(old.migrated)
            self.assertEqual(old.completed, ["aur:yay"])
            self.assertEqual(old.skipped, ["amd"])
            self.assertIn("system", old.remaining())
            self.assertIn("applications", old.remaining())
            with patch.object(qs, "yes", return_value=False):
                self.assertFalse(qs.accept_saved_run(old, "new"))
            self.assertEqual(json.loads((path / "state.json").read_text()), legacy)
            with patch.object(qs, "yes", return_value=True):
                self.assertTrue(qs.accept_saved_run(old, "new"))
            state = json.loads((path / "state.json").read_text())
            self.assertEqual(state["schema"], 2)
            self.assertEqual(state["commit"], "new")
            self.assertEqual(json.loads(next(path.glob("state-before-*.json")).read_text()), legacy)

    def test_retry_interruption_leaves_pending_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = plan(amd=True)
            run = qs.Run(Path(tmp), p, "commit",
                         [key for key in qs.planned_steps(p) if key != "amd"], ["amd"])
            with patch.object(run, "step", side_effect=KeyboardInterrupt), patch.object(qs, "choose", return_value="run"):
                with self.assertRaises(KeyboardInterrupt):
                    run.execute(retry_only=True)
            state = json.loads((run.path / "state.json").read_text())
            self.assertNotIn("amd", state["skipped"])
            self.assertEqual(run.remaining(), ["amd"])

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
            with patch.object(run, "call"), patch.object(qs, "missing_packages", return_value=["python"]):
                with self.assertRaises(qs.Stop):
                    run.step("system")

    def test_native_upgrade_declined_even_if_packages_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(), "commit")
            pending = subprocess.CompletedProcess([], 0, "linux 1 -> 2\n", "")
            with patch.object(run, "call"), patch.object(qs, "missing_packages", return_value=[]), \
                 patch.object(qs.subprocess, "run", return_value=pending):
                with self.assertRaises(qs.Stop):
                    run.step("system")

    def test_native_provides_and_exact_desktop_font(self):
        proc = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(qs.subprocess, "run", return_value=proc) as command, patch.object(qs, "installed", return_value=False):
            self.assertEqual(qs.missing_packages(["virtual-dependency", "otf-font-awesome"]), ["otf-font-awesome"])
            command.assert_called_once_with(["pacman", "-T", "virtual-dependency", "otf-font-awesome"],
                                            capture_output=True, text=True)
        with patch.object(qs.subprocess, "run", return_value=subprocess.CompletedProcess([], 127, "missing\n", "")):
            self.assertEqual(qs.missing_packages(["virtual", "missing"]), ["missing"])
        with patch.object(qs.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "database error")):
            with self.assertRaises(qs.Stop):
                qs.missing_packages(["virtual"])

    def test_aur_uses_yay_interactively_and_verifies_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(aur=["vmware-horizon-client"]), "commit")
            with patch.object(qs, "installed", side_effect=[False, True]), patch.object(qs.shutil, "which", return_value="/usr/bin/yay"), \
                 patch.object(run, "verify_current_system"), patch.object(run, "call") as command, patch.object(qs, "yes", return_value=True):
                self.assertTrue(run.aur("vmware-horizon-client"))
            args = command.call_args.args[0]
            self.assertEqual(args[:2], ["yay", "-S"])
            self.assertIn("--diffmenu", args)
            self.assertIn("--editmenu", args)
            self.assertIn("--noanswerdiff", args)
            self.assertNotIn("--noconfirm", args)
            self.assertEqual(args[-1], "vmware-horizon-client")
            with patch.object(qs, "installed", return_value=False), patch.object(qs.shutil, "which", return_value="/usr/bin/yay"), \
                 patch.object(run, "verify_current_system"), patch.object(run, "call"), patch.object(qs, "yes", return_value=True):
                with self.assertRaises(qs.Stop):
                    run.aur("vmware-horizon-client")

    def test_aur_without_yay_offers_reviewed_bootstrap(self):
        run = qs.Run(Path("/unused"), plan(aur=["vmware-horizon-client"]), "commit")
        with patch.object(qs, "installed", side_effect=[False, True]), patch.object(qs.shutil, "which", return_value=None), \
             patch.object(run, "install_yay", return_value=True) as bootstrap, patch.object(run, "verify_current_system"), \
             patch.object(run, "call") as command, patch.object(qs, "yes", return_value=True):
            self.assertTrue(run.aur("vmware-horizon-client"))
            bootstrap.assert_called_once_with()
            self.assertEqual(command.call_args.args[0][-1], "vmware-horizon-client")
        with patch.object(qs, "installed", return_value=False), patch.object(qs.shutil, "which", return_value=None), \
             patch.object(run, "install_yay") as bootstrap, patch.object(qs, "yes", return_value=False):
            self.assertFalse(run.aur("vmware-horizon-client"))
            bootstrap.assert_not_called()

    def test_yay_skip_blocks_only_dependents(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = plan(aur=["yay", "vmware-horizon-client"])
            run = qs.Run(Path(tmp), p, "commit", ["system", "visual-packages", "desktop", "refresh-desktop"])
            with patch.object(run, "step", return_value=True) as step, patch.object(qs, "installed", return_value=False), \
                 patch.object(qs.shutil, "which", return_value=None), patch.object(qs, "choose", side_effect=["skip", "run"]):
                run.execute()
            step.assert_called_once_with("check")
            self.assertIn("aur:vmware-horizon-client", run.blocked)

    def test_refresh_tty_never_calls_desktop_commands(self):
        run = qs.Run(Path("/unused"), plan(), "commit")
        with patch.dict(os.environ, {}, clear=True), patch.object(qs.subprocess, "run") as command:
            self.assertIsInstance(run.refresh_desktop(), str)
            command.assert_not_called()

    def test_i3_reload_validates_and_checks_active_config(self):
        run = qs.Run(Path("/unused"), plan(), "commit")
        probe = subprocess.CompletedProcess([], 0, '{}', '')
        reply = subprocess.CompletedProcess([], 0, '[{"success": true}]', '')
        config = Path.home() / ".config/i3/config"
        with patch.dict(os.environ, {"DISPLAY": ":0"}, clear=True), \
             patch.object(qs.shutil, "which", return_value="/usr/bin/i3-msg"), \
             patch.object(qs.subprocess, "run", side_effect=[probe, reply]), \
             patch.object(qs, "output", return_value=json.dumps({"loaded_config_file_name": str(config)})), \
             patch.object(run, "call") as command, patch.object(run, "log"):
            self.assertTrue(run.refresh_desktop())
            command.assert_called_once_with(["i3", "-C", "-c", config])

    def test_bspwm_refresh_does_not_reset_workspaces(self):
        run = qs.Run(Path("/unused"), plan(desktop="bspwm"), "commit")
        config = Path.home() / ".config/bspwm/bspwmrc"
        with patch.dict(os.environ, {"DISPLAY": ":0"}, clear=True), \
             patch.object(qs.shutil, "which", return_value="/usr/bin/bspc"), \
             patch.object(qs.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)), \
             patch.object(run, "call") as command:
            self.assertTrue(run.refresh_desktop())
            self.assertEqual(command.call_args_list, [call(["bash", "-n", config]),
                                                      call(["bash", config, "manual"])])

    def test_hyprland_config_errors_are_failures(self):
        run = qs.Run(Path("/unused"), plan(desktop="hyprland"), "commit")
        with patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-1", "HYPRLAND_INSTANCE_SIGNATURE": "fixture"}, clear=True), \
             patch.object(qs.shutil, "which", return_value="/usr/bin/hyprctl"), \
             patch.object(qs.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)), \
             patch.object(run, "call") as command, patch.object(qs, "output", return_value="invalid config"):
            with self.assertRaises(qs.Stop):
                run.refresh_desktop()
            command.assert_called_once_with(["hyprctl", "reload"])

    def test_xfce_refresh_is_local_and_non_destructive(self):
        run = qs.Run(Path("/unused"), plan(desktop="xfce4"), "commit")
        with patch.dict(os.environ, {"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "XFCE"}, clear=True), \
             patch.object(qs.shutil, "which", return_value="/usr/bin/fixture"), patch.object(run, "call") as command:
            self.assertTrue(run.refresh_desktop())
            self.assertEqual(command.call_args_list, [call(["xfce4-panel", "--restart"]),
                                                      call(["xfdesktop", "--reload"])])

    def test_i3_wrong_config_is_deferred_if_restart_declined(self):
        run = qs.Run(Path("/unused"), plan(), "commit")
        probe = subprocess.CompletedProcess([], 0, '{}', '')
        reply = subprocess.CompletedProcess([], 0, '[{"success": true}]', '')
        with patch.dict(os.environ, {"DISPLAY": ":0"}, clear=True), \
             patch.object(qs.shutil, "which", return_value="/usr/bin/i3-msg"), \
             patch.object(qs.subprocess, "run", side_effect=[probe, reply]), \
             patch.object(qs, "output", return_value=json.dumps({"loaded_config_file_name": "/etc/i3/config"})), \
             patch.object(run, "call") as command, patch.object(run, "log"), patch.object(qs, "yes", return_value=False):
            self.assertIsInstance(run.refresh_desktop(), str)
            command.assert_called_once_with(["i3", "-C", "-c", Path.home() / ".config/i3/config"])

    def test_shell_guard_refuses_to_continue_with_new_commit(self):
        run = qs.Run(Path("/unused"), plan(), "old")
        with patch.object(qs, "choose", return_value="shell"), patch.object(run, "call") as command, \
             patch.object(qs, "preflight", return_value="new"):
            with self.assertRaises(qs.Stop):
                run.error_menu("visual-packages")
            command.assert_called_once_with(["bash", "-i"], cwd=qs.REPO, allow_failure=True)

    def test_retry_skipped_cli_loads_latest_completed_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = qs.private_dir(root / "run-20260101-000000-test")
            p = plan(amd=True)
            run = qs.Run(path, p, "commit", [k for k in qs.planned_steps(p) if k != "amd"], ["amd"])
            run.save()
            with patch.object(sys, "argv", ["quick_start.py", "--retry-skipped"]), \
                 patch.object(qs, "preflight", return_value="commit"), patch.object(qs, "state_root", return_value=root), \
                 patch.object(qs.shutil, "which", return_value="/usr/bin/sudo"), patch.object(qs, "accept_saved_run", return_value=True), \
                 patch.object(qs, "offer_omitted_options"), patch.object(qs.Run, "execute") as execute:
                qs.main()
            execute.assert_called_once_with(retry_only=True)


    def test_retry_skipped_recovers_original_101_completed_plan(self):
        """Reproduce the VM screenshot: yay selected, other AUR never in plan."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = qs.private_dir(root / "run-20261222-084537-test")
            p = plan(daily=True, phone=True, echo=True, care=True, tf=True, trim=True,
                     inventory=False, aur=["yay"], manager="lightdm")
            previously_done = qs.planned_steps(p)
            self.assertEqual(len(previously_done), 15)
            prior = qs.Run(path, p, "old", previously_done)
            prior.save()
            self.assertFalse(prior.retryable())
            with patch.object(sys, "argv", ["quick_start.py", "--retry-skipped"]), \
                 patch.object(qs, "preflight", return_value="new"), \
                 patch.object(qs, "state_root", return_value=root), \
                 patch.object(qs.shutil, "which", return_value="/usr/bin/fixture"), \
                 patch.object(qs, "installed", return_value=False), \
                 patch.object(qs, "yes", side_effect=[True, False, True, True, False, True]), \
                 patch.object(qs, "choose", return_value="run"), \
                 patch.object(qs.Run, "step", return_value=True) as step:
                qs.main()
            self.assertEqual(step.call_args_list, [call("aur:cisco-secure-client"), call("aur:vmware-horizon-client")])
            restored = qs.recent_run(root, include_finished=True)
            self.assertEqual(restored.plan.aur, ["yay", "cisco-secure-client", "vmware-horizon-client"])
            self.assertFalse(restored.retryable())
            self.assertFalse(restored.remaining())
            self.assertEqual(restored.completed, previously_done + ["aur:cisco-secure-client", "aur:vmware-horizon-client"])
            self.assertEqual(restored.commit, "new")
            backup = json.loads(next(path.glob("state-before-*.json")).read_text())
            self.assertEqual(backup["plan"]["aur"], ["yay"])
            self.assertEqual(backup["completed"], previously_done)

    def test_extension_declined_does_not_change_saved_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            p = plan(daily=True, phone=True, echo=True, care=True, tf=True, trim=True,
                     inventory=True, aur=["yay"])
            run = qs.Run(path, p, "same", qs.planned_steps(p))
            run.save()
            old_bytes = (path / "state.json").read_bytes()
            with patch.object(qs, "aur_candidates", return_value=["cisco-secure-client"]), \
                 patch.object(qs, "yes", side_effect=[True, True]):
                qs.offer_omitted_options(run)
            self.assertEqual(run.retryable(), ["aur:cisco-secure-client"])
            with patch.object(qs, "yes", return_value=False):
                self.assertFalse(qs.accept_saved_run(run, "same"))
            self.assertEqual((path / "state.json").read_bytes(), old_bytes)
            self.assertFalse(list(path.glob("state-before-*.json")))

    def test_recover_omitted_echo_includes_both_package_and_app_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            p = plan(daily=True, phone=True, care=True, tf=True, trim=True, inventory=True, aur=["yay"])
            run = qs.Run(path, p, "same", qs.planned_steps(p))
            run.save()
            with patch.object(qs, "aur_candidates", return_value=[]), \
                 patch.object(qs, "yes", side_effect=[True, True]):
                qs.offer_omitted_options(run)
            self.assertEqual(run.retryable(), ["echo-packages", "echo"])
            self.assertFalse(run.remaining())
            with patch.object(qs, "yes", return_value=True):
                self.assertTrue(qs.accept_saved_run(run, "same"))
            self.assertTrue(list(path.glob("state-before-*.json")))
            self.assertTrue(json.loads((path / "state.json").read_text())["plan"]["echo"])
            with patch.object(qs, "choose", return_value="run"), patch.object(run, "step", return_value=True) as step:
                run.execute(retry_only=True)
            self.assertEqual(step.call_args_list, [call("echo-packages"), call("echo")])

    def test_no_extension_when_user_declines(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = qs.Run(Path(tmp), plan(), "same")
            with patch.object(qs, "aur_candidates", return_value=["cisco-secure-client"]), \
                 patch.object(qs, "yes", return_value=False):
                qs.offer_omitted_options(run)
            self.assertFalse(run.extended)
            self.assertEqual(run.plan.aur, [])
            self.assertEqual(run.skipped, [])


if __name__ == "__main__":
    unittest.main()
