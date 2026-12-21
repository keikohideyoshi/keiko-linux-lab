"""Regression tests for the static checker; never run repository maintenance code."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

CHECKER = Path(__file__).resolve().parents[1] / "scripts/checks/check_repository.py"
SPEC = importlib.util.spec_from_file_location("check_repository", CHECKER)
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


class JsonChecks(unittest.TestCase):
    def test_jsonc_comments_and_trailing_commas(self):
        text = '''
        {
          // Single-line comment
          "link": "https://example.test/a/*literal*/",
          /* Multiline
             comment */
          "value": [1, 2,],
          "quote": "escaped \\" and // inside string",
        }'''
        result = check.parse_json(text, comments=True)
        self.assertEqual(result["link"], "https://example.test/a/*literal*/")
        self.assertEqual(result["value"], [1, 2])
        self.assertEqual(result["quote"], 'escaped " and // inside string')

    def test_unterminated_comment(self):
        with self.assertRaises(ValueError):
            check.parse_json('{"x": 1 /* never ends', comments=True)

    def test_invalid_empty_elements(self):
        for text in ("[,]", "[1,,]", '{"x":,}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                check.parse_json(text, comments=True)

    def test_json_remains_strict(self):
        for text in ('{"x": 1,}', '{"x": NaN}', '{"x": /* comment */ 1}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                check.parse_json(text)


class LinkChecks(unittest.TestCase):
    def test_valid_relative_paths_and_directories(self):
        text = """[img](../assets/image%20name.png)
[docs](../docs/)
[section](#title)
[external](https://example.test/)
"""
        files = {"docs/guide.md", "assets/image name.png", "README.md"}
        self.assertEqual(list(check.link_errors("docs/guide.md", text, files)), [])

    def test_missing_and_outside_targets(self):
        text = "[missing](missing.md)\n[outside](../../outside.md)"
        errors = list(check.link_errors("docs/guide.md", text, {"docs/guide.md"}))
        self.assertEqual(len(errors), 2)
        self.assertIn("line 1:", errors[0])

    def test_ignore_code_and_external(self):
        text = """```md
[example](missing.md)
```
`[example](also-missing.md)`
[example](https://example.test/not-a-local-file)
"""
        self.assertEqual(list(check.local_links(text)), [])


class ClassificationChecks(unittest.TestCase):
    def test_extensionless_shebangs(self):
        self.assertEqual(check.kind("scripts/no-extension", b"#!/usr/bin/env bash\n"), "bash")
        self.assertEqual(check.kind("scripts/no-extension", b"#!/bin/sh\n"), "sh")
        self.assertEqual(check.kind("scripts/no-extension", b"#!/usr/bin/env python3\n"), "python")

    def test_configuration_formats(self):
        examples = {
            "hypr/local.lua.example": "lua",
            "xfce/conky/.conkyrc": "lua",
            "conky/conky-modern.conf": "lua",
            "nixos/local.nix.example": "nix",
            "waybar/config": "jsonc",
            "keiko-lab/schedule.json.example": "json",
            ".bashrc": "bash",
            "i3/session.env.example": "bash",
            ".github/workflows/checks.yml": "yaml",
        }
        for name, category in examples.items():
            with self.subTest(name=name):
                self.assertEqual(check.kind(name, b"example"), category)

    def test_perl_reported_as_unexecuted(self):
        self.assertEqual(check.kind("battery", b"#!/usr/bin/perl\n"), "perl")


class FixtureRepository(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def add(self, name, content, executable=False, force=False):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755 if executable else 0o644)
        args = ["git", "-C", str(self.root), "add"]
        if force:
            args.append("-f")
        subprocess.run([*args, "--", name], check=True)

    def validate(self, require_tools=False):
        runner = check.Checker(self.root, require_tools)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            status = runner.run()
        return status, runner

    def test_shell_and_python_not_executed(self):
        self.add("tool", "#!/usr/bin/env bash\ntouch marker\n", executable=True)
        self.add("sample.py", "raise RuntimeError('must never execute')\n")
        status, runner = self.validate()
        self.assertEqual(status, 0)
        self.assertFalse((self.root / "marker").exists())
        self.assertEqual(runner.passed["bash"], 1)
        self.assertEqual(runner.passed["python"], 1)

    def test_syntax_error_fails(self):
        self.add("broken.sh", "#!/usr/bin/env bash\nif true; then\n", executable=True)
        self.add("broken.py", "return 42\n")
        status, runner = self.validate()
        self.assertEqual(status, 1)
        self.assertEqual(len(runner.errors), 2)

    def test_index_executable_bit(self):
        self.add("run", "#!/usr/bin/env bash\necho ok\n")
        status, runner = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("not executable", runner.errors[0][1])

    def test_tracked_ignored_credentials(self):
        self.add(".gitignore", "weather.env\n")
        self.add("weather.env", "TEST=example\n", force=True)
        status, runner = self.validate()
        self.assertEqual(status, 1)
        self.assertEqual(runner.errors[0][0], "weather.env")

    def test_symlink_refused(self):
        self.add("test.py", "pass\n")
        (self.root / "test.py").unlink()
        (self.root / "test.py").symlink_to("/etc/passwd")
        status, runner = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("Symbolic link", runner.errors[0][1])

    def test_lua_not_executed(self):
        runner = check.Checker(self.root)
        if not runner.luac and runner.lua is None:
            self.skipTest("Lua parser not installed")
        self.add("script.lua", 'os.execute("touch marker")\n')
        status, runner = self.validate()
        self.assertEqual(status, 0)
        self.assertEqual(runner.passed["lua"], 1)
        self.assertFalse((self.root / "marker").exists())
        self.add("broken.lua", "if true then\n")
        self.assertEqual(self.validate()[0], 1)

    def test_missing_nix_parser_handling(self):
        self.add("configuration.nix", "{ }\n")
        original = check.shutil.which
        def which(name):
            return None if name == "nix-instantiate" else original(name)
        with patch.object(check.shutil, "which", side_effect=which):
            self.assertEqual(self.validate()[0], 0)
            status, runner = self.validate(require_tools=True)
            self.assertEqual(status, 1)
            self.assertIn("Missing nix-instantiate", runner.errors[0][1])

    def test_nix_only_parses_in_temporary_store(self):
        self.add("configuration.nix", "{ }\n")
        runner = check.Checker(self.root)
        with patch.object(check.shutil, "which", return_value="/usr/bin/nix-instantiate"), \
             patch.object(check, "command_check") as command:
            runner.check_file("configuration.nix", "100644", {"configuration.nix"})
        args = command.call_args.args[0]
        self.assertIn("--parse", args)
        self.assertNotIn("--eval", args)
        self.assertTrue(any(x.startswith("local?root=") for x in args))
        self.assertEqual(runner.passed["nix"], 1)

    def test_perl_is_never_run(self):
        self.add("script", "#!/usr/bin/perl\nBEGIN { die 'not safe to compile' }\n", executable=True)
        status, runner = self.validate(require_tools=True)
        self.assertEqual(status, 0)
        self.assertEqual(runner.skipped["perl"], 1)

    def test_config_data_errors(self):
        self.add("sample.json", '{"x":}\n')
        self.add("picture.svg", "<svg><g></svg>")
        status, runner = self.validate()
        self.assertEqual(status, 1)
        self.assertEqual(len(runner.errors), 2)


if __name__ == "__main__":
    unittest.main()
