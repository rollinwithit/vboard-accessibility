# Validation

What is checked automatically, what has been verified on real desktops, and what only you can verify on yours.

## Automatic checks in this repository

`bash tools/check-project.sh` verifies every file against `SHA256SUMS`, compiles the Python sources without running them, and checks the Bash installers' syntax. It installs nothing, touches no vault and uses no network. After editing files, regenerate the manifest with `bash tools/update-manifest.sh`.

`bash tools/test-project.sh` runs ten test suites (69 tests) with a simulated input backend in temporary folders: the toolbar, distribution profiles, English completion, next-word and Linux predictors, modifier locks, the Linux prediction and four-hour session installers (check / apply / repeat / undo / failed-write rollback / protection of unrelated files), the startup repair r2 (preflight with and without a window rule, apply, status, record-geometry, undo, reinstall after undo, refusal over r1 and as root) and the one-command installer (order, dry run, stop at the first refusal and resume, `--no-optional`, `--undo-all`). They need Python 3 and Bash, not GTK, a real input device, KDE or Vboard. The same two commands run on every push in the GitHub Actions workflow.

Further vault tests (`work/test_local_vault.py`, `work/session-60/test_session.py`, `work/session-4h/test_session.py`) need `cryptography`, `PySide6` and an offscreen Qt platform; they cover authenticated encryption, wrong-passphrase and tamper rejection, backup and recovery, concurrent access, failed writes, clipboard replacement and expiry, the session timers with a controlled clock, and the 12-character minimum. Run them on a machine that has those dependencies: `QT_QPA_PLATFORM=offscreen python3 -B work/session-4h/test_session.py`.

## Verified on real desktops

Release 1.0.0 corresponds to the configuration verified by the author on two CachyOS machines with Vboard 2.7.0 and KDE Plasma 6 on Wayland in October and November 2026: all ten add-ons installed in the documented order (the second machine through the exact one-command sequence), the vault first-use routine including clipboard-history exclusion and expiry, the four-hour sessions, and the startup repair's autostart and window placement (revision 1 on the first machine; revision 2 is the same launcher with the machine-specific values made configurable).

Before this release, the complete fresh-install sequence, the one-command installer, the full reverse undo, and the compatibility of the rebuilt installers with installations made by the earlier releases were exercised end to end against a simulated home directory and a copy of the reviewed Vboard 2.7.0 sources, as a non-root user, on Linux.

## What only your desktop can show

Offscreen tests cannot see a Wayland compositor, a real `/dev/uinput`, or your clipboard manager. After installing, check for yourself:

- the keyboard opens and types in the application you use most;
- the vault's dummy-entry routine from the installation guide: paste works, the clipboard history does not keep the entry, and the paste stops working after two minutes;
- suggestions are paused while the PW helper is open;
- modifier locks behave like held keys in your file manager;
- after a reboot, Local Vault appears where you expect it (startup repair).

## Reproducibility

Each installer in `deliverables/` is produced by a builder under `work/` (`build_installer.py`, or `work/build-vault-installer.py` for Local Vault) from the sources beside it; the wide-Shift installer is an archived release kept byte-for-byte. Running a builder on an unchanged tree reproduces its installer exactly, which is how changes are reviewed: rebuild, and read the diff. The manifest records the SHA-256 of every file.
