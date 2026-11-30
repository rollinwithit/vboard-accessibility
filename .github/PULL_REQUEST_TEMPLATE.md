## What and why

<!-- One change per pull request. Say what problem it solves for a pointer user. -->

## How it was tested

- [ ] `bash tools/check-project.sh` and `bash tools/test-project.sh` pass (manifest regenerated with `bash tools/update-manifest.sh`)
- [ ] Installers rebuilt in dependency order; `git diff --stat deliverables/` shows only the expected files
- [ ] Tested on a real desktop: `--check`, apply, use the keyboard, undo, apply again

Distribution / desktop / Vboard version used for the desktop test:

## Checklist

- [ ] Works with single left clicks; nothing requires a drag, right click, double-click or physical key
- [ ] Has a read-only check and an undo; a failure cannot leave the user without a keyboard
- [ ] No sudo, no network, nothing outside the user's home, nothing typed or submitted automatically
- [ ] Notes and docs updated; a line added under *Unreleased* in `CHANGELOG.md`
- [ ] Nothing personal from my machine (hostnames, home paths, vault files, screenshots with real data)
