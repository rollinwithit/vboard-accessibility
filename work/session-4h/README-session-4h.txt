Vboard Local Vault — four-hour sessions, selected by default
Prepared 13 October 2026. Verify the behaviour on your own desktop.

CHANGES
The existing optional 60-minute session becomes a four-hour (240-minute)
session. "Keep unlocked for 4 hours" is ticked whenever the unlock, creation
or recovery prompt is shown. Entering the correct passphrase is still required.
The countdown displays hours:minutes:seconds, starting at 4:00:00.

The four hours start after successful unlock. Copying a password, reopening PW
and normal activity do not extend the deadline. The existing Linux boot-time
clock also counts time spent suspended. At expiry the vault locks and its owned
clipboard content clears. Lock now, closing the helper, or quitting the keyboard
can still end the session sooner. Restarting does not retain an unlocked session.

Untick the option for the original one-copy mode: copying locks the vault, and
an unlocked idle vault locks after five minutes. The next unlock prompt defaults
to four hours again. Clipboard copies still expire after two minutes even while
the vault remains unlocked. The minimum passphrase length remains 12 characters.
No password change, re-encryption or vault-data migration is performed.

INSTALL (in a terminal, from the repository folder)
1. Close the password helper with "Close and clear copied password" or "Lock now".
   Hiding it is not sufficient. The on-screen keyboard may remain running.
2. Run:
   bash deliverables/vboard-session-4h.sh --apply
3. Press PW again. Expect "Keep unlocked for 4 hours" already ticked.
   After unlocking, expect an Unlocked — 4:00:00 remaining countdown.

MODIFIED FILE (NO SUDO)
  $HOME/.local/share/vboard-local-vault/vault_ui.py
ADDED NOTES
  $HOME/.local/share/vboard-local-vault/README-session-4h.txt
BACKUP OF PREVIOUS PROGRAM SOURCE
  $HOME/.local/share/vboard-local-vault/four-hour-session-backup-r1/vault_ui.py

The updater checks the existing one-hour UI, session integration and storage
code before changing anything. It refuses an unreviewed variant or an active
vault helper. It reads only program files and acquires the existing vault.lock;
it does not open vault.json or any encrypted backup. It prints exact paths,
backs up the old UI and rolls back writes if an update fails.

The keyboard launcher, toolbar, prediction files, command profiles, vault data,
current passphrase, encryption and /usr files are not changed.

UNDO / RISK
If the password window fails to start, or to restore the one-hour unchecked
default, close the helper and run:
  bash deliverables/vboard-session-4h.sh --undo
Then press PW again. Undo restores the exact reviewed one-hour UI and removes
only these new notes. The program-source backup remains. Undo this update before
using an older updater that expects the one-hour UI's exact source.

Other modes: --check is read-only; --notes prints this document; --help lists modes.

VALIDATION
Offscreen Qt tests use only temporary dummy vaults and a controlled clock. They
cover the default tick, four-hour expiry, no extension on activity/reopening,
clipboard expiry, one-copy opt-out, manual lock, recovery/creation defaults and
the passphrase minimum. Installer tests use temporary program/data sentinels and
check read-only mode, repeated apply, undo, active-vault rejection and rollback.
Wayland behaviour on your own desktop remains for you to confirm.

CHANGELOG DRAFT — UNCONFIRMED
The user's CHANGELOG.md template and next free ID are unavailable; no ID invented.
Change: Extend the local vault session from 60 to 240 minutes and default the
Keep unlocked checkbox to checked; display an hours:minutes:seconds countdown.
Files: The UI, new notes and source backup paths listed above.
Sudo: No.
Verify: Reopen PW; checkbox is already ticked and says 4 hours; unlock once and
check the countdown; copying and reopening PW should not reset it.
Undo: bash deliverables/vboard-session-4h.sh --undo, then reopen PW.
Standing-note draft: Local-vault sessions now default to a fixed four hours after
authentication; opt out by unticking Keep unlocked, or end early using Lock now.
