# Features in detail

Each section says what the add-on does, how to use it with a single pointer, and where its notes are. The notes are installed beside the program files (`~/.local/share/vboard-local-vault/README-*.txt`) and most installers print them with `--notes`.

Design rules shared by everything here: single left clicks only (no drags, no right clicks, no chords on a physical keyboard), every action reversible, nothing that can take the working keyboard away without a mouse-only way back, no network, no learning from your typing, no sudo.

## Wide left Shift and aligned arrows

`vboard-wide-shift-r2.sh` — a separate menu entry, **Vboard - Wide Shift**, that runs the installed Vboard with the left Shift doubled from two to four units. Z to right Shift move one key to the right, so Up lands directly above Down at column 26 and the keyboard stays 30 units wide. The change happens in the launched process only; the package's layout files are untouched. Vboard keeps using and saving its usual `~/.config/vboard/settings.conf`.

## Local Vault (the PW key)

`vboard-local-vault-r2.sh` — a separate menu entry, **Vboard - Local Vault**, with a **PW** key in the empty slot above Right. PW opens a small password helper:

- **Unlock** with a passphrase of at least twelve characters. While the helper is open, Vboard's word suggestions and gesture typing are paused so nothing you type into it is predicted or logged.
- **Click a name** to copy that entry's password. The helper locks and hides; the clipboard carries the password for **two minutes** and is then cleared, with the MIME hints that ask KDE's and CopyQ's clipboard histories not to record it. Click the destination and paste with Vboard's Ctrl then V. Nothing is typed or submitted for you.
- **Manage** adds, edits and deletes entries and changes the passphrase. Names are encrypted too. An empty password field while editing keeps the existing value.
- The unlocked helper locks after five minutes without a click or keystroke in its window.

Storage: `~/.local/share/vboard-local-vault/data/vault.json`, AES-256-GCM with a key derived by scrypt (n=131072, r=8, p=1) from your passphrase; every save keeps the previous encrypted file as `vault.previous.json`, and **Recover previous saved version** on the unlock screen restores it after authenticating. The data folder is mode 700, the files mode 600. Copy that folder to your usual backup location — the one rolling backup is not protection against disk loss, and nothing can recover a forgotten passphrase.

What it is not: an audited password manager, protection against malware running as you, or a browser integration. [SECURITY.md](../SECURITY.md) has the threat model. The full notes: `bash deliverables/vboard-local-vault-r2.sh --notes`.

## Unlock sessions: one hour, then four hours ticked by default

`vboard-session-60.sh` adds **Keep unlocked for 60 minutes** to the unlock screen; `vboard-session-4h.sh` changes it to four hours and ticks it by default (untick for a single copy). During a session, clicking a password copies it and hides the helper, and PW reopens the list without the passphrase. The session is a fixed maximum from the moment of unlocking — copying or editing does not extend it — with a countdown at the bottom of the window. **Lock now**, the close button, or quitting Vboard ends it early and clears this helper's copied password; restarting never resumes a session. Each copy still expires after two minutes. The timer uses `CLOCK_BOOTTIME`, so time spent suspended counts.

Anyone who can use your logged-in desktop during a session can open PW and copy saved passwords. The helper does not watch the screen locker; use **Lock now** before leaving the computer.

## Accessibility toolbar

`vboard-accessibility-toolbar.sh` — a header row above the keys: **Esc | Custom 1 | Custom 2 | Copy | Paste | PrtSc | PgUp | PgDn | Delete | Commands | Menu**. Appearance, opacity, Options, Hide and Quit live under Menu.

- **Custom 1 / Custom 2**: click an unconfigured one, or Menu > Configure custom buttons; name it (up to 16 characters), tick Ctrl/Alt/Shift/Super and choose the key — F1–F12, navigation keys or ordinary keys. One chord each, sent with exactly its configured modifiers.
- **Copy / Paste** send Ctrl+C / Ctrl+V. Menu > Terminal Copy/Paste switches them to Ctrl+Shift+C / Ctrl+Shift+V (the header shows Copy T / Paste T). It is a saved manual setting, not detection of the active application.
- **PrtSc** sends PrintScreen and follows your desktop's screenshot binding. **PgUp**, **PgDn** and **Delete** send that key once per click.
- **Commands** opens a tall, narrow, searchable, editable list of shell commands. One click copies the command without a newline; nothing is run or pasted for you — click your terminal, paste, read, press Enter. Entries with UPPERCASE placeholders need those filled in.

