# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-11-29

First public release: the customisations developed and verified on the author's two machines between October and November 2026, packaged so that anyone can install them.

### Added
- `vboard-install-all.sh`: one-command installation of the whole sequence with a dry run (`--check`), `--status`, `--undo-all` and `--no-optional`; runs each installer's own check first and stops at the first refusal.
- `vboard-startup-repair-r2.sh`: the KDE startup repair now works on any machine. It records the starting position and size from your own Vboard window rule (or none), adds `--record-geometry`, replaces the package-manager version check with the same source check the other installers use, refuses to install over revision 1, and can be re-applied after an undo. Automated tests added.
- Public documentation: installation guide, features, troubleshooting, validation, development, security policy, contributing guide, code of conduct, issue and pull-request templates, and a GitHub Actions workflow that runs the manifest check and the test suites.
- `tools/update-manifest.sh` to regenerate `SHA256SUMS`.
- `GPL-3.0` licence text as `LICENSE`; third-party notices updated for Vboard's current licence.

### Changed
- `vboard-local-vault-r2.sh` replaces revision 1 with identical program files and rewritten notes (nothing specific to the author's machine; no mention of a particular AI service; uninstall via the installed copy). Existing revision-1 installations keep working and are uninstalled with their own installed copy.
- All other installers: notes and messages no longer refer to the author's machine; the installers recognise the notes installed by earlier releases, so existing installations verify and undo as before. The hour-session update's undo now restores the files it backed up rather than fixed originals, and its "already applied" verdict looks at program files only.
- The hour-session installer gained a builder (`work/session-60/build_installer.py`) that reproduces the archived release.

### Removed
- `vboard-startup-repair-r1.sh` and `vboard-local-vault-r1.sh` (both remain in the repository history at tag `baseline-2026-11-20`).

### Known limitations
- Reviewed against Vboard 2.7.0 only, on Arch/CachyOS with KDE Plasma 6 on Wayland. Other package layouts are refused by the checks.
- The distribution command profiles must be installed straight after the toolbar; adding them later needs the predictions undone first.
- The vault is a small custom utility, not an audited password manager (see SECURITY.md).

## Earlier development (not released)

- 2026-10-09 to 2026-10-10: wide Shift (r2), Local Vault (r1), hour-long sessions, toolbar, distribution profiles, ranked completion, next-word, modifier locks, Linux prediction; imported into the author's private GitLab on 2026-10-10.
- 2026-10-13: four-hour sessions, ticked by default.
- 2026-11-03 to 2026-11-20: KDE startup repair (r1) and its source housekeeping; baselines `baseline-2026-10-13`, `baseline-2026-11-18`, `baseline-2026-11-20`.

[Unreleased]: https://github.com/rollinwithit/vboard-accessibility/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/rollinwithit/vboard-accessibility/releases/tag/v1.0.0
