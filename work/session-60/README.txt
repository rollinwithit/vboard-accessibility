Vboard Local Vault — r1 with optional 60-minute sessions, 9 October 2026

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
Your existing passphrase remains unchanged. Creating or changing a passphrase
still requires at least 12 characters.

For a single copy, leave Keep unlocked for 60 minutes unticked. PW > unlock >
click a name > click the destination > paste. The vault locks after copying.
The original five-minute idle lock still applies in this mode.

For repeated use, select Keep unlocked for 60 minutes BEFORE unlocking.
The hour starts after successful unlock and is a fixed maximum. Clicking,
copying, editing entries or changing the passphrase does not extend it.
During that hour, clicking a password copies it and hides the vault window;
PW reopens the list without another passphrase. Hide also keeps the session
running. Lock now, the window close button, or quitting Vboard locks it early
and clears this app's copied password. Restarting never resumes an old session.

Each copy still expires after two minutes, independently of the session.
Expiration leaves unrelated clipboard text alone. The session countdown is
shown at the bottom of the window. At the end of the hour the helper clears
its clipboard, drops the unlocked vault, and asks for the passphrase next time.
No plaintext password or session key is saved to disk to remember the session.

During the hour, anyone able to use your logged-in desktop can open PW and
copy saved passwords. This update does not monitor the desktop lock screen;
use Lock now to end the session before leaving the computer.
The timer uses Linux CLOCK_BOOTTIME, so suspend time counts toward the hour.
After resuming, expiry is checked before a password can be copied or the
list presented. A suspended/frozen process cannot erase memory until it runs.
Clock reference: https://docs.python.org/3/library/time.html#time.CLOCK_BOOTTIME

Suggestions and gesture recognition are paused while the vault window is
open and resume when it hides. They are paused before PW opens it again.
This affects this customized Vboard instance, not other keyboards or IMEs.

Manage lets you edit/delete entries and change the vault passphrase. An empty
entry password field during editing means keep its current value. Entry names
are encrypted too. All vault controls work with single left clicks.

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

SESSION UPDATE / UNDO (in a terminal, from the repository folder)
Close the vault window before updating; the keyboard may remain open.
bash deliverables/vboard-session-60.sh --apply
Then Options > Quit and reopen Vboard - Local Vault, so the keyboard loads
the updated integration. The update accepts the original r1 or the reviewed
short-unlock patch and enforces the original 12-character minimum either way.

Updates these four files:
  $HOME/.local/share/vboard-local-vault/vault_store.py
  $HOME/.local/share/vboard-local-vault/vault_ui.py
  $HOME/.local/share/vboard-local-vault/integration.py
  $HOME/.local/share/vboard-local-vault/README.txt
Keeps prior program files under:
  $HOME/.local/share/vboard-local-vault/hour-session-backup-r1/
Does not read or alter the encrypted vault contents. No sudo, packages,
autostart edits, changes to the existing passphrase, or network access.

To undo this feature, close the vault and run:
bash deliverables/vboard-session-60.sh --undo
Then quit/reopen Vboard - Local Vault. This restores original r1 behaviour
and the 12-character minimum, even if short-unlock was installed earlier.
It does not change your chosen passphrase or saved passwords. Undo this
session update before running the Local Vault installer's --uninstall.
Do not run the older short-unlock updater over this session update.

VALIDATION / CHANGELOG DRAFT
Status: unconfirmed until you verify the update on your desktop.
Change: Add opt-in fixed 60-minute unlocked session, countdown, Hide and Lock
now controls; preserve 120-second clipboard expiry and 12-character minimum.
Restore normal keyboard suggestions while the vault window is hidden.
Verify: use the checkbox, copy a dummy entry, reopen PW without a passphrase,
then Lock now and verify PW asks again. Check clipboard expiry and eventual
session expiry on the desktop. UI/timer tests use a controlled clock locally;
native Wayland focus and clipboard handling still require the desktop check.
Undo: --undo above, then restart the custom keyboard.
Changelog ID/template pending because CHANGELOG.md was not supplied.
