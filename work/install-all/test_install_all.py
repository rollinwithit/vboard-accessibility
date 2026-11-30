"""Tests for the one-command installer, with stub installers in a temporary folder.

The stubs record every call, create the same marker files the real installers
leave behind, and can be told to fail. No real installer or Vboard file is used.
"""
import contextlib
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'deliverables/vboard-install-all.sh'
MARKER = 'VBOARD_INSTALL_ALL_PY'

STUB = r'''#!/usr/bin/env bash
# stub installer for tests: $0 <mode>
name=$(basename "$0"); mode=$1; log="__LOG__"; home="__HOME__"
case "$name" in installer.sh) name=vboard-local-vault-r2.sh;; vboard-wide-shift.sh) name=vboard-wide-shift-r2.sh;; esac
echo "$name $mode" >> "$log"
if [ -f "__FAILDIR__/$name.$mode" ]; then echo "stub $name: refusing $mode" >&2; exit 1; fi
case "$name:$mode" in
  *:--check) echo "stub $name: compatible";;
  vboard-wide-shift-r2.sh:--install) mkdir -p "$home/.local/share/vboard-wide-shift"; cp "$0" "$home/.local/share/vboard-wide-shift/vboard-wide-shift.sh";;
  vboard-wide-shift-r2.sh:--uninstall) rm -f "$home/.local/share/vboard-wide-shift/vboard-wide-shift.sh";;
  vboard-local-vault-r2.sh:--install) mkdir -p "$home/.local/share/vboard-local-vault"; : > "$home/.local/share/vboard-local-vault/launcher.py"; cp "$0" "$home/.local/share/vboard-local-vault/installer.sh"; cp "__INTEGRATION_ORIGINAL__" "$home/.local/share/vboard-local-vault/integration.py";;
  vboard-local-vault-r2.sh:--uninstall) rm -f "$home/.local/share/vboard-local-vault/launcher.py" "$home/.local/share/vboard-local-vault/installer.sh" "$home/.local/share/vboard-local-vault/integration.py";;
  vboard-session-60.sh:--apply) cp "__INTEGRATION_60__" "$home/.local/share/vboard-local-vault/integration.py";;
  vboard-session-60.sh:--undo) cp "__INTEGRATION_ORIGINAL__" "$home/.local/share/vboard-local-vault/integration.py";;
  vboard-session-4h.sh:--apply) : > "$home/.local/share/vboard-local-vault/README-session-4h.txt";;
  vboard-session-4h.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/README-session-4h.txt";;
  vboard-accessibility-toolbar.sh:--apply) : > "$home/.local/share/vboard-local-vault/accessibility_toolbar.py";;
  vboard-accessibility-toolbar.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/accessibility_toolbar.py";;
  vboard-command-distros.sh:--apply) : > "$home/.local/share/vboard-local-vault/command_profiles.py";;
  vboard-command-distros.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/command_profiles.py";;
  vboard-prediction-upgrade.sh:--apply) : > "$home/.local/share/vboard-local-vault/prediction_upgrade.py";;
  vboard-prediction-upgrade.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/prediction_upgrade.py";;
  vboard-next-word.sh:--apply) : > "$home/.local/share/vboard-local-vault/next_word_prediction.py";;
  vboard-next-word.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/next_word_prediction.py";;
  vboard-modifier-lock.sh:--apply) : > "$home/.local/share/vboard-local-vault/modifier_lock.py";;
  vboard-modifier-lock.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/modifier_lock.py";;
  vboard-linux-prediction.sh:--apply) : > "$home/.local/share/vboard-local-vault/linux_prediction.py";;
  vboard-linux-prediction.sh:--undo) rm -f "$home/.local/share/vboard-local-vault/linux_prediction.py";;
  vboard-startup-repair-r2.sh:--apply) mkdir -p "$home/.local/share/vboard-local-vault/startup-repair-backup-r2"; echo '{"state": "applied"}' > "$home/.local/share/vboard-local-vault/startup-repair-backup-r2/manifest.json";;
  vboard-startup-repair-r2.sh:--undo) echo '{"state": "undone"}' > "$home/.local/share/vboard-local-vault/startup-repair-backup-r2/manifest.json";;
  *) echo "stub $name: unexpected mode $mode" >&2; exit 2;;
esac
echo "stub $name: $mode done"
'''

ORDER = ['vboard-wide-shift-r2.sh', 'vboard-local-vault-r2.sh', 'vboard-session-60.sh', 'vboard-session-4h.sh',
         'vboard-accessibility-toolbar.sh', 'vboard-command-distros.sh', 'vboard-prediction-upgrade.sh',
         'vboard-next-word.sh', 'vboard-modifier-lock.sh', 'vboard-linux-prediction.sh', 'vboard-startup-repair-r2.sh']
OPTIONAL = {'vboard-command-distros.sh', 'vboard-modifier-lock.sh', 'vboard-linux-prediction.sh'}
APPLY_MODE = {'vboard-wide-shift-r2.sh': '--install', 'vboard-local-vault-r2.sh': '--install'}


def payload():
    text = SCRIPT.read_text(encoding='utf-8')
    return text.split("<<'" + MARKER + "'\n", 1)[1].rsplit('\n' + MARKER, 1)[0]


class InstallAllTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.home = base / 'home'
        self.home.mkdir()
        self.deliverables = base / 'deliverables'
        self.deliverables.mkdir()
        self.faildir = base / 'fail'
        self.faildir.mkdir()
        self.log = base / 'calls.log'
        self.log.touch()
        stub = (STUB.replace('__LOG__', str(self.log)).replace('__HOME__', str(self.home))
                .replace('__FAILDIR__', str(self.faildir))
                .replace('__INTEGRATION_ORIGINAL__', str(ROOT / 'work/local-vault/integration.py'))
                .replace('__INTEGRATION_60__', str(ROOT / 'work/session-60/integration.py')))
        for name in ORDER:
            path = self.deliverables / name
            path.write_text(stub)
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
        self.home_patch = patch.object(Path, 'home', return_value=self.home)
        self.home_patch.start()
        self.euid_patch = patch.object(os, 'geteuid', return_value=1000)
        self.euid_patch.start()

    def tearDown(self):
        self.euid_patch.stop()
        self.home_patch.stop()
        self.temp.cleanup()

    def run_script(self, *args):
        ns = {'__name__': 'install_all_test'}
        with patch.object(sys, 'argv', ['installer', str(self.deliverables), *args]):
            exec(compile(payload(), 'install-all', 'exec'), ns)
        ns['vboard_installed'] = lambda: True
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = ns['main']()
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def calls(self):
        return [line.split() for line in self.log.read_text().splitlines()]

    def test_dry_run_runs_only_the_first_check(self):
        code, out = self.run_script('--check')
        self.assertEqual(code, 0)
        self.assertIn('Dry run only', out)
        self.assertEqual(self.calls(), [['vboard-wide-shift-r2.sh', '--check']])

    def test_apply_runs_every_step_in_order_then_is_idempotent(self):
        code, out = self.run_script('--apply')
        self.assertEqual(code, 0, out)
        expected = []
        for name in ORDER:
            expected += [[name, '--check'], [name, APPLY_MODE.get(name, '--apply')]]
        self.assertEqual(self.calls(), expected)
        self.assertIn('All selected steps are installed', out)
        self.log.write_text('')
        code, out = self.run_script('--apply')
        self.assertEqual(code, 0)
        self.assertIn('Nothing to do', out)
        self.assertEqual(self.calls(), [])
        code, out = self.run_script('--status')
        self.assertEqual(out.count('[installed]'), len(ORDER))

    def test_stops_at_first_refusal_and_resumes(self):
        (self.faildir / 'vboard-accessibility-toolbar.sh.--check').touch()
        code, out = self.run_script('--apply')
        self.assertEqual(code, 1)
        self.assertIn('Stopped before changing anything in this step', out)
        installed = [n for n in ORDER if n in {c[0] for c in self.calls() if c[1] != '--check'}]
        self.assertEqual(installed, ORDER[:4])
        self.assertFalse((self.home / '.local/share/vboard-local-vault/accessibility_toolbar.py').exists())
        (self.faildir / 'vboard-accessibility-toolbar.sh.--check').unlink()
        self.log.write_text('')
        code, out = self.run_script('--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls()[0], ['vboard-accessibility-toolbar.sh', '--check'])
        self.assertEqual({c[0] for c in self.calls()}, set(ORDER[4:]))

    def test_failed_apply_mode_stops_too(self):
        (self.faildir / 'vboard-next-word.sh.--apply').touch()
        code, out = self.run_script('--apply')
        self.assertEqual(code, 1)
        self.assertIn('reported a problem', out)
        self.assertFalse((self.home / '.local/share/vboard-local-vault/modifier_lock.py').exists())

    def test_no_optional_skips_the_three_optional_steps(self):
        code, out = self.run_script('--apply', '--no-optional')
        self.assertEqual(code, 0, out)
        self.assertIn('Skipped by --no-optional', out)
        self.assertTrue({c[0] for c in self.calls()}.isdisjoint(OPTIONAL))
        self.assertEqual(len({c[0] for c in self.calls()}), len(ORDER) - len(OPTIONAL))

    def test_undo_all_reverses_and_uses_installed_copies(self):
        self.run_script('--apply')
        self.log.write_text('')
        code, out = self.run_script('--undo-all')
        self.assertEqual(code, 0, out)
        names = [c[0] for c in self.calls()]
        self.assertEqual(names, list(reversed(ORDER)))
        modes = [c[1] for c in self.calls()]
        self.assertEqual(modes[-2:], ['--uninstall', '--uninstall'])
        self.assertIn('Everything from this project is undone', out)
        code, out = self.run_script('--status')
        self.assertEqual(out.count('[pending  ]'), len(ORDER))
        self.assertEqual(out.count('[installed]'), 0)

    def test_missing_installer_is_refused_before_anything_runs(self):
        (self.deliverables / 'vboard-next-word.sh').unlink()
        code, out = self.run_script('--apply')
        self.assertEqual(code, 'Missing installer files next to this script: vboard-next-word.sh')
        self.assertEqual(self.calls(), [])

    def test_help_and_unknown_flags(self):
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn('--undo-all', out)
        code, out = self.run_script('--bogus')
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
