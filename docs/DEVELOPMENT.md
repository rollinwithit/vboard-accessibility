# Development

How the repository is organised, how an installer is built, and how to make a change without breaking anyone's installation.

## Layout

| Location | Contents |
| --- | --- |
| `deliverables/` | The release artifacts: twelve self-contained Bash installers (a Bash header and an embedded Python program), the only things a user runs |
| `work/<feature>/` | The sources of one installer: its program files, notes, `installer_body.py` (the embedded program), `build_installer.py`, tests, and `superseded.json` with the hashes of notes installed by earlier releases |
| `work/local-vault/` + `work/build-vault-installer.py` | The Local Vault sources and builder |
| `work/*-original.py`, `work/*-upstream.py`, `work/prediction/upstream-*.py` | Reviewed Vboard 2.7.0 source fixtures used by tests and compatibility checks (GPL-3.0, see `licenses/NOTICE.md`) |
| `tools/` | `check-project.sh` (manifest, syntax), `test-project.sh` (the offline suites), `update-manifest.sh` |
| `docs/` | User and developer documentation |
| `licenses/` | Third-party notices and licence texts |
| `SHA256SUMS` | SHA-256 of every file in the public tree |

## How an installer works

Every installer embeds the exact bytes of the files it writes and the exact bytes of the files it expects to find. Before changing anything it reads the installed files, refuses if they are not a reviewed version, writes its backup, then writes its files atomically and verifies them; on any failure it restores what it changed. `--check` runs the same comparisons without writing. `--undo` restores from the backup after confirming nothing was edited since. Because of this, **installed program files are never changed between releases without a new revision**; a later installer that expects the earlier one's launcher would otherwise stop recognising it.

The installers chain: the toolbar builder patches the Local Vault launcher; the prediction builder reads the toolbar installer to get that launcher; next-word reads prediction; modifier locks read next-word; Linux prediction reads both. Rebuild in dependency order after a change to an earlier one:

```bash
python3 work/build-vault-installer.py
python3 work/session-60/build_installer.py
python3 work/session-4h/build_installer.py
python3 work/toolbar/build_installer.py
python3 work/distro-commands/build_installer.py
python3 work/prediction/build_installer.py
python3 work/next-word/build_installer.py
python3 work/modifier-lock/build_installer.py
python3 work/linux-prediction/build_installer.py
python3 work/startup-repair/build_installer.py
python3 work/install-all/build_installer.py
bash tools/update-manifest.sh
bash tools/check-project.sh && bash tools/test-project.sh
```

On an unchanged tree each builder reproduces its installer byte for byte. Review a change by rebuilding and reading `git diff --stat deliverables/` plus the diff of the sources; a builder output that changed when you did not expect it to is a finding.

### Notes versus program files

Notes (`README-*.txt`) are installed beside the program files and shown by `--notes`. They can be edited without a new revision: `work/<feature>/superseded.json` lists the SHA-256 of every earlier release's notes, the builders embed it as `PREVIOUS_HASHES`, the installers accept a file with one of those hashes where they compare installed files, and their "already applied" verdict is based on program files. When you change a notes file, add the SHA-256 of the version you are replacing to `superseded.json` first (`sha256sum work/<feature>/README-<feature>.txt`). The earlier texts themselves stay in the repository history.

Program files (`*.py` that get installed) need a new revision: a new installer name (`-r3`), the old installer kept until users have migrated, and an undo path documented in the installation guide. The wide-Shift and Local Vault installers copy themselves next to what they install, so the matching uninstaller is always available as the installed copy.

### Compatibility with Vboard

Every check parses the installed Vboard sources (`/usr/share/vboard/vboard/`) and compares specific functions with the reviewed 2.7.0 versions by AST, so a package update that changes those functions is refused rather than patched blindly. Supporting a new Vboard version means reviewing the diff of those functions, updating the fixtures and reference strings, and testing the keyboard; it is a deliberate, reviewed step.

## Making a change

1. Branch. Keep one feature per change.
2. Edit sources under `work/`, never `deliverables/` directly (the wide-Shift installer is the exception: it is its own source).
3. Rebuild in order, update the manifest, run both tools. Add or extend a test in the feature's `test_*.py`; the test runner lists the suites it runs.
4. Test on a real desktop: `--check`, apply, use the keyboard, undo, apply again. Say in the pull request what you tested and on what.
5. Update the notes of the feature and, if behaviour visible to users changed, `docs/FEATURES.md`, `docs/INSTALLATION.md` and `CHANGELOG.md`.

Conventions: Python 3.11+, standard library only in installers (the vault uses `cryptography` and `PySide6` at run time), no network access anywhere, no sudo anywhere, paths resolved from the user's home and printed before changes, mode 600 for files that could hold anything personal. Keep installers readable: anyone should be able to open one and see what it writes.

## Accessibility rules that outrank features

- Every control works with single left clicks. No drags, no right clicks, no required double-clicks (the modifier locks are an opt-in add-on, and a single click still does what it always did), no physical key chords.
- Nothing may take the working keyboard away without a mouse-only way back: the plain Vboard menu entry stays, every installer has an undo, and a positioning failure must never stop the keyboard from starting.
- No automatic typing or submission of anything the user did not click.
- Sensitive entry is protected by default: suggestions pause while the vault helper is open; the vault never writes plaintext.

## Releases

Versions follow [Semantic Versioning](https://semver.org): a new major version if an installed program file changes in a way that needs a new revision and migration, minor for new features or add-ons, patch for notes and fixes. Tag `vX.Y.Z` on the commit whose installers were verified on a desktop, publish a GitHub Release with the `deliverables/*.sh` files and `SHA256SUMS` attached, and add the version to `CHANGELOG.md`.
