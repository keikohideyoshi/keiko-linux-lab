#!/usr/bin/env python3
"""Read-only validation of tracked repository content; never run install scripts."""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes
from ctypes.util import find_library
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET


def git(root: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args])


def tracked(root: Path) -> dict[str, str]:
    result = {}
    for record in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, _, stage = metadata.decode("ascii").split()
        name = os.fsdecode(raw_name)
        if stage != "0":
            raise ValueError(f"Unmerged index entry: {name}")
        if mode not in {"100644", "100755"}:
            raise ValueError(f"Unsupported tracked file mode {mode}: {name}")
        result[name] = mode
    return result


def safe_tracked_path(root: Path, name: str) -> Path:
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Unsafe tracked path")
    path = root / relative
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink():
            raise ValueError("Symbolic link in a tracked file path")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Tracked path is not a regular file")
    return path


def jsonc_to_json(text: str) -> str:
    """Strip // and /* */ comments while retaining line numbers and strings."""
    out = []
    i = 0
    in_string = False
    while i < len(text):
        c = text[i]
        if in_string:
            out.append(c)
            if c == "\\" and i + 1 < len(text):
                i += 1
                out.append(text[i])
            elif c == '"':
                in_string = False
        elif c == '"':
            out.append(c)
            in_string = True
        elif text.startswith("//", i):
            while i < len(text) and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise ValueError("Unterminated JSONC block comment")
            out.extend(x if x in "\r\n" else " " for x in text[i:end + 2])
            i = end + 2
            continue
        else:
            out.append(c)
        i += 1
    # Some JSONC consumers, including the repository's configs, allow
    # trailing commas. Ignore commas inside strings and reject empty elements.
    text = "".join(out)
    out = []
    i = 0
    in_string = False
    while i < len(text):
        c = text[i]
        if in_string:
            out.append(c)
            if c == "\\" and i + 1 < len(text):
                i += 1
                out.append(text[i])
            elif c == '"':
                in_string = False
        elif c == '"':
            in_string = True
            out.append(c)
        elif c == ",":
            previous = next((x for x in reversed(out) if not x.isspace()), "")
            following = text[i + 1:].lstrip()[:1]
            out.append(" " if previous and previous not in "{[,:" and following in {"}", "]"} else c)
        else:
            out.append(c)
        i += 1
    return "".join(out)


def reject_constant(name: str):
    raise ValueError(f"Non-standard JSON constant: {name}")


def parse_json(text: str, comments=False):
    return json.loads(jsonc_to_json(text) if comments else text, parse_constant=reject_constant)


LINK = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def local_links(markdown: str):
    """Recognize common inline Markdown links/images; skip fenced code."""
    fence = None
    for lineno, line in enumerate(markdown.splitlines(), 1):
        block = FENCE.match(line)
        if block:
            marker = block[1]
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        # Ignore inline code examples containing literal Markdown syntax.
        line = re.sub(r"`[^`]*`", "", line)
        for match in LINK.finditer(line):
            target = match[1] or match[2]
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
                continue
            yield lineno, unquote(parsed.path)


def link_errors(name: str, markdown: str, files: set[str]):
    directory = posixpath.dirname(name)
    folders = {""}
    for path in files:
        folders.update(str(p) for p in PurePosixPath(path).parents)
    for lineno, target in local_links(markdown):
        normalized = posixpath.normpath(posixpath.join(directory, target))
        if normalized not in files and normalized not in folders:
            yield f"line {lineno}: missing tracked target {target!r}"


