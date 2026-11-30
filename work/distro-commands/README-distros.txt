Vboard command distributions — revision 1, 10 October 2026

WHAT CHANGES
Commands now has a Target distribution dropdown at the top:
  Arch / CachyOS
  Ubuntu / Linux Mint
  Debian
  Fedora
  RHEL / Rocky / AlmaLinux
  openSUSE Leap
  openSUSE Tumbleweed
  Alpine Linux
Select the distribution of the machine receiving your pasted command, including
a remote SSH terminal. Your last selection is saved. Switching profiles only
changes the saved recipes shown; it does not connect to or change any machine.

Each profile has its own searchable, editable list. Package recipes use the
appropriate package manager; Alpine uses OpenRC service recipes. General file,
network, SSH and Git recipes remain available. Some require the tools named in
the notes. These are practical starter collections, not every possible Linux
command or a release-upgrade playbook. A profile does not guarantee that every
tool or service is installed on the target, particularly inside containers.
Commands with uppercase placeholders need those values filled in before use.

Clicking a command copies exactly that line without Enter or a trailing newline.
Nothing is pasted or run automatically. You choose the destination terminal.
No recipe includes automatic yes/force flags. Alpine privilege requirements are
described in its notes
because sudo/doas availability differs between installations.

The second dropdown includes "Installed on <your hostname> (local)"; the
displayed name follows the computer the keyboard runs on. This list comes only
from the keyboard computer's PATH and Fish builtins. It cannot inspect a remote
machine. The distribution selector is disabled while viewing this local list.

PRESERVING YOUR EDITS
Your existing saved list, including additions, edits and deletions, becomes the
Arch/CachyOS profile when the new collection is first opened. Other profiles
start with their own recipes. Select a profile before using Add/Edit/Delete.
The last selection and all eight lists are saved together when you switch
profiles or save an edit. Opening the window alone does not create the file.

The previous commands.json file is never rewritten by this update or new UI.
After first saving command-profiles.json, that new file is the active collection;
later changes made manually to the old commands.json are not re-imported.
Undo leaves both files intact. With the old UI you see the old commands.json
list; new per-distro edits reappear if you apply this update again.

INSTALL — in a terminal, from the repository folder; no sudo
  bash deliverables/vboard-command-distros.sh --apply
Expected last line:
  Distribution selector installed. Quit and reopen Vboard - Local Vault.
Use Menu > Quit Vboard, then open the same Vboard - Local Vault application-menu
entry. Commands should now show Target distribution at the top. No new app menu
entry is created. Merely hiding the keyboard or Commands window does not reload
its program code. The keyboard can stay open while you run the update command.
Read-only check: use --check in place of --apply.

EXACT CHANGES
Replaces this program file:
  $HOME/.local/share/vboard-local-vault/accessibility_ui.py
Adds these program files:
  $HOME/.local/share/vboard-local-vault/command_profiles.py
  $HOME/.local/share/vboard-local-vault/README-distros.txt
Original UI backup:
  $HOME/.local/share/vboard-local-vault/distro-commands-backup-r1/accessibility_ui.py
New preferences created on first selection change or edit:
  $HOME/.config/vboard/accessibility/command-profiles.json
Prior saved commands remain here:
  $HOME/.config/vboard/accessibility/commands.json
The installer resolves paths from your home directory and prints them before
changing files. No sudo, new packages, /usr edits, autostart changes or network
access during installation. Keyboard layout, shortcut settings, launcher,
passwords, passphrase policy and vault session features remain unchanged.

UNDO — in a terminal
  bash deliverables/vboard-command-distros.sh --undo
Then Menu > Quit Vboard and reopen Vboard - Local Vault. Restores the reviewed
previous UI and removes only this update's matching added program files. Keeps
both command settings files. Undo this update before using the older toolbar
installer's --undo, --apply or --check; that installer recognises the old UI.

If installation stops because a program file has changed, send the error.
Unexpected source files are not overwritten. A problem in the new Commands UI
could prevent the Commands/custom-shortcut editor opening; undo restores the
previous working UI. The keyboard and PW run separately from that helper.

VERIFICATION / CHANGELOG DRAFT
2026-10-10 — verify this update on your own desktop.
Change: Add remembered distribution selector and eight independently editable
recipe collections to the Commands window. Preserve the original saved list
under Arch/CachyOS and clearly label the local installed-command list.
Verify: select Ubuntu, search installed packages and click its row; paste into
a text editor to see apt list --installed without executing it. Switch back to
Arch/CachyOS to confirm your previous entries. Restart Vboard and check that the
chosen distribution is remembered. Add/edit/delete applies only to that profile.
Undo and affected paths: listed above.
Previous accessibility-toolbar revision: confirmed working by the user on
2026-10-10. This new distribution update is a separate, unconfirmed change.
Exact CHANGELOG.md template and next ID remain pending because that file has
not been supplied.

Validation: local tests cover all profiles, legacy-edit preservation, selection
persistence, per-profile edits, literal clipboard copying, local-host labelling,
concurrent-edit rejection and installer apply/undo/rollback. Qt rendering was
checked locally. Native Wayland operation of this revision still needs your
check; no package recipe was executed against your machines.

Primary references checked 10 October 2026:
Ubuntu APT: https://ubuntu.com/server/docs/how-to/software/package-management/
Debian APT: https://manpages.debian.org/trixie/apt/apt.8.en.html
Debian dpkg-query: https://manpages.debian.org/dpkg-query
DNF: https://dnf.readthedocs.io/en/stable/command_ref.html
DNF5: https://dnf5.readthedocs.io/en/latest/dnf5.8.html
RPM: https://rpm.org/docs/latest/man/rpm.8
Zypper: https://manpages.opensuse.org/Tumbleweed/zypper/zypper.8.en.html
Tumbleweed: https://doc.opensuse.org/documentation/tumbleweed/updating_upgrading_reverting/
Alpine packages: https://docs.alpinelinux.org/user-handbook/0.1a/Working/apk.html
Alpine OpenRC: https://docs.alpinelinux.org/user-handbook/0.1a/Working/openrc.html
