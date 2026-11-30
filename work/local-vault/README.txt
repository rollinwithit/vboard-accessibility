Vboard Local Vault — revision 2 (revision 1 of 9 October 2026 with updated notes)

WHAT THIS ADDS
Vboard - Local Vault is a separate application-menu entry. It preserves the
working wide left Shift and aligned arrows, and adds PW in the empty position
above Right. Your existing Vboard - Wide Shift launcher stays available.

No sudo, package installation, network connection, Vaultwarden integration,
autostart change, or edits under /usr. The keyboard still saves its usual
$HOME/.config/vboard/settings.conf. Vault privacy mode does not change the
saved gesture or text-prediction preferences.

FILES
Program: $HOME/.local/share/vboard-local-vault/
  installer.sh, launcher.py, compatibility.py, integration.py,
  vault_store.py, vault_ui.py, README.txt
Menu: $HOME/.local/share/applications/vboard-local-vault.desktop
Data, created on first opening PW:
  $HOME/.local/share/vboard-local-vault/data/vault.json
  $HOME/.local/share/vboard-local-vault/data/vault.previous.json
  $HOME/.local/share/vboard-local-vault/data/vault.lock
Recovery also writes vault.before-restore.json in that data directory.
The installer prints the resolved full paths. Data files use mode 600;
the vault directory uses mode 700.

INSTALL / START (Bash scripts; run them from the repository folder in a terminal)
bash deliverables/vboard-local-vault-r2.sh --install
Use Vboard Options > Quit; X can merely hide the old keyboard.
Open application menu > Utilities > Vboard - Local Vault.
If the menu has not refreshed, launch directly:
bash "$HOME/.local/share/vboard-local-vault/installer.sh" --run

FIRST USE
1. Click PW. Create a separate passphrase (at least 12 characters; several
   memorable words are useful). Do not send your passphrase or passwords
   to anyone, including AI assistants. Keep a safe copy of the passphrase;
   it cannot be reset.
2. Use Add password to save a DUMMY entry before any real credentials.
3. Click its large name button. The vault locks and its window hides.
   Click a normal text editor and paste using Vboard Ctrl then V.
4. Verify that the dummy text is absent from clipboard history, and that
   it can no longer be pasted after two minutes. Also check that typing
   the unlock passphrase with Vboard shows no word suggestions and that
   keyboard focus stays in the password field.
5. Only after these checks, replace the dummy entry with your real entries.

DAILY USE
PW > enter vault passphrase > click a name > click the destination > paste.
The clipboard lasts 120 seconds. There is no automatic typing or submission.
Clicking PW again brings the locked window back. Closing that window clears
its copied password immediately. A hidden helper stays alive to serve the
clipboard, then exits after its timer. It does not start at login.

The unlocked vault and partially typed fields lock/clear after five minutes
without a click or keystroke in the vault window. The keyboard's suggestions
and gesture recognition are temporarily suppressed while the helper is
running, including during the clipboard interval. They resume when it exits.
This applies to this customized Vboard instance, not another keyboard or IME.

Manage lets you edit/delete entries and change the vault passphrase. During
editing, an empty password field means keep the existing password. Names
are encrypted too. Single left clicks suffice; no right click, double click,
drag, or physical shortcut is required by the vault's controls.

BACKUPS / RECOVERY
Every save keeps the previous encrypted vault as vault.previous.json.
This is one previous version, not unlimited history or a disk-failure backup.
Copy the encrypted data directory to your usual backup location for protection
against disk loss. Keep the passphrase separately; forgetting it loses access.

Recover previous saved version on the unlock screen authenticates the backup
before restoring it. Recovery preserves the current encrypted file as
vault.before-restore.json. The backup created when changing the passphrase
still uses the OLD passphrase. A later save updates the rolling backup.
Deletion is from the current vault; an older encrypted copy can remain in
backups. No secure-erasure guarantee is made, particularly on SSDs.

ENCRYPTION AND LIMITS
Uses cryptography's AES-256-GCM, random 16-byte salt and 12-byte nonce,
and scrypt with n=131072, r=8, p=1 (about 128 MiB per derivation).
The version identifier is authenticated. Parameters are fixed in code;
the file cannot request arbitrary KDF resource usage. An exclusive file
lock prevents simultaneous helpers from writing. Writes and backups use
encrypted temporary files, atomic replacement, and fsync. No plaintext
passwords are intentionally written to files, arguments, environment,
logs, or notifications. Core dumps are disabled for the vault process.

This is a small custom utility, not an independently audited password
manager. Local checks do not establish that it is free of security defects.
Encryption protects the file at rest. It cannot protect an unlocked desktop
against malware, root, or software that can capture keys/read process memory.
Python and Qt cannot promise complete erasure of all freed memory copies;
unlocked values may also reach swap or hibernation depending on your system.

Copying necessarily exposes the selected password to the desktop clipboard.
The MIME markers x-kde-passwordManagerHint=secret and
application/x-copyq-secret=1 request exclusion from compatible clipboard
histories. Other history/sync tools may ignore them. Source references:
https://github.com/keepassxreboot/keepassxc/issues/10634
https://github.com/hluk/CopyQ/blob/master/docs/security.rst
https://doc.qt.io/qt-6/qclipboard.html
https://cryptography.io/en/stable/hazmat/primitives/aead/
https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/

The timer clears the clipboard only while this helper's MIME object still
owns its contents. It does not erase text copied afterward. Expiry relies
on the running event loop and desktop clipboard implementation; a crashed,
frozen, or suspended process cannot run its timer on time. Clearing cannot
remove a copy already retained by another app, history service, or device.
Verify the dummy flow on your own desktop before saving real secrets.

ROLLBACK (in a terminal)
Quit Vboard - Local Vault with Options > Quit. Reopen Vboard - Wide Shift.
To remove the new launcher and its program files:
bash "$HOME/.local/share/vboard-local-vault/installer.sh" --uninstall
(the installed copy of this installer always matches the installed files)
The encrypted data is deliberately kept. Existing Wide Shift files remain.
The installer refuses to overwrite or remove different existing program
files. A Vboard package update can make its source checks reject a launch;
send the new window.py for review if that occurs.

VALIDATION / CHANGELOG DRAFT
Status: unconfirmed until you verify the installation and the dummy flow.
Local tests cover authenticated encryption, wrong-passphrase/tamper rejection,
backup/recovery, access modes, concurrent access, failed writes, GUI workflows,
clipboard replacement/expiry, privacy hooks, and installation/rollback.
Native Wayland placement, focus, clipboard history and uinput typing require
the user's desktop test. Offscreen Qt tests cannot verify those behaviours.
Changelog ID/template pending: the user's CHANGELOG.md was not supplied.
Change: Add separate Vboard - Local Vault launcher, PW key, local encrypted
password storage, named copy buttons, two-minute clipboard expiry, five-minute
idle lock, and encrypted previous-version backup. Keep working Wide Shift.
Verify: complete the dummy-password flow above and check normal keyboard use.
Undo: quit new launcher, reopen Vboard - Wide Shift, run --uninstall.