def kind(name: str, source: bytes) -> str | None:
    p = PurePosixPath(name)
    suffix = p.suffix.lower()
    first = source.split(b"\n", 1)[0].decode("utf-8", "replace")
    # Prefer the shebang to the extension, including extensionless scripts.
    if first.startswith("#!"):
        if re.search(r"(?:[/\s])(?:bash)(?:\s|$)", first):
            return "bash"
        if re.search(r"(?:[/\s])sh(?:\s|$)", first):
            return "sh"
        if re.search(r"(?:[/\s])python(?:3(?:\.\d+)?)?(?:\s|$)", first):
            return "python"
        if re.search(r"(?:[/\s])perl(?:\s|$)", first):
            return "perl"
        return "unknown-script"
    if suffix == ".sh" or p.name == ".bashrc" or p.name.endswith(".env.example"):
        return "bash"
    if suffix == ".py":
        return "python"
    if suffix == ".json" or p.name.endswith(".json.example"):
        return "json"
    if suffix == ".jsonc" or (p.name == "config" and p.parent.name == "waybar"):
        return "jsonc"
    if suffix == ".lua" or p.name.endswith(".lua.example"):
        return "lua"
    if (p.name == ".conkyrc" or (p.parent.name == "conky" and suffix == ".conf")):
        return "lua"
    if suffix == ".nix" or p.name.endswith(".nix.example"):
        return "nix"
    if suffix in {".xml", ".svg"}:
        return "xml"
    if suffix in {".yml", ".yaml"}:
        return "yaml"
    if suffix == ".desktop":
        return "desktop"
    if suffix == ".md":
        return "markdown"
    return None


def command_check(command, *, root: Path, data: bytes | None = None):
    env = dict(os.environ)
    env.pop("BASH_ENV", None)
    env.pop("ENV", None)
    env["LC_ALL"] = "C"
    process = subprocess.run(command, input=data, stdin=None if data is not None else subprocess.DEVNULL,
                             cwd=root, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=30, check=False)
    if process.returncode:
        # Keep diagnostics short and do not echo arbitrary file contents.
        message = process.stderr.decode("utf-8", "replace").strip().splitlines()
        reason = " | ".join(message[:3]) or f"exit status {process.returncode}"
        raise ValueError(reason[:500])


class LuaLibrary:
    """Optional syntax-only fallback to the installed Lua 5.4 shared library."""

    def __init__(self):
        found = find_library("lua5.4")
        if not found:
            raise OSError("Lua 5.4 library not available")
        self.lib = ctypes.CDLL(found)
        self.lib.luaL_newstate.restype = ctypes.c_void_p
        self.lib.luaL_loadbufferx.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                            ctypes.c_size_t, ctypes.c_char_p, ctypes.c_char_p]
        self.lib.luaL_loadbufferx.restype = ctypes.c_int
        self.lib.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        self.lib.lua_tolstring.restype = ctypes.c_char_p
        self.lib.lua_close.argtypes = [ctypes.c_void_p]
        self.lib.lua_close.restype = None

    def parse(self, data: bytes):
        state = self.lib.luaL_newstate()
        if not state:
            raise RuntimeError("Unable to allocate Lua parser")
        try:
            # Load/compile only, text mode. No library initialization, no pcall.
            result = self.lib.luaL_loadbufferx(state, data, len(data), b"config", b"t")
            if result:
                message = self.lib.lua_tolstring(state, -1, None) or b"Lua syntax error"
                raise ValueError(message.decode("utf-8", "replace")[:500])
        finally:
            self.lib.lua_close(state)


