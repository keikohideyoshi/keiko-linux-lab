# Repository validation

[Keiko Linux Lab](../README.md) / Validation

The [repository checker](../scripts/checks/check_repository.py) inspects
Git-tracked files in the working tree. It does not import applications,
run desktop sessions, install packages, evaluate Nix expressions or
execute maintenance scripts.

## Run locally

From the repository root:

```bash
python3 -B scripts/checks/check_repository.py
python3 -B -m unittest discover -s tests -v
```

New files must be staged (git add) before they are included. A file or
directory deleted from the working tree while still tracked is reported.
The checker reads the index executable bits, considers the repository's
own .gitignore rules (not your global Git ignores), and refuses symlink
or non-regular tracked destinations.

Python 3.10+ and Git are required. Bash and sh are used for their
respective scripts; Lua syntax can be checked with luac or the installed
Lua 5.4 shared library. PyYAML is optional for YAML syntax, nix-instantiate
for Nix syntax, and desktop-file-validate for desktop launcher files.
Missing optional parsers are shown as SKIP; the default run does not
install them. On Arch or EndeavourOS, review available native packages
with your package manager and use a full upgrade transaction if installing
tools. No system-wide pip is needed.

For CI-grade checking, use:

```bash
python3 -B scripts/checks/check_repository.py --require-tools
```

Missing supported parsers are errors in that mode. Perl is deliberately
excluded in both modes because a Perl compile-only invocation can still
execute BEGIN/CHECK blocks.

## GitHub Actions

[Repository checks](../.github/workflows/repository-checks.yml) runs on
push, pull requests and manual dispatch (after the workflow is present
on the default branch). The hosted Ubuntu 24.04 runner installs only
the static parser tools, not desktop profiles or application dependencies.
The workflow uses a pinned checkout action, read-only contents
permissions and no persisted checkout credentials. It does not use
pull_request_target, secrets, self-hosted runners or deployment steps.

## Covered checks

| File type | Method |
| :--- | :--- |
| Bash/sh, including extensionless shebang scripts | Parser only, no execution; Git executable bit for shell entry points |
| Python | Compile syntax only; no imports of application code |
| JSON/JSONC, including Waybar and Fastfetch | Strict JSON parser; JSONC comment and trailing-comma handling |
| Lua / modern or legacy Lua-style Conky | luac -p or syntax-only Lua 5.4 library load |
| Nix and Nix examples | nix-instantiate --parse using a temporary local store; no eval or rebuild |
| XML/SVG | XML parser |
| YAML | PyYAML safe loader, syntax only |
| Desktop entry files, when present | desktop-file-validate |
| Markdown | Common inline relative links and image paths, including percent-encoded filenames; no external requests |
| Local data | Flag tracked files covered by repository .gitignore |

The checker is not a full Markdown renderer, security scanner or schema
validator. It does not validate URL availability, heading anchors, all
Markdown link forms, application-specific config semantics, dependency
versions or actual hardware. Perl scripts, Rofi, Picom, native i3/bspwm
configuration and legacy non-Lua Hyprland configuration still require
their respective targeted checks. A successful CI run is not proof that
a profile, boot or privileged maintenance operation works on a given
computer.

The [tests](../tests/test_repository_checks.py) use disposable Git
repositories and malformed fixtures. They verify error handling,
tracked-file exclusion, shell/Python/Lua non-execution, parser selection
and link resolution. They do not execute privileged maintenance operations.

## References

- [GitHub Actions security guidance](https://docs.github.com/en/actions/reference/security/secure-use)
- [Nix parse command](https://nix.dev/manual/nix/2.35/command-ref/nix-instantiate.html)
