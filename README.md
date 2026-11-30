# Vboard accessibility customisations

Mouse-only accessibility add-ons for [Vboard](https://github.com/archisman-panigrahi/vboard), the on-screen keyboard for Linux Wayland desktops: a wider left Shift, an encrypted local password helper that pastes with two clicks, a toolbar of the keys a pointer user misses most, frequency-ranked word completion and next-word prediction, double-click modifier locks, Linux command prediction for the terminal, and a KDE startup repair so the keyboard is there when you log in.

Built by a quadriplegic who types with a mouse and bite clicker, for anyone in the same situation. Everything installs into your home folder without `sudo`, every step has a read-only check and an undo, and nothing phones home.

> **Status:** version 1.0.0. Tested on CachyOS (Arch) with Vboard 2.7.0 from the AUR and KDE Plasma 6 on Wayland, on two machines. Other distributions and desktops are untested — the installers check the installed Vboard source before touching anything and refuse what they don't recognise, so trying is safe; reports are welcome.

## What you get

| Feature | What it does | Installer |
| --- | --- | --- |
| Wide left Shift | Left Shift is twice as wide; Up sits above Down. Own menu entry **Vboard - Wide Shift**. | `vboard-wide-shift-r2.sh` |
| Local Vault | A **PW** key opens a small encrypted password helper: unlock with a passphrase, click a name, click the destination, paste. Two-minute clipboard expiry, idle lock, rolling backup. Own menu entry **Vboard - Local Vault**. | `vboard-local-vault-r2.sh` |
| Unlock sessions | Keep the vault unlocked for one hour, or four hours ticked by default, with a countdown and **Lock now**. | `vboard-session-60.sh`, `vboard-session-4h.sh` |
| Accessibility toolbar | Two configurable shortcuts, Copy, Paste, PrintScreen, PageUp, PageDown, Delete, Esc and a command-copy window — all single left clicks. | `vboard-accessibility-toolbar.sh` |
| Distribution command profiles *(optional)* | The command window gets editable command sets for Arch/CachyOS, Ubuntu/Mint, Debian, Fedora, RHEL-family, openSUSE and Alpine. | `vboard-command-distros.sh` |
| Ranked English completion | Suggestions ranked by real-world frequency from the first letter, and a space after the word you pick. | `vboard-prediction-upgrade.sh` |
| Next-word suggestions | After a word and a space, the likely next words are offered before you type. | `vboard-next-word.sh` |
| Modifier locks *(optional)* | Double-click Shift, Ctrl or Alt to hold it; click once to release. | `vboard-modifier-lock.sh` |
| Linux command prediction *(optional)* | Command names and their next tokens join the suggestions when you type in a terminal (`sudo` → `pacman` → `-Syu`). | `vboard-linux-prediction.sh` |
| Startup repair (KDE) | Local Vault opens by itself after login, at the position and size of your Vboard window rule. | `vboard-startup-repair-r2.sh` |

Nothing here replaces or edits the Vboard package. Each installer adds a separate launcher in `~/.local/share/`, keeps a backup of anything it replaces, and the plain **Vboard** menu entry stays as it was — a mouse-only way back at every stage.

## Requirements

- Vboard **2.7.0** installed as a package (on Arch/CachyOS: `paru -S vboard`, then reboot so the input permissions apply), with its English (US) layout selected and typing already working.
- KDE Plasma 6 on Wayland (the startup repair needs KDE's `kreadconfig6`/`kwriteconfig6`; the other add-ons only need Vboard itself).
- Python 3.11+ with the `cryptography` and `PySide6` modules (Arch packages `python-cryptography`, `pyside6`) and `python-uinput`, which Vboard already uses.
- Bash. No network access is needed; nothing is downloaded.

## Install

Clone or download this repository, open a terminal in its folder, and run the installer in dry-run mode first:

```bash
bash deliverables/vboard-install-all.sh --check
```

It lists the steps, says which are already installed, and runs the next step's own read-only check without changing anything. Then:

```bash
bash deliverables/vboard-install-all.sh --apply
```

This runs the eleven installers in their reviewed order, each after its own check, and stops at the first refusal with that installer's message. Add `--no-optional` to leave out the distribution profiles, modifier locks and Linux prediction. It takes about two minutes. Afterwards: quit the running Vboard with **Options > Quit**, open **Vboard - Local Vault** from the application menu, click **PW** and create the vault — a passphrase of at least twelve characters, then a dummy entry to check the paste-and-expire flow before any real password goes in. The details are in [docs/INSTALLATION.md](docs/INSTALLATION.md); every installer also answers `--help`, and the ones with notes answer `--notes`.

Prefer to go one step at a time? Each installer works on its own: `--check`, then `--install` or `--apply`, then quit and reopen the keyboard. The order is in the installation guide.

## Uninstall

```bash
bash deliverables/vboard-install-all.sh --undo-all
```

Everything is undone in reverse order. Your encrypted vault data (`~/.local/share/vboard-local-vault/data/`) and your toolbar preferences are kept; the installers' backup folders remain for inspection and can be deleted by hand.

## Documentation

- [Installation guide](docs/INSTALLATION.md) — order, options, upgrading an existing installation, uninstalling
- [Features in detail](docs/FEATURES.md) — how each part behaves and its settings
- [Troubleshooting](docs/TROUBLESHOOTING.md) — what each refusal message means and what to do
- [Validation](docs/VALIDATION.md) — what is tested automatically and what only a desktop test can show
- [Development](docs/DEVELOPMENT.md) — repository layout, how installers are built, how to make a change
- [Security policy](SECURITY.md) — the vault's threat model and how to report a problem

## Contributing

Issues and pull requests are welcome, especially reports from other distributions, desktops and input setups. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first: the rules that keep this usable with a single pointer (single left clicks, no drags, no double-click requirements, nothing that can take the keyboard away) matter more than any feature.

## Licence and credits

This project is free software under the [GNU General Public License, version 3 or later](LICENSE). It modifies and embeds code from Vboard, copyright mdev588 and Archisman Panigrahi, licensed under the GPL-3.0. The English frequency data derives from [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer (CC BY-SA 4.0); the next-word model derives from sentences contributed to [Tatoeba](https://tatoeba.org) (CC BY 2.0 FR). Full notices: [licenses/NOTICE.md](licenses/NOTICE.md) and the `*-NOTICE.txt` files beside each data set, which are installed with it.
