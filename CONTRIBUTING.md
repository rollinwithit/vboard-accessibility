# Contributing

Thank you for considering it. This project exists because a handful of changes made an on-screen keyboard usable for a quadriplegic who types with a mouse and bite clicker; the most valuable contributions keep that promise for more people.

## Ways to help

- **Try it on your setup and report.** Other distributions, other Vboard versions, other desktops, other input methods (head pointer, eye gaze, switch scanning, trackball). Even "the check refused with this message" is useful — the installers are built to refuse what they haven't been reviewed against, and every such report is a candidate for the next review.
- **Documentation.** If a step was unclear, say which one and what would have helped.
- **Code.** Fixes, a new reviewed Vboard version, a new add-on. Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) first: it explains how the installers are built and why installed program files need a new revision.
- **Upstream.** Some of this (the wide Shift, modifier locks, the toolbar) may be welcome in [Vboard](https://github.com/archisman-panigrahi/vboard) itself. Taking a feature upstream, with credit to everyone involved, is a success for this project, not a loss.

## Rules that outrank features

1. **Single left clicks.** Every control must work with one pointer and single left clicks: no drags, no right clicks, no required double-clicks (opt-in extras like the modifier locks are fine as long as a single click keeps its normal meaning), no physical key chords, no timing-critical gestures.
2. **Never take the keyboard away.** The plain Vboard menu entry stays untouched; every installer has a read-only check and an undo; a failure must leave a keyboard that starts. A positioning or decoration problem is a warning, never a reason not to start.
3. **No surprises on the user's machine.** Installers print every path before writing, never use sudo, never touch `/usr`, never download, never run anything they discover, and refuse anything they weren't reviewed against instead of patching it.
4. **Nothing types or submits on the user's behalf** except the single key or chord they clicked.
5. **Privacy by default.** No learning from typing, no history, no telemetry. Suggestions stay off while a password is entered in the vault.

A pull request that improves something at the expense of one of these will be asked to change.

## Before you open a pull request

- Rebuild the installers in order and regenerate the manifest (`docs/DEVELOPMENT.md` lists the commands); `bash tools/check-project.sh` and `bash tools/test-project.sh` must pass. CI runs both.
- Test on a real desktop: `--check`, apply, use the keyboard, undo, apply again. Say what you tested, on which distribution, Vboard version and desktop. Offscreen tests can't see a compositor or a real input device.
- Keep one change per pull request, and explain why, not just what. If a change affects users, add a line to `CHANGELOG.md` under *Unreleased* and update the relevant notes and docs.
- Don't include anything personal from your machine: hostnames, home paths, vault files, clipboard contents, screenshots with real passwords or names.

## Reporting a bug

Use the bug template. Include your distribution and desktop, the Vboard version (`pacman -Q vboard` or equivalent), the exact command and its complete output, and `bash deliverables/vboard-install-all.sh --status`. For anything that could expose a password, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Licence of contributions

By contributing you agree that your contribution is licensed under the project's licence, the GNU General Public License v3.0 or later, and that you have the right to contribute it. Data contributions must come with their source and licence (see `licenses/NOTICE.md` for how the existing data is credited).

## Conduct

Be patient and precise with each other. Many people here type slowly; a clear question answered once is worth more than a fast thread. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
