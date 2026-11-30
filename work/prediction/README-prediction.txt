Vboard prediction upgrade — revision 1, 10 October 2026

WHAT CHANGES
English word completion now ranks common words using a bundled frequency list
of 28,476 words/terms, with your existing Hunspell dictionary as a fallback for
additional words. Suggestions begin after one letter. The original algorithm
considered only an early alphabetical slice and then favoured shorter words.
The new list can offer common inflections and contractions absent from a plain
Hunspell root-word list. A few homelab terms such as proxmox and vaultwarden
are included. Single initial capitals now produce normal title-case suggestions;
Caps Lock and multiple uppercase letters still offer uppercase completions.

Click a predicted word to complete it and insert ONE ordinary space. This also
works when you have already typed that entire word. The current prediction is
then cleared, so another click cannot repeat the word. Gesture alternatives
also add one space when clicked, and their pending gesture separator is cleared
so the following gesture does not add a second space.

Example: type th, then click the -> the followed by a space.
Example: type comp -> company / companies / complete / completely / computer.
The original five prediction buttons remain in the same place. Prediction must
be enabled in Menu > Options. The update does not turn it on if you disabled it.

The space is literal. If you want punctuation immediately after the chosen word,
press Backspace once to remove that space, then your punctuation key. Punctuation
is not automatically rearranged. Normal typed-prefix completion only adds the
missing suffix; it does not backspace over your typed word or silently autocorrect
spelling. Existing gesture-word replacement still follows Vboard's normal path.

This is improved English word completion, not sentence-aware next-word AI.
It does not learn from or save your typing. Everything runs locally from the
bundled data and existing dictionary; no new package, account, API, network
connection or background server is required. The static corpus ranking may not
always match your intended word. Data provenance/license: PREDICTION-DATA-NOTICE.txt.

PW privacy mode remains in place, with an additional check rejecting prediction
clicks while that mode is active. No password data or vault/session code is
changed. Other applications' password fields still depend on Vboard's existing
behaviour: this add-on cannot identify every focused field on Wayland. Turn off
prediction for sensitive entry outside PW. It adds no typing history or learning.

INSTALL — in a terminal, from the repository folder; no sudo
  bash deliverables/vboard-prediction-upgrade.sh --apply
Expected last line:
  Prediction upgrade installed. Quit and reopen Vboard - Local Vault.
Then Menu > Quit Vboard, and open the same Vboard - Local Vault entry in your
application menu. Test in a normal text editor: type th, click the, and then type
next. You should get the next, with no visit to the Space key between those words.
Read-only compatibility check: use --check instead of --apply.

FILES / BACKUP
Updates this existing file:
  $HOME/.local/share/vboard-local-vault/launcher.py
Adds:
  $HOME/.local/share/vboard-local-vault/prediction_upgrade.py
  $HOME/.local/share/vboard-local-vault/prediction-english.json
  $HOME/.local/share/vboard-local-vault/PREDICTION-DATA-NOTICE.txt
  $HOME/.local/share/vboard-local-vault/README-prediction.txt
Backup of the previous launcher:
  $HOME/.local/share/vboard-local-vault/prediction-backup-r1/launcher.py
Paths are resolved from your home and printed before changes. No /usr edits,
settings-file rewrites, autostart changes, shortcut changes or vault-data edits.
Works alongside the reviewed original toolbar, optional distro Commands update,
and either reviewed vault integration (original or the 60-minute session).
The previous keyboard behaviour remains available through --undo.

UNDO — in a terminal
  bash deliverables/vboard-prediction-upgrade.sh --undo
Then Menu > Quit Vboard and reopen Vboard - Local Vault. This restores the prior
launcher and removes only this update's matching helper/data/notes files.
Undo this prediction update before reapplying/checking the earlier toolbar or
distro installers, whose compatibility checks expect the prior launcher. To
remove every add-on, undo predictions, then distro Commands, then the toolbar.
The optional vault session updater is independent of this launcher change.

If Vboard's reviewed prediction/gesture code differs, the installer stops before
changing files. Send the error text for review. A future Vboard package update
could require a compatible revision before this custom launcher can start;
--undo is independent of package-source checks and restores the previous launcher.

VALIDATION / CHANGELOG DRAFT
2026-10-10 — verify this prediction update on your own desktop.
Change: Offline frequency-ranked English completions from one letter, corrected
initial-capital display, and exactly one trailing space after suggestion clicks.
Preserve existing keyboard geometry, toolbar, command lists and PW privacy hooks.
Verify: in a text editor type th, click the, then type next; expect the next.
Check a capital initial, a fully typed suggested word, and ordinary typing.
Confirm the suggestion bar stays empty while entering your PW passphrase; use a
dummy test rather than sharing any secret. If using gestures, click an alternative
and check the next gesture has only one separator.
Undo and paths: listed above. CHANGELOG.md and its next ID were not supplied,
so the exact changelog template/ID remain pending.

Local checks cover frequency ranking, contractions, early suggestions, normal and
gesture acceptance, automatic spacing, stale/disabled/private click rejection,
source compatibility, original and hour-session privacy wrappers, native Gtk
rendering, exact key-event output, installer apply/undo, and failed-write rollback.
Native Wayland behaviour on your desktop still requires your check. No installed user
system files or real password data were accessed during those local tests.

Technical source references:
https://github.com/archisman-panigrahi/vboard/blob/master/vboard/suggestions.py
https://github.com/archisman-panigrahi/vboard/blob/master/vboard/gesture.py
https://github.com/rspeer/wordfreq
The installed source is checked structurally using ASTs parsed on the same Python
version, avoiding cross-version AST-fingerprint mismatches.
