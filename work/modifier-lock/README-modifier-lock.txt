Vboard double-click modifier locks — revision 1, 10 October 2026

USING IT
Shift, Ctrl and Alt (both left and right):
  One click: Vboard's existing one-key modifier, cleared after the next key.
  Two quick clicks: lock it down, including for mouse clicks in other apps.
  One click on a locked key: release it immediately.
The locked key has a gold highlight and a LOCK label. The double-click interval
is 600 ms, or your GTK desktop double-click interval if that is longer. Extra
GTK double/triple-click marker events are ignored, so a third ordinary click
releases the lock. There is no long press, new key row or configuration step.

File selection: open a folder, double-click Ctrl on Vboard, click several files,
then click the same Ctrl key once to release it. Ctrl remains physically held
between mouse clicks; you do not have to return to Vboard for each file.

Locked modifiers survive ordinary Vboard typing. Several can be held together,
such as Ctrl+Shift. The two Shift buttons are alternatives: selecting one clears
the other. Left/right Ctrl or Alt can be locked individually. Super and Caps
Lock keep their existing behaviour. Locks are never saved across restarts.

Ctrl/Alt locks clear and suppress word predictions to avoid accidental text or
shortcut insertion. Shift locks retain predictions and capitalise completion,
next-word and gesture suggestions (Caps Lock plus Shift gives lower case).
The toolbar's fixed/custom shortcuts still send exactly their configured chord;
unwanted locked modifiers are temporarily released and then restored.

RELEASING KEYS
Click the locked key once. ESC also releases every lock and sends ordinary Esc.
Locks are released when opening Menu, Commands, Options or an unassigned custom
button's setup, entering or leaving PW privacy mode, changing layouts, hiding,
closing, or normally exiting the keyboard. These are deliberate release points.
Modifiers can still be used for password entry once the PW window is open;
they are released again when it closes. No vault/session code or data is changed.

Locks behave like physical modifiers, including the desktop's Alt+mouse
bindings. Desktop behaviour still needs your check. Focus changes alone
do not release them, because holding Ctrl while working in another window is
the purpose of this feature. No inactivity timeout interrupts file selection.
If a device write fails, the code attempts to release every key it pressed;
a failed modifier release remains marked locked so it can be retried.

INSTALL — in a terminal, from the repository folder; no sudo
  bash deliverables/vboard-modifier-lock.sh --apply
Requires the reviewed working toolbar, prediction and next-word updates.
Expected final line:
  Modifier locks installed. Quit and reopen Vboard - Local Vault.
Choose Menu > Quit Vboard, then open the same Vboard - Local Vault entry.
Read-only compatibility check: --check. These instructions: --notes.

FILES / BACKUP / RISK
Updates:
  $HOME/.local/share/vboard-local-vault/launcher.py
Adds:
  $HOME/.local/share/vboard-local-vault/modifier_lock.py
  $HOME/.local/share/vboard-local-vault/README-modifier-lock.txt
Previous launcher backup:
  $HOME/.local/share/vboard-local-vault/modifier-lock-backup-r1/launcher.py
The installer resolves your home and prints every path before changes.
No sudo, new package, /usr modification, network access or configuration write.
Keyboard geometry, word models, command profiles, shortcuts, encrypted vault
data, unlock requirements and optional vault session duration are preserved.

The installer refuses unknown source/custom code before making changes.
A future Vboard package update could require a compatible revision before the
custom launcher starts. --undo does not depend on upstream source checks.

UNDO — in a terminal; no sudo
Release any active locks or quit Vboard first, then:
  bash deliverables/vboard-modifier-lock.sh --undo
Quit and reopen Vboard - Local Vault. Previous one-key modifiers return; the
previous next-word/automatic-space features remain installed. Only matching
files belonging to this add-on are removed; the original launcher is restored.
Undo this add-on before reapplying/checking/undoing earlier installers, which
expect their own launcher. Full undo order: modifier locks, next-word prediction,
prediction upgrade, distro Commands, toolbar. The vault session updater is
independent of these launcher changes.

VALIDATION / CHANGELOG DRAFT
2026-10-10 — verify this modifier-lock update on your own desktop.
The preceding next-word and automatic-space improvements were reported working.
Change: double-click Shift/Ctrl/Alt to hold real modifiers, visible LOCK state,
single-click release, exact toolbar chords and controlled cleanup on exit/PW.
Verify: double-click Ctrl, select several files, then click Ctrl once and check
that ordinary single-file selection returns. Test Shift across several keys.
Check a single click still applies to one key and PW clears prior locks.
Undo and all program paths are above. CHANGELOG.md and its next ID/template
were not supplied, so no ID or applied status has been invented.

Tests use the reviewed Vboard methods, event recordings, native Gtk and an
isolated X server with simulated file items and separate pointer input. They
cover persistent key-down/key-up, repeated keys, true double-click event order,
Shift predictions/gesture case, exact Copy modifiers, PW/hide/exit release,
failed-write cleanup, source checks, installer apply/check/reapply/undo and
rollback. They do not replace verification on your KDE Wayland desktop.

Technical references:
https://docs.gtk.org/gdk3/struct.EventButton.html
https://cdn.kernel.org/doc/html/latest/input/event-codes.html
