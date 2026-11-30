Vboard next-word prediction — revision 1, 10 October 2026

WHAT IT DOES
After choosing a predicted word, the same five buttons offer likely next words.
Click again to insert a whole next word and one space, then see fresh choices.
An ordinary Space after typing a word also enables next-word suggestions.
If you start typing instead, the buttons return to completions for that prefix,
with relevant words from the current phrase ranked alongside common words.
Example: type I would, click would, then click like, then to.
Result: I would like to followed by one space, ready for the next word.

The model uses patterns in one or two completed words. It is a small statistical
English model, not a large language model or a full smartphone prediction engine.
Guesses can be wrong and may be influenced by the example corpus. For an unknown
context there may be fewer choices or none; type the next word normally.
No extra window, button row, account, downloaded package or background server.
The existing automatic trailing space and prefix completion remain enabled.
Punctuation behaviour is unchanged: Backspace removes the trailing space before
you enter punctuation. This update does not automatically rewrite punctuation.

PRIVACY AND CONTEXT
Only the last two completed words are held in RAM alongside Vboard's existing
current-word prefix. There is no learning, typing history, clipboard access,
network connection or new settings file. The model is fixed, bundled data.
Context is cleared on PW privacy mode, prediction off, hiding the keyboard,
layout changes, Caps Lock toggle, navigation/editing shortcuts, punctuation,
Enter, Tab, Escape, and Backspace across a word boundary. It also expires after
five minutes without Vboard text input (checked on use and by a 30-second timer).
Editing letters within the current word retains the preceding context.

This is based on words entered through Vboard, not text read from an application.
Wayland application/cursor changes cannot all be observed by this add-on, so
switching fields with the mouse may leave previous context visible temporarily.
Turning prediction off and back on in Options clears it immediately. Outside
the dedicated PW window, Vboard cannot reliably identify every password field;
use its prediction-off option for sensitive entry. No secret should be used for
testing or shared here. Continuous unselected gesture sequences do not supply
every preceding word; selecting a gesture alternative does seed the next word.

INSTALL — in a terminal, from the repository folder; no sudo
  bash deliverables/vboard-next-word.sh --apply
Requires the reviewed working prediction upgrade and toolbar already installed.
Expected final line:
  Next-word prediction installed. Quit and reopen Vboard - Local Vault.
Then choose Menu > Quit Vboard and reopen the same Vboard - Local Vault app.
Test the I would / like / to example in a normal text editor. Prediction must be
enabled in Menu > Options. This update respects your existing on/off choice.
Read-only compatibility check: use --check. These notes: use --notes.

FILES / BACKUP / RISK
Updates:
  $HOME/.local/share/vboard-local-vault/launcher.py
Adds:
  $HOME/.local/share/vboard-local-vault/next_word_prediction.py
  $HOME/.local/share/vboard-local-vault/next-word-english.json
  $HOME/.local/share/vboard-local-vault/NEXT-WORD-DATA-NOTICE.txt
  $HOME/.local/share/vboard-local-vault/NEXT-WORD-AUTHORS.txt
  $HOME/.local/share/vboard-local-vault/README-next-word.txt
Previous launcher backup:
  $HOME/.local/share/vboard-local-vault/next-word-backup-r1/launcher.py
The installer resolves your home and prints all paths before changing them.
It changes no /usr files and needs no sudo. Password files, the 12-character
unlock policy, optional session settings, keyboard geometry, toolbar controls,
custom shortcuts and distro command lists are preserved.

Different source or custom files are refused before changes. A future Vboard
package change could prevent the custom launcher starting; --undo restores
the previous launcher independently of package compatibility checks.

UNDO — in a terminal; no sudo
  bash deliverables/vboard-next-word.sh --undo
Quit and reopen Vboard - Local Vault. This returns to the previous improved
word completion plus automatic spaces. It removes only matching files added
by this update, and retains the previous prediction upgrade and its backup.
Undo this add-on before reapplying/checking/undoing older prediction, distro or
toolbar installers, which expect their own launcher. Full removal order:
next-word, prediction upgrade, distro Commands, toolbar. Vault-session updates
are independent of this launcher change.

DATA
The compact model contains 16,465 one-word contexts and 60,000 two-word contexts,
built from 1,051,336 unique sentence segments in a deterministic sample of the
Tatoeba English corpus. Model and source credits are in NEXT-WORD-DATA-NOTICE.txt
and NEXT-WORD-AUTHORS.txt; the original frequency-list notice remains installed.

VALIDATION / CHANGELOG DRAFT
2026-10-10 — verify this next-word add-on on your own desktop.
The preceding prediction improvement is reported working by the user.
Change: local English next-word predictions from a two-word context; chained
single-click insertion with one trailing space; context reset/privacy handling.
Verify: type I would, click would, like, to; expect I would like to with one
separator between each word. Type another prefix to return to completions.
Check navigation, Backspace, prediction off/on, and that PW blanks the bar.
Undo and full paths are above. CHANGELOG.md and its next ID/template were not
provided; no ID or applied status has been invented.

Local validation covers chained and manual typing, exact emitted keys/spaces,
prefix completion, gesture alternatives, context resets, both vault privacy
wrappers, idle expiry, failed key emission, native Gtk interface, installer
apply/check/reapply/undo and failed-write rollback. Your native Wayland input
still needs your verification after installation.
