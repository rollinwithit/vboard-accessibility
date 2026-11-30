Vboard Linux + English prediction r1
Prepared 2026-10-10. Verify the behaviour on your own desktop.

USE
From the repository folder, run in a terminal:
  bash deliverables/vboard-linux-prediction.sh --apply
Quit and reopen Vboard - Local Vault. The running instance is not modified.
No new launcher, package installation, network download or sudo is needed.

Try typing su, then clicking sudo, pacman, -Syu in the prediction bar.
It should insert exactly: sudo pacman -Syu followed by one space.
It never presses Enter. Test in a text editor if you just want to see it work.
After Enter or Esc, try normal English: I would -> like -> to.
Use --check for a read-only compatibility check and --notes for this document.

WHAT IT ADDS
232 bundled command names, 91 recognized command contexts and 542 next-token
choices. Names of executable files on your PATH are also read once at startup.
No executable is launched during discovery; relative PATH entries are ignored.

Command grammar covers pacman, paru, yay, apt, apt-get, apt-cache, apt-mark,
apt-file, dpkg, dpkg-query, dnf, dnf5, yum, rpm, zypper, apk, flatpak and snap.
It also covers common git, systemctl, journalctl, ip, nmcli, docker and podman
sequences. sudo and doas offer command names, including other distro tools.
Other bundled/installed names receive spelling completion only. This does not
install those tools or imply they exist on the computer you are administering.

Examples of choices while typing:
  sudo -> pacman -> -Syu
  apt -> install
  apt -> list -> --installed
  dnf -> upgrade -> --refresh
  dnf5 -> repo -> list
  zypper -> refresh
  apk -> info -> -L
  flatpak -> remote-add -> --if-not-exists
  git -> remote -> -v

Type the first letters or flag characters to narrow the five visible choices.
Command spelling is case sensitive, including -Syu, -Qi, -L and command names
with digits, dots, underscores or hyphens. Choosing a command preserves its
literal spelling even if Shift is locked. English retains existing case rules.
Every selected token gets one trailing space; an already typed prefix is kept.

Both English prediction models stay in use. Outside recognized command context,
English retains the first two positions when possible, with room for command
completions after two typed characters. An exact command is offered first.
All distro vocabularies are available together; the Commands window and its
selected distro are unchanged. No new switch or extra typing mode is required.

LIMITS
This is broad command assistance, not every Linux option or repository package.
It does not enumerate remote repositories, package names, files, server names,
aliases, shell functions or arbitrary command/plugin syntax. Some commands
require separately installed tools/plugins or differ by version.
After an unknown argument, structured command suggestions stop until a boundary.
It offers individual tokens, not pasted multi-command scripts or placeholders.
Normal English resumes after Enter, Esc, navigation, or a punctuation boundary.
You can mention commands in prose; a recognized command word can temporarily
switch its next-word choices to command syntax.

Like the existing predictor, it sees only keys/predictions sent through Vboard.
It cannot see a Wayland application's cursor position, existing text, pasted
text or edits by another keyboard. Moving to another field with the mouse may
leave stale context; Esc clears it without choosing a suggestion.
Changing keyboard layout/Caps Lock, hiding Vboard, disabling prediction, command
shortcuts and entering PW clear prediction context. Idle context expires after
five minutes. Unknown arguments are not retained as completed context; only a
bounded current token, recognized command path, and up to two English words
exist in memory. There is no history file, learning, clipboard read or network.
The existing PW privacy behavior is preserved; Vboard cannot identify unrelated
password fields in other applications automatically.

FILES CHANGED (NO SUDO)
  $HOME/.local/share/vboard-local-vault/launcher.py
FILES ADDED
  $HOME/.local/share/vboard-local-vault/linux_prediction.py
  $HOME/.local/share/vboard-local-vault/linux-command-prediction.json
  $HOME/.local/share/vboard-local-vault/README-linux-prediction.txt
LAUNCHER BACKUP
  $HOME/.local/share/vboard-local-vault/linux-prediction-backup-r1/launcher.py

The installer accepts either the reviewed next-word launcher or that launcher
with the optional modifier-lock update. It preserves the variant present.
Existing prediction models, commands, shortcuts, settings and encrypted vault
data are not replaced. No files under /usr are changed. All files are checked
before writing; an incompatible version is refused. The original launcher is
backed up; writes are atomic and partial installation is rolled back on error.

UNDO / RISK
A future Vboard package change may fail compatibility checks or stop the custom
launcher starting. Undo restores the exact prior reviewed launcher and removes
only these three new files. Keep the installer. In a terminal:
  bash deliverables/vboard-linux-prediction.sh --undo
Quit and reopen Vboard - Local Vault. Undo does not require the current system
package to match. Undo newer launcher-changing add-ons before undoing this one.

VERIFICATION PERFORMED BEFORE DELIVERY
Tests cover English/command chaining, exact flag case, digits/punctuation,
spacing, prefix/backspace behavior, private/disabled/expired contexts, emission
failures, executable-name discovery, both launcher variants and rollback.
Native GTK tests exercise actual prediction buttons with the reviewed keyboard
and optional modifier locks using a simulated input backend on X11. Your
Wayland compositor and actual input device must still be checked by you.

SOURCE REFERENCES (CATALOG FACTS; NO MANUAL PROSE COPIED)
https://man.archlinux.org/man/pacman.8
https://manpages.debian.org/stable/apt/apt.8.en.html
https://dnf.readthedocs.io/en/latest/command_ref.html
https://dnf5.readthedocs.io/en/latest/dnf5.8.html
https://manpages.opensuse.org/Tumbleweed/zypper/zypper.8.en.html
https://docs.alpinelinux.org/user-handbook/0.1a/Working/apk.html
https://docs.flatpak.org/en/latest/flatpak-command-reference.html
https://snapcraft.io/docs/
https://git-scm.com/docs/git
https://docs.docker.com/reference/cli/docker/
https://docs.podman.io/en/stable/markdown/podman-logs.1.html
https://docs.podman.io/en/latest/markdown/podman-compose.1.html
https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nmcli.html
https://www.freedesktop.org/software/systemd/man/255/journalctl.html
https://github.com/systemd/systemd/blob/main/man/systemctl.xml
https://www.man7.org/linux/man-pages/man8/ip.8.html
The existing English models and their attribution/license notices are unchanged.

CHANGELOG DRAFT — UNCONFIRMED
The user's CHANGELOG.md template and next free entry ID were not available;
do not assign an invented ID or record this as applied yet.
Change: Extend Vboard English completion/next-word prediction with Linux command
names, case-sensitive flags and contextual multi-distro command tokens.
Files: The four program paths and launcher backup listed above.
Sudo: No.
Undo: bash deliverables/vboard-linux-prediction.sh --undo, then restart.
Verify: In a text editor, select sudo -> pacman -> -Syu and check spacing/case;
test English, PW blank suggestions, and modifier locks if installed.
Standing notes: Command suggestions insert text only; no Enter or execution.