class Checker:
    def __init__(self, root: Path, require_tools=False):
        self.root = root
        self.require_tools = require_tools
        self.passed = Counter()
        self.skipped = Counter()
        self.errors = []
        self.lua = None
        self.luac = shutil.which("luac5.4") or shutil.which("luac")
        if not self.luac:
            try:
                self.lua = LuaLibrary()
            except (OSError, AttributeError):
                pass

    def skip(self, check: str, name: str, reason: str, required=True):
        self.skipped[check] += 1
        if required and self.require_tools:
            self.errors.append((name, reason))

    def check_file(self, name: str, mode: str, files: set[str]):
        path = safe_tracked_path(self.root, name)
        # Read only recognized text and inspect the first bytes of other files.
        # Avoid loading large artwork/archives merely to detect a shebang.
        with path.open("rb") as stream:
            prefix = stream.read(256)
        category = kind(name, prefix)
        if category is None:
            return
        data = path.read_bytes()
        if category in {"bash", "sh"}:
            if data.startswith(b"#!") and mode != "100755":
                if not name.startswith("scripts/lib/"):
                    raise ValueError("Shell entry point is not executable in the Git index")
            shell = shutil.which("bash" if category == "bash" else "sh")
            if shell is None:
                self.skip(category, name, f"Missing {category} parser")
                return
            args = [shell, "--noprofile", "--norc", "-n"] if category == "bash" else [shell, "-n"]
            command_check(args, root=self.root, data=data)
        elif category == "python":
            compile(data, name, "exec", dont_inherit=True)
        elif category in {"json", "jsonc"}:
            parse_json(data.decode("utf-8-sig"), comments=category == "jsonc")
        elif category == "lua":
            if self.luac:
                command_check([self.luac, "-p", "-"], root=self.root, data=data)
            elif self.lua:
                self.lua.parse(data)
            else:
                self.skip(category, name, "Missing luac or Lua 5.4 library")
                return
        elif category == "nix":
            program = shutil.which("nix-instantiate")
            if not program:
                self.skip(category, name, "Missing nix-instantiate (parse only)")
                return
            with tempfile.TemporaryDirectory(prefix="keiko-nix-") as scratch:
                # A disposable local store; never evaluate or build the config.
                command_check([program, "--store", "local?root=" + scratch,
                               "--option", "build-users-group", "",
                               "--parse", str(path)], root=self.root)
        elif category == "xml":
            ET.fromstring(data)
        elif category == "yaml":
            if importlib.util.find_spec("yaml") is None:
                self.skip(category, name, "Missing PyYAML")
                return
            import yaml
            # The safe loader never constructs arbitrary Python objects.
            list(yaml.safe_load_all(data.decode("utf-8-sig")))
        elif category == "desktop":
            program = shutil.which("desktop-file-validate")
            if not program:
                self.skip(category, name, "Missing desktop-file-validate")
                return
            command_check([program, str(path)], root=self.root)
        elif category == "markdown":
            problems = list(link_errors(name, data.decode("utf-8"), files))
            if problems:
                raise ValueError("; ".join(problems))
        elif category == "perl":
            # perl -c can run BEGIN/CHECK blocks. Do not execute it implicitly.
            self.skip(category, name, "Perl compile-time execution is not checked", required=False)
            return
        else:
            self.skip(category, name, "Unrecognized shebang", required=True)
            return
        self.passed[category] += 1

    def run(self):
        names = tracked(self.root)
        if not names:
            raise ValueError("Empty tracked file list")
        # Use the repository's own .gitignore rules only, not global user rules.
        ignored = git(self.root, "-c", "core.excludesFile=/dev/null", "ls-files", "-ci",
                      "--exclude-per-directory=.gitignore", "-z")
        for raw in ignored.split(b"\0"):
            if raw:
                self.errors.append((os.fsdecode(raw), "Tracked file matches a repository .gitignore rule"))
        files = set(names)
        for name, mode in sorted(names.items()):
            try:
                self.check_file(name, mode, files)
            except Exception as exc:
                self.errors.append((name, str(exc)))
        print(f"Tracked files: {len(names)}")
        for category, count in sorted(self.passed.items()):
            print(f"PASS {category:12} {count:4}")
        for category, count in sorted(self.skipped.items()):
            print(f"SKIP {category:12} {count:4}")
        print(f"Passed checks: {sum(self.passed.values())}; skipped: {sum(self.skipped.values())}")
        for name, detail in self.errors:
            print(f"FAIL {name}: {detail}", file=sys.stderr)
        if self.errors:
            print(f"Validation failed: {len(self.errors)} issue(s).", file=sys.stderr)
            return 1
        print("Repository validation passed for the available parsers.")
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-tools", action="store_true",
                        help="Fail if a supported parser is missing (CI mode).")
    args = parser.parse_args()
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()).resolve()
    return Checker(root, args.require_tools).run()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Validation stopped: {exc}", file=sys.stderr)
        sys.exit(1)
