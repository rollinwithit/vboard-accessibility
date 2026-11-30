#!/usr/bin/env bash
# Vboard accessibility: one-command installer for the reviewed sequence. Run as your desktop user; no sudo.
# --check (dry run) | --apply | --status | --undo-all | --no-optional. Runs the installers in this folder in order.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -B - "$here" "$@" <<'VBOARD_INSTALL_ALL_PY'
SESSION60_INTEGRATION_SHA = 'db51ec511a25f598a0a21aa5b104ad9e4888a57117a070107e0efff7015bca05'
"""Run the Vboard accessibility installers in their reviewed order.

Each step is one of the existing self-contained installers in the same folder.
This script never writes a program file itself: it decides which steps are
still pending (from the marker files each installer leaves behind), runs each
pending installer's own read-only check, then its apply mode, and stops at the
first refusal with that installer's message. --undo-all reverses it.
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

DELIVERABLES = Path(sys.argv[1]).resolve()
ARGS = sys.argv[2:]
HOME = Path.home()
VAULT = HOME / '.local/share/vboard-local-vault'
WIDE = HOME / '.local/share/vboard-wide-shift/vboard-wide-shift.sh'

# name, script, check mode, apply mode, undo command (script, mode) or installed-copy path, marker, optional, note
STEPS = [
    dict(name='Wide left Shift and aligned arrows', script='vboard-wide-shift-r2.sh', check='--check',
         apply='--install', undo=('installed', WIDE, '--uninstall'), marker=WIDE, optional=False,
         note='adds the "Vboard - Wide Shift" menu entry'),
    dict(name='PW key and Local Vault', script='vboard-local-vault-r2.sh', check='--check',
         apply='--install', undo=('installed', VAULT / 'installer.sh', '--uninstall'), marker=VAULT / 'launcher.py', optional=False,
         note='adds the "Vboard - Local Vault" menu entry; the vault itself is created at the first PW click'),
    dict(name='Hour-long vault sessions', script='vboard-session-60.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-session-60.sh', '--undo'), marker=('sha256', VAULT / 'integration.py', SESSION60_INTEGRATION_SHA), optional=False,
         note='required by the four-hour update'),
    dict(name='Four-hour sessions, ticked by default', script='vboard-session-4h.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-session-4h.sh', '--undo'), marker=VAULT / 'README-session-4h.txt', optional=False,
         note=''),
    dict(name='Accessibility toolbar', script='vboard-accessibility-toolbar.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-accessibility-toolbar.sh', '--undo'), marker=VAULT / 'accessibility_toolbar.py', optional=False,
         note='shortcuts, Copy, Paste, PrintScreen, PageUp/Down, Delete, Esc, command window'),
    dict(name='Distribution command profiles', script='vboard-command-distros.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-command-distros.sh', '--undo'), marker=VAULT / 'command_profiles.py', optional=True,
         note='must come straight after the toolbar'),
    dict(name='Ranked English completion', script='vboard-prediction-upgrade.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-prediction-upgrade.sh', '--undo'), marker=VAULT / 'prediction_upgrade.py', optional=False,
         note=''),
    dict(name='English next-word suggestions', script='vboard-next-word.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-next-word.sh', '--undo'), marker=VAULT / 'next_word_prediction.py', optional=False,
         note=''),
    dict(name='Double-click modifier locks', script='vboard-modifier-lock.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-modifier-lock.sh', '--undo'), marker=VAULT / 'modifier_lock.py', optional=True,
         note='must come before Linux prediction'),
    dict(name='Linux command prediction', script='vboard-linux-prediction.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-linux-prediction.sh', '--undo'), marker=VAULT / 'linux_prediction.py', optional=True,
         note=''),
    dict(name='Desktop-session startup (autostart)', script='vboard-startup-repair-r2.sh', check='--check',
         apply='--apply', undo=('script', 'vboard-startup-repair-r2.sh', '--undo'), marker=VAULT / 'startup-repair-backup-r2/manifest.json', optional=False,
         note='KDE Plasma only; opens Local Vault after login'),
]


def installed(step):
    marker = step['marker']
    if isinstance(marker, tuple):
        _, path, expected = marker
        try:
            return hashlib.sha256(path.read_bytes()).hexdigest() == expected
        except OSError:
            return False
    if marker.name == 'manifest.json':
        try:
            return '"state": "applied"' in marker.read_text(encoding='utf-8')
        except OSError:
            return False
    return marker.exists()


def run(script, mode):
    """Run one installer, streaming its output. Returns the exit code."""
    path = script if isinstance(script, Path) else DELIVERABLES / script
    print(f'$ bash {path} {mode}', flush=True)
    result = subprocess.run(['bash', str(path), mode])
    print(flush=True)
    return result.returncode


def selected(include_optional):
    return [s for s in STEPS if include_optional or not s['optional']]


def report(include_optional):
    pending = []
    print('Vboard accessibility installers, in order:')
    for step in selected(include_optional):
        state = 'installed' if installed(step) else 'pending'
        tag = ' (optional)' if step['optional'] else ''
        print(f"  [{state:9s}] {step['name']}{tag} — {step['script']}")
        if state == 'pending':
            pending.append(step)
    skipped = [s for s in STEPS if s['optional'] and not include_optional]
    if skipped:
        print('  Skipped by --no-optional: ' + ', '.join(s['name'] for s in skipped))
    return pending


def vboard_installed():
    return Path('/usr/share/vboard/vboard/constants.py').is_file()


def preflight():
    if os.geteuid() == 0:
        raise SystemExit('Run as your desktop user, without sudo.')
    if not vboard_installed():
        raise SystemExit('Vboard is not installed at /usr/share/vboard (install the vboard package first).')
    missing = [s['script'] for s in STEPS if not (DELIVERABLES / s['script']).is_file()]
    if missing:
        raise SystemExit('Missing installer files next to this script: ' + ', '.join(missing))


def check(include_optional):
    preflight()
    pending = report(include_optional)
    if not pending:
        print('Everything is installed. Nothing to do.')
        return 0
    first = pending[0]
    print(f"\nNext step would be: {first['name']} ({first['script']} {first['apply']}). Its own read-only check:")
    code = run(first['script'], first['check'])
    later = [s['name'] for s in pending[1:]]
    if later:
        print('Then, each after the previous one succeeds: ' + '; '.join(later) + '.')
    if code:
        print('The next step is blocked by the message above. Nothing was changed.')
        return code
    print('Dry run only. Nothing was changed. Run with --apply to install the pending steps.')
    return 0


def apply(include_optional):
    preflight()
    pending = report(include_optional)
    if not pending:
        print('Everything is installed. Nothing to do.')
        return 0
    print()
    for step in pending:
        print(f"==== {step['name']}" + (f" — {step['note']}" if step['note'] else ''))
        code = run(step['script'], step['check'])
        if code:
            print(f"Stopped before changing anything in this step: the read-only check of {step['script']} failed (see its message above).")
            print('Earlier steps that succeeded stay installed; fix the cause and run this script again to continue from here.')
            return code
        code = run(step['script'], step['apply'])
        if code:
            print(f"Stopped: {step['script']} {step['apply']} reported a problem (see its message above). It restores its own files on failure.")
            print('Earlier steps stay installed; run this script again to continue once the cause is fixed.')
            return code
    print('==== All selected steps are installed.')
    print('Now quit the running Vboard with Options > Quit and open "Vboard - Local Vault" from the application menu.')
    print('First use: click PW, create a passphrase of at least 12 characters, and test with a dummy entry first')
    print('(details: bash ' + str(DELIVERABLES / 'vboard-local-vault-r2.sh') + ' --notes).')
    return 0


def undo_all():
    preflight()
    present = [s for s in STEPS if installed(s)]
    if not present:
        print('Nothing from this project is installed.')
        return 0
    print('Undoing in reverse order: ' + ', '.join(s['name'] for s in reversed(present)))
    print('Encrypted vault data and your preferences are kept; backup folders remain under ' + str(VAULT) + '.\n')
    for step in reversed(present):
        kind, target, mode = step['undo']
        print(f"==== Undo: {step['name']}")
        code = run(target if kind == 'installed' else target, mode)
        if code:
            print(f"Stopped: the undo of {step['name']} reported a problem (see its message above). Later steps are already undone.")
            return code
    print('==== Everything from this project is undone. Quit the custom keyboard and open the plain "Vboard" menu entry.')
    return 0


def main():
    flags = set(ARGS)
    include_optional = '--no-optional' not in flags
    modes = flags & {'--check', '--apply', '--undo-all', '--status', '--help'}
    unknown = flags - modes - {'--no-optional'}
    if unknown or len(modes) != 1 or '--help' in modes:
        print('Vboard accessibility: one-command installer for the reviewed sequence. No sudo.\n'
              '--check          dry run: show what is installed, what is pending, and the next step\'s own check\n'
              '--apply          install every pending step in order; stop at the first refusal\n'
              '--status         same listing as --check without running any installer\n'
              '--undo-all       undo every installed step in reverse order (keeps vault data and preferences)\n'
              '--no-optional    with --check/--apply: skip distribution profiles, modifier locks and Linux prediction\n'
              'Each step is one of the installers in this folder; this script only runs them in order.')
        return 0 if not unknown else 2
    if '--status' in modes:
        preflight()
        report(include_optional)
        return 0
    if '--check' in modes:
        return check(include_optional)
    if '--apply' in modes:
        return apply(include_optional)
    return undo_all()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('\nInterrupted. Steps already completed stay installed; run again to continue.', file=sys.stderr)
        raise SystemExit(130)
VBOARD_INSTALL_ALL_PY
