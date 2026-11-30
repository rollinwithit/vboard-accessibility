# Troubleshooting

Every installer refuses rather than guesses. A refusal always ends with "No files changed" or names what it restored, so the right response is to read the message, not to retry with force. The messages below are the ones you are most likely to meet.

## Getting back a working keyboard

The plain **Vboard** entry in the application menu is never modified. If a customised keyboard fails to start, open that, then undo the last add-on from a terminal (`bash deliverables/<installer>.sh --undo`) or run `bash deliverables/vboard-install-all.sh --undo-all`. The session launcher's log is `~/.local/state/vboard-local-vault/startup.log`; the Local Vault launcher prints its reason to the terminal when started with `bash ~/.local/share/vboard-local-vault/installer.sh --run`.

## Messages from the checks

**`This revision was checked against Vboard 2.7.0. Send the new version for review.`**
Your Vboard package is a different version. The add-ons compare the installed source against the version they were reviewed with and will not patch anything else. Until a reviewed revision exists for the new version, keep 2.7.0 (on Arch, `downgrade vboard` or hold the package), or open an issue with the version number.

**`The installed create_row function differs …` / `Vboard <method> has changed`**
Same cause with a different package build: the source is not the reviewed one.

**`Select English (US) in Vboard first`** / **`The English key arrangement differs from the one reviewed`**
The layout checks expect Vboard's English (US) layout. Select it in Vboard's Options and run the check again.

**`Missing Python dependency: cryptography` / `PySide6`** / **`python-uinput is missing`**
Install the distribution package (Arch: `python-cryptography`, `pyside6`; `python-uinput` normally comes with Vboard). Nothing is downloaded by the installers.

**`[Errno 2] No such file or directory: …/vboard-local-vault`**
An add-on was run before Local Vault is installed. Install in the documented order, or let `vboard-install-all.sh` do it.

**`Your launcher.py differs from the reviewed version`** / **`Your installed toolbar differs from the reviewed version`** / **`This file differs from the reviewed versions`**
The installer found a later add-on's version of the file. On an installed keyboard this is normal for every add-on except the last one applied — each later add-on rewrites the launcher, and earlier installers deliberately refuse to overwrite later work. It only matters if you are trying to apply this installer now: then undo the later add-ons first, in reverse order (see *Order matters* in the installation guide). Most often this is the distribution profiles being added after the predictions.

**`A different add-on file already exists`**
A file this installer would write exists with unexpected content — usually an experiment or a hand edit. Move it aside and run the check again. Notes installed by earlier releases of this project are recognised and do not cause this.

**`Close the vault window using its Close or Lock button, then retry`**
The session updates refuse while the password helper is running. Use **Lock now** or the helper's close button (hiding is not enough); the keyboard can stay open.

**`Another toolbar update is running`** / **`Another Vboard update is running`**
Two installers at once. Wait for the other one to finish.

**`Run as your desktop user, without sudo`**
All installers refuse to run as root. They only ever write inside your home folder.

## Startup repair

**`Required command is missing: kwriteconfig6 …`**
The repair targets KDE Plasma 6. On another desktop, start Local Vault from its menu entry or add it to your desktop's own autostart.

**`Vboard package file not found: /usr/share/vboard/vboard/app.py`**
Your distribution installs Vboard somewhere else. This release targets the Arch package layout; an issue with the path on your system is welcome.

**`Startup repair r1 is installed`**
Only machines that ran the author's first revision see this. Undo r1 with its own script (in the repository history, tag `baseline-2026-11-20`) and then apply r2.

**`Repair backup already exists, so the repair is installed`**
Use `--status` to verify it, or `--undo` to remove it. After an undo, applying again sets the old backup folder aside automatically.

**Local Vault does not appear after login**
Run `bash deliverables/vboard-startup-repair-r2.sh --status`: it shows whether the files are verified and the last lines of the launcher log. `Desktop/input access was not ready within 60 seconds` means Plasma or `/dev/uinput` took too long (after a package update of Vboard, a reboot fixes the permission); open Local Vault from the menu for that session. `POSITION WARNING` lines mean the keyboard started but the window rule could not be applied; the keyboard still works.

**The keyboard opens in the top-left corner**
No window rule was recorded. Create one for the window class `io.github.archisman-panigrahi.vboard` with a position and size in System Settings > Window Management > Window Rules (match "Apply initially"), then run `--record-geometry`.

## The vault

**I forgot the passphrase.** Nothing can recover it; the key is derived from it. Delete `~/.local/share/vboard-local-vault/data/` and create a new vault.

**A save went wrong or an entry is missing.** On the unlock screen, **Recover previous saved version** restores the rolling backup `vault.previous.json` after authenticating it; the current file is kept as `vault.before-restore.json`.

**Pasting gives nothing.** The copied password expires after two minutes, and the helper clears it when its window is closed. Copy again. In a terminal, paste is Ctrl+Shift+V — switch the toolbar's Terminal Copy/Paste on, or use the terminal's own menu.

**The dummy text shows up in the clipboard history.** Your clipboard manager ignores the password-manager hints the helper sets. Turn off history for that manager or exclude the helper; see the notes for the MIME markers used.

## Predictions and modifier locks

**No suggestions appear.** Prediction must be enabled in Menu > Options; the upgrades do not turn it on. Suggestions are also paused while the PW helper is open and while Ctrl or Alt is locked.

**A locked modifier seems stuck.** Click the highlighted key once, or press Esc on Vboard, which releases every lock. Locks are never saved; restarting the keyboard clears them.

## Still stuck

Open an issue with: your distribution and desktop, `pacman -Q vboard` (or your package manager's equivalent), the exact command you ran and its complete output, and the output of `bash deliverables/vboard-install-all.sh --status`. Never include your passphrase, vault file or clipboard contents.