Settings live in `~/.config/vboard/accessibility/` and survive undo.

## Distribution command profiles *(optional)*

`vboard-command-distros.sh` — the Commands window gets a **Target distribution** dropdown: Arch / CachyOS, Ubuntu / Linux Mint, Debian, Fedora, RHEL / Rocky / AlmaLinux, openSUSE Leap, openSUSE Tumbleweed, Alpine Linux. Each has its own editable list using that distribution's package manager (Alpine with OpenRC service recipes); general file, network, SSH and Git recipes stay available in all. Your existing list becomes the Arch/CachyOS profile the first time the new window opens. A second dropdown lists the executables found on this computer's PATH ("Installed on *hostname* (local)"). Selecting a profile changes only which saved recipes are shown; it never touches any machine. Lists are saved in `~/.config/vboard/accessibility/command-profiles.json`; the previous `commands.json` is left as it was.

## Ranked English completion

`vboard-prediction-upgrade.sh` — completions are ranked by a bundled frequency list of 28,476 English words and terms (derived from wordfreq, see the notice), with your Hunspell dictionary as a fallback. Suggestions start after one letter; common inflections and contractions appear; an initial capital gives title case, Caps Lock gives upper case. Clicking a suggestion completes the word and inserts **one space** — press Backspace once if punctuation should follow. Nothing is learned or saved; the data is static.

## Next-word suggestions

`vboard-next-word.sh` — after you pick a word (or type one and a space), the five suggestion buttons offer likely next words, from a small statistical model of one- and two-word contexts (16,465 and 60,000 of them, derived from Tatoeba sentences). Type *I would*, click *would*, then *like*, then *to*. Only the last two completed words are held in memory; the context clears on PW privacy mode, prediction off, hiding, layout changes, Enter, Tab, Escape, punctuation and after five minutes without input. It is a small model, not an assistant: it can guess wrong, and for an unknown context it may offer nothing.

## Modifier locks *(optional)*

`vboard-modifier-lock.sh` — **two quick clicks** on Shift, Ctrl or Alt (either side) lock it, with a gold highlight and a LOCK label; **one click** releases it. The lock is a real held modifier, including for mouse clicks in other applications: open a folder, double-click Ctrl on Vboard, click several files, click Ctrl once. Several can be held together. Esc releases every lock and sends Esc; opening Menu, Commands, Options or PW, changing layout, hiding or quitting also release them. Ctrl/Alt locks pause word predictions; Shift locks capitalise them. Locks are never saved across restarts. The double-click interval is 600 ms or your desktop's, whichever is longer.

## Linux command prediction *(optional)*

`vboard-linux-prediction.sh` — 232 command names, 91 command contexts and 542 next-token choices join the suggestions, plus the names of executables on your PATH (read once at start, never run). Type *su*, click *sudo*, *pacman*, *-Syu*: you get `sudo pacman -Syu ` with one space and no Enter. Grammar covers pacman, paru, yay, apt and friends, dpkg, dnf, dnf5, yum, rpm, zypper, apk, flatpak, snap, and common git, systemctl, journalctl, ip, nmcli, docker and podman sequences; sudo and doas offer command names. Command spelling is case-sensitive. After Enter or Esc, English prediction resumes.

## Startup repair (KDE Plasma)

`vboard-startup-repair-r2.sh` — makes Local Vault open by itself after login. It installs a session launcher that waits up to 60 seconds for Plasma and a writable `/dev/uinput`, stops the Vboard package from resetting its window rule to the top-left corner on every launch, re-applies the position and size from your Vboard window rule if you have one, and then starts Local Vault; a desktop autostart entry and menu entries that point at it (including an alias for Vboard's own application ID); and an empty KWin **InputMethod** setting, so the keyboard runs as a normal application rather than as the compositor's virtual keyboard. `--status` verifies the installed files and shows the saved geometry and the last launcher log lines; `--record-geometry` saves the rule's current position and size after you change it in System Settings; `--undo` restores the previous launchers and the InputMethod setting at the next login.
