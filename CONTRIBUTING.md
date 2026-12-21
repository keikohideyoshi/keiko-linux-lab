# Contributing to Keiko Linux Lab

This is a personal collection of Linux configurations, scripts and applications.
Focused fixes and reproducible improvements are welcome.

## Work on a separate branch

From a clean local clone, create a branch for your change:

```bash
git switch -c improve-one-profile
```

Keep each change focused on its own desktop, distribution, utility or app.
Preserve existing platform-specific behavior unless you document the migration.
Avoid bulk-copying a home directory or running system-changing scripts on a
production machine to test them.

## Review checklist

- Explain the target distribution, package versions, desktop and display stack.
- Use explicit dependencies and document optional tools and local settings.
- Prefer read-only previews for system changes. Never put sudo, package updates
  or destructive commands in a routine syntax test.
- Keep secrets, exact personal paths, local device identifiers, private
  schedules and system inventories out of Git. Supply neutral example files.
- Keep scripts executable when they are intended as entry points. Use LF line
  endings and preserve third-party notices.
- Check upstream documentation and distinguish a successful parser test from
  a successful real installation.
- Document changed user-facing commands in the relevant profile README.

## Validate

```bash
git add -A
git diff --cached --check
python3 -B scripts/checks/check_repository.py
python3 -B -m unittest discover -s tests -q
```

The checker reads tracked files and index permissions. See
[validation](docs/validation.md) for supported parsers and limitations.
Only stage files you intend to contribute. Review the staged diff and
ensure that any new assets have a documented redistribution license.

For sensitive security concerns, follow the [security policy](SECURITY.md).
Do not include credentials or private configuration in a public issue.
