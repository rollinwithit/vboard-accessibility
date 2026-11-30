Vboard startup repair — revision 2 (developer notes)

Revision 1 (November 2026) was written for one machine: it refused any other
hostname, checked the Vboard version through pacman, required an existing KWin
window rule, and hard-coded that machine's starting position and size.

Revision 2 keeps the same approach — a session launcher that waits for Plasma
and /dev/uinput, stops the Vboard package from resetting its window rule, and
starts the installed Local Vault from a desktop autostart entry — with:
  - no hostname check; refuses only root;
  - the Vboard source check from the installed Local Vault compatibility.py
    instead of pacman, so it works wherever the other installers work;
  - the window rule optional: if one exists with a position and size they are
    recorded in startup-geometry.json at apply time and re-applied on launch;
    without one, KWin places the window and nothing is recorded;
  - --record-geometry to save the rule's current values later;
  - its own backup folder (startup-repair-backup-r2), refusal while an r1
    backup is present, and re-installation after an undo (the undone backup is
    set aside with a timestamp).

FILES
  installer_body.py   the installer (embedded in the Bash deliverable)
  session_start.py    the session launcher (embedded by the builder)
  build_installer.py  writes deliverables/vboard-startup-repair-r2.sh
  test_installer.py   offline tests with stand-ins for kreadconfig6/kwriteconfig6
