Vboard accessibility toolbar — revision 1, 10 October 2026

Header: Esc | Custom 1 | Custom 2 | Copy | Paste | PrtSc | PgUp | PgDn |
Delete | Commands | Menu. Appearance, opacity, Options, Hide and Quit are in
Menu. The wide Shift, aligned arrows and PW key remain in their current places.

CUSTOM BUTTONS
Click an unconfigured Custom button, or Menu > Configure custom buttons.
Name each button, tick Ctrl/Alt/Shift/Super as needed and choose its key.
All setup works with left clicks and Vboard; no physical key chord is required.
The two buttons can send one chord each, including F1–F12, navigation keys and
ordinary keys. They start unconfigured. Names can be up to 16 characters;
long names shorten visually in the header and are retained in the editor.
Each toolbar action uses exactly its configured modifiers and resets any
sticky modifier selection. Caps Lock continues to follow the desktop state.

COPY AND PASTE
Default: Ctrl+C / Ctrl+V. In Menu, tick Terminal Copy/Paste for Ctrl+Shift+C /
Ctrl+Shift+V. The header then shows Copy T / Paste T. This setting is manual
and saved, not automatic detection of the active application. Select the
text or click the destination before using these buttons.
PrtSc sends the PrintScreen key and follows your desktop screenshot binding.
It does not assume a particular screenshot application or region mode.
PgUp, PgDn and Delete send the corresponding keys once per click.

LINUX COMMANDS
Commands opens a tall, narrow window. One click on a row copies its command
without a trailing newline. It never executes the selected command or pastes
it automatically. Click your console, paste, review and press Enter there.
Commands containing uppercase placeholders need those values filled in.
The window starts with 60 editable CachyOS/Arch and general Linux recipes.
Use Add, Edit and Delete to maintain your own list. These entries are plain
text; keep passwords in PW. Search matches names, commands, categories and
notes. Categories filter the saved recipes.
Installed commands lists executable names found in the current PATH plus
Fish builtins. It scans names without executing those programs; it asks Fish
for builtin names using --no-config. It is not a list of every possible Linux
command, shell alias or function, and does not know every command's arguments.
Some saved recipes require the packages/services named in their notes.
Hide or the command window's X hides it. It stays alive while Vboard runs to
keep supplying copied text on Wayland; Commands brings it back. Quitting
Vboard ends its helper processes. Copied ordinary commands may remain in your
clipboard manager. Clipboard expiration for PW is handled by the existing
vault separately. New shortcuts and recipes are saved outside vault data.

INSTALL (in a terminal, from the repository folder; no sudo)
  bash deliverables/vboard-accessibility-toolbar.sh --check
  bash deliverables/vboard-accessibility-toolbar.sh --apply
Expected last line: Toolbar installed. Quit and reopen Vboard - Local Vault.
Use the current keyboard's Options > Quit, then launch Vboard - Local Vault
from your application menu. After the update, Quit is in Menu > Quit Vboard.
If necessary, the existing direct launcher remains available:
  bash "$HOME/.local/share/vboard-local-vault/installer.sh" --run

CHANGES / FILES
Replaces only this existing program file, after compatibility checks:
  $HOME/.local/share/vboard-local-vault/launcher.py
Adds these files:
  $HOME/.local/share/vboard-local-vault/accessibility_model.py
  $HOME/.local/share/vboard-local-vault/accessibility_ui.py
  $HOME/.local/share/vboard-local-vault/accessibility_toolbar.py
  $HOME/.local/share/vboard-local-vault/README-toolbar.txt
Backs up the original launcher here:
  $HOME/.local/share/vboard-local-vault/toolbar-backup-r1/launcher.py
Settings created when you first save an edit:
  $HOME/.config/vboard/accessibility/shortcuts.json
  $HOME/.config/vboard/accessibility/commands.json
The installer prints resolved full paths. Normal Vboard appearance/geometry
continues to use $HOME/.config/vboard/settings.conf through Vboard itself.
No sudo, added packages, /usr edits or autostart changes. Password data,
passphrase minimum and vault session settings are untouched. Compatible with
the original Local Vault r1 or its optional 60-minute session update.

UNDO (in a terminal)
  bash deliverables/vboard-accessibility-toolbar.sh --undo
Then Menu > Quit Vboard and reopen Vboard - Local Vault. Restores the original
launcher and removes only this add-on's matching program files. Your custom
shortcut and command settings remain so you can reapply later. Undo this
add-on before uninstalling Local Vault using its original installer.

VALIDATION / LIMITS
Checked locally with the supplied Vboard 2.7.0 window/constants source and the
reviewed upstream uinput backend structure. The added keys are registered as
device capabilities before the virtual keyboard is created. Source checks
compare Python ASTs parsed with the same interpreter, not cross-version AST
hashes. If the package's header or backend structure changes, installation
stops before changing files; undo remains available.
Automated checks cover key registration, exact chord press/release, preferences,
copy without execution/newline, helper hiding, persistence and update/undo.
Native Wayland focus, desktop PrintScreen handling and placement still need
verification on your desktop. A narrower keyboard can truncate header labels; it can
be widened using your existing window controls. A future package update could
require a compatible add-on revision before the custom launcher can run.

CHANGELOG DRAFT — verify on your desktop
Date: 2026-10-10
Change: Add two configurable chord buttons; Copy, Paste, PrintScreen, Page Up,
Page Down and Delete; searchable tall command-copy window; consolidated Menu.
Preserve PW and existing vault code/data/session behaviour.
Files and rollback: listed above.
Verify: restart Vboard - Local Vault; try Copy/Paste in a text editor; use
Terminal Copy/Paste in a console; try navigation and PrtSc; configure a custom
Ctrl+A button; copy the System and kernel recipe and verify uname -a appears
at the console prompt without running until you press Enter. Confirm PW and
wide Shift still work. Send the installer output and a screenshot if needed.
Status: unconfirmed until desktop verification. Changelog ID and exact
CHANGELOG.md template remain pending because that file was not supplied.

Source references:
https://github.com/archisman-panigrahi/vboard/blob/master/vboard/input_backends.py
https://docs.gtk.org/gtk3/class.HeaderBar.html
https://doc.qt.io/qt-6/qclipboard.html
https://man.archlinux.org/man/pacman.8.en
