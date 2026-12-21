# Security policy

The current editable source is the intended maintenance target. Historical
ZIPs and obsolete profiles in the separate private archive are not supported install packages.

## Reporting a concern

If private vulnerability reporting is enabled, use the repository's Security
tab to contact the maintainer privately. Otherwise, request a private
reporting channel without sharing the sensitive details publicly.

Include the affected file or version, the expected behavior and a minimal,
sanitized description of the problem. Never paste passwords, API keys,
private keys, personal calendars or complete system inventories in issues
or pull requests.

For an exposed API key or token, revoke or rotate it at the provider first.
A deletion in the latest commit is not sufficient to remove older copies.
Refer to the [publishing checklist](docs/publishing.md) and
[GitHub's sensitive-data guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## Scope

Static checks cover syntax, selected file formats and repository hygiene.
They are not a security certification. Back up settings and review
privileged operations before running maintenance or installation scripts.
