Vboard accessibility — one-command installer (vboard-install-all.sh)

WHAT IT IS
A thin orchestrator. It never writes a program file itself: it works out which
of the eleven installers in deliverables/ are still pending, from the marker
files each one leaves behind, runs each pending installer's own read-only check
and then its install mode, in the reviewed order, and stops at the first
refusal, printing that installer's message. --undo-all does the reverse, using
the installed copies of the wide-Shift and Local Vault installers so the
matching revision is always the one that uninstalls.

MODES
  --check        dry run: list installed/pending steps, run the next step's check
  --status       the listing only
  --apply        install every pending step in order
  --undo-all     undo every installed step in reverse order
  --no-optional  skip distribution profiles, modifier locks and Linux prediction

MARKERS (how "installed" is decided)
  wide Shift          ~/.local/share/vboard-wide-shift/vboard-wide-shift.sh
  Local Vault         ~/.local/share/vboard-local-vault/launcher.py
  hour sessions       integration.py has the hour-session hash (unchanged by later steps)
  four-hour sessions  README-session-4h.txt
  toolbar             accessibility_toolbar.py
  distro profiles     command_profiles.py
  completion          prediction_upgrade.py
  next-word           next_word_prediction.py
  modifier locks      modifier_lock.py
  Linux prediction    linux_prediction.py
  startup repair      startup-repair-backup-r2/manifest.json with state "applied"
Each installer's --undo removes its marker, so a partly undone machine is
reported correctly and --apply resumes from the right place.

BUILD AND TEST
  python3 work/install-all/build_installer.py      (embeds the hour-session hash)
  python3 -B work/install-all/test_install_all.py  (stub installers, no Vboard needed)
