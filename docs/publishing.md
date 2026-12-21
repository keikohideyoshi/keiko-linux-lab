# Publishing and release checklist

[Keiko Linux Lab](../README.md) / Documentation

Keiko Linux Lab starts from a reviewed source snapshot, with new Git history.
The older repository and its historical assets are retained separately in
a private archive. Do not import its Git refs, obsolete release packages or
local configuration into this repository.

## Verify the current tree

```bash
git status --short
git diff --check
git diff --cached --check
python3 -B scripts/checks/check_repository.py
python3 -B -m unittest discover -s tests -q
```

- Review every new or changed path, especially local configuration examples.
- Check for credentials, personal information, device IDs, recent-file paths,
  private inventories, embedded archive contents and image metadata.
- Keep unlicensed or uncertain [wallpapers](../assets/wallpapers/) outside
  the public tree. Retain attribution and existing third-party license
  notices, and verify redistribution terms before adding new artwork.
- Confirm the intended remote repository locally. Never paste a remote URL
  containing a token into a public issue.
- Review the [security policy](../SECURITY.md) and
  [validation limits](validation.md). Automated syntax and fixture tests
  do not constitute a complete security audit or live desktop certification.
- Do not push old backup branches, tags or mirror refs into the public repo.

## Historical data

A new repository does not erase previously published copies, forks,
cached views or clones of the old source. Revoke or rotate exposed secrets
at the provider. Handle old copies and privacy concerns separately; never
reintroduce private data by merging the old history into the public project.

Reference: [GitHub — removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## Prepare releases

Editable source is canonical.

1. Run automated checks, including hosted CI before a release.
2. Test the desired desktop profiles and applications on appropriate systems.
3. Exercise privileged setup and restore operations only on disposable
   systems or with a verified backup.
4. Generate clean archives from a reviewed committed revision (for example
   with `git archive`). Include required documentation, license notices and
   all runtime files. The EndeavourOS installer uses the canonical
   distribution profile and should be tested in the full tree.
5. Inspect and test the archive contents before attaching them to a
   GitHub Release. Do not republish superseded installer ZIPs.

See [archive history](../archives/README.md) and
[modernization status](modernization-status.md) for remaining tests.
