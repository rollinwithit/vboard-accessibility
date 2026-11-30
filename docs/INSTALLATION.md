# Installation guide

Everything installs into your home folder, without `sudo`, from the `deliverables/` folder of this repository. Every installer has a read-only check, prints the full path of every file it writes, keeps a backup of anything it replaces, and has an undo. The Vboard package itself is never edited.

## Before you start

1. **Vboard 2.7.0 must be installed and typing.** On Arch/CachyOS: `paru -S vboard`, reboot (the uinput permission takes effect at the next boot), open Vboard, click into a text field and type a few letters. Select the English (US) layout in Vboard if it isn't already.
2. **Python modules:** `cryptography` and `PySide6` (Arch packages `python-cryptography` and `pyside6`). `python-uinput` comes with Vboard. The installers check for these and stop with a message if one is missing; nothing is downloaded.
3. **KDE Plasma 6 on Wayland** for the startup repair. The other add-ons work wherever Vboard works.
4. Open a terminal in the repository folder. All commands below are relative to it.

## One command

```bash
bash deliverables/vboard-install-all.sh --check     # dry run: nothing changes
bash deliverables/vboard-install-all.sh --apply     # install every pending step
```

`--check` lists the eleven steps, marks which are already installed (so it is safe to run on a machine that has some of them), and runs the next pending step's own read-only check. `--apply` runs each pending installer's check and then its install mode, in the reviewed order, and stops at the first refusal, printing that installer's message. Steps that succeeded stay installed; after you fix the cause, run `--apply` again and it continues from where it stopped.

Options:

- `--no-optional` leaves out the three optional add-ons (distribution command profiles, modifier locks, Linux prediction). You can't add the distribution profiles later without undoing the predictions first (see *Order matters*), so decide now.
- `--status` shows the same listing without running anything.
- `--undo-all` undoes every installed step in reverse order.

When `--apply` finishes: quit the running Vboard with **Options > Quit** (the X only hides it), open **Vboard - Local Vault** from the application menu (Utilities), and do the first-use routine below.

## First use of the vault

1. Click **PW**. Create a passphrase of at least twelve characters — several memorable words work well. Keep a safe copy; it cannot be reset. Don't give it to anyone, including AI assistants. While you type it, Vboard shows no suggestions and keeps focus in the passphrase field; check both. **Keep unlocked for 4 hours** is ticked by default.
2. **Add password** — a dummy entry with made-up text.
3. Click its large name button. The vault locks and hides. Click into a plain text editor (not a terminal, whose paste shortcut differs) and paste with Vboard's **Ctrl** then **V**: the dummy text appears.
4. Open your clipboard history (Klipper): the dummy text must not be listed. Wait two minutes and paste again: nothing comes out.
5. Only now delete the dummy entry in **Manage** and add real ones.

`bash deliverables/vboard-local-vault-r2.sh --notes` prints the full vault notes, including backups, recovery and the encryption details.

## Step by step instead

Each installer can be run on its own. The order below is the one the installers expect; each later one checks that the earlier ones are in place.

| # | Step | Command | Undo |
| --- | --- | --- | --- |
| 1 | Wide left Shift | `bash deliverables/vboard-wide-shift-r2.sh --install` | `bash ~/.local/share/vboard-wide-shift/vboard-wide-shift.sh --uninstall` |
| 2 | Local Vault (PW key) | `bash deliverables/vboard-local-vault-r2.sh --install` | `bash ~/.local/share/vboard-local-vault/installer.sh --uninstall` (keeps the encrypted data) |
| 3 | Hour-long sessions | `bash deliverables/vboard-session-60.sh --apply` | `... --undo` |
| 4 | Four-hour sessions, ticked by default | `bash deliverables/vboard-session-4h.sh --apply` | `... --undo` |
| 5 | Accessibility toolbar | `bash deliverables/vboard-accessibility-toolbar.sh --apply` | `... --undo` |
| 6 | Distribution command profiles *(optional)* | `bash deliverables/vboard-command-distros.sh --apply` | `... --undo` |
| 7 | Ranked English completion | `bash deliverables/vboard-prediction-upgrade.sh --apply` | `... --undo` |
| 8 | Next-word suggestions | `bash deliverables/vboard-next-word.sh --apply` | `... --undo` |
| 9 | Modifier locks *(optional)* | `bash deliverables/vboard-modifier-lock.sh --apply` | `... --undo` |
| 10 | Linux command prediction *(optional)* | `bash deliverables/vboard-linux-prediction.sh --apply` | `... --undo` |
| 11 | Startup repair (KDE) | `bash deliverables/vboard-startup-repair-r2.sh --apply` | `... --undo` |

Run `--check` before each apply; it is read-only and says `compatible`, `already applied`, or why not. Quit and reopen **Vboard - Local Vault** after each launcher change (steps 5–10) so the keyboard loads the new code. For steps 3 and 4, close the vault helper window first (**Lock now** or its close button); the keyboard may stay open.

### Order matters

- The two session updates go on in order: the four-hour update requires the hour-long one.
- The **distribution profiles** must go on straight after the toolbar. Applied later, they refuse because the predictions have since rewritten the launcher. To add them afterwards: undo Linux prediction, modifier locks, next-word and the completion upgrade in that order, apply the profiles, then re-apply the four. Each undo keeps your settings.
- **Modifier locks** must go on before **Linux prediction**; Linux prediction accepts the launcher with or without them.
- The **startup repair** goes last: it starts the installed Local Vault.
- Undo in reverse order of installation. `--undo-all` does this for you.

The wide Shift and Local Vault installers copy themselves next to the files they install, so the undo that matches an installation is always the installed copy, whatever revision the repository has moved on to.

## The startup repair, in more detail

It is KDE-only and does three things: a desktop autostart entry that waits until Plasma and `/dev/uinput` are ready before starting Local Vault; menu entries that point at that session launcher (including an alias for Vboard's own application ID, so desktop-file launches land in Local Vault); and an empty KWin `InputMethod` setting, so the keyboard runs as a normal autostarted application rather than as the compositor's virtual keyboard.

If you have a KWin window rule for Vboard with a position and size (System Settings > Window Management > Window Rules, matched on the window class `io.github.archisman-panigrahi.vboard`), the repair records it and the launcher re-applies it on every start, because the Vboard package otherwise resets the rule to the top-left corner on each launch. Without a rule, KWin places the keyboard and nothing is recorded. After changing the rule later, run `bash deliverables/vboard-startup-repair-r2.sh --record-geometry` to save the new values. `--status` shows the state, the verified files, the saved geometry and the last launcher messages from `~/.local/state/vboard-local-vault/startup.log`.

## Upgrading an existing installation

Installers compare the files they find against the exact versions they were reviewed with and refuse anything else, so the rule is simple: undo a component with the revision that installed it, then install the new revision. `--check` on each installer tells you where you stand; `vboard-install-all.sh --status` summarises it. Revisions are named `-rN` in the installer file name when a change affects installed files; a change in notes only keeps the name and the installers recognise the earlier notes.

If you installed the startup repair as revision 1 (the author's own early machines only), undo it with that revision's script before applying r2.

## Uninstalling

```bash
bash deliverables/vboard-install-all.sh --undo-all
```

This leaves: the encrypted vault data in `~/.local/share/vboard-local-vault/data/` (delete it yourself if you want it gone — it is useless without the passphrase, but it is yours), your toolbar and command preferences in `~/.config/vboard/accessibility/`, and the installers' backup folders (`*-backup-r1/`, `startup-repair-backup-r2/`) under `~/.local/share/vboard-local-vault/`. Remove that folder by hand when you are sure.
