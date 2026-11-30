"""Tests for the startup repair r2 installer, with stand-ins for KDE's config tools.

kreadconfig6/kwriteconfig6 are replaced by a small INI stub on PATH, the Vboard
source check is replaced by a no-op (it is exercised by the other installers'
tests against the reviewed source), and a stub app.py stands in for the package.
"""
import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'deliverables/vboard-startup-repair-r2.sh'
MARKER = 'PY_VBOARD_REPAIR'

KCONFIG_STUB = r'''#!/usr/bin/env python3
import sys
from pathlib import Path
opts = {"--file": None, "--group": None, "--key": None, "--default": None}; delete = False; rest = []
argv = sys.argv[1:]; i = 0
while i < len(argv):
    if argv[i] in opts: opts[argv[i]] = argv[i + 1]; i += 2
    elif argv[i] == "--delete": delete = True; i += 1
    else: rest.append(argv[i]); i += 1
path = Path(opts["--file"]); groups = {}; order = []; current = None
if path.is_file():
    for line in path.read_text().splitlines():
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]; groups.setdefault(current, {}); order.append(current) if current not in order else None
        elif "=" in line and current is not None:
            k, v = line.split("=", 1); groups[current][k] = v
g, k = opts["--group"], opts["--key"]
if Path(sys.argv[0]).name == "kreadconfig6":
    print(groups.get(g, {}).get(k, opts["--default"] or "")); sys.exit(0)
if delete: groups.get(g, {}).pop(k, None)
else:
    if g not in groups: groups[g] = {}; order.append(g)
    groups[g][k] = rest[0] if rest else ""
path.write_text("".join(f"[{grp}]\n" + "".join(f"{kk}={vv}\n" for kk, vv in groups[grp].items()) + "\n" for grp in order))
'''


def payload():
    text = SCRIPT.read_text(encoding='utf-8')
    return text.split("<<'" + MARKER + "'\n", 1)[1].rsplit(MARKER, 1)[0]


class StartupRepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.home = base / 'home'
        (self.home / '.config/autostart').mkdir(parents=True)
        (self.home / '.local/share/applications').mkdir(parents=True)
        self.vault = self.home / '.local/share/vboard-local-vault'
        self.vault.mkdir()
        for name in ('launcher.py', 'compatibility.py', 'installer.sh'):
            (self.vault / name).write_text('# stand-in\n')
        (self.home / '.local/share/applications/vboard-local-vault.desktop').write_text(
            '[Desktop Entry]\nExec=/usr/bin/bash "x/installer.sh" --run\n')
        (self.home / '.config/kwinrc').write_text('[Wayland]\nInputMethod=\n\n')
        self.write_rule('100,200', '900,300')
        self.app = base / 'app.py'
        self.app.write_text('def install_kwin_rule_if_needed():\n    pass\n\ndef main():\n    install_kwin_rule_if_needed()\n')
        bindir = base / 'bin'
        bindir.mkdir()
        for name in ('kreadconfig6', 'kwriteconfig6'):
            tool = bindir / name
            tool.write_text(KCONFIG_STUB)
            tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
        (bindir / 'busctl').write_text('#!/usr/bin/env bash\nexit 0\n')
        (bindir / 'systemctl').write_text('#!/usr/bin/env bash\nexit 0\n')
        for name in ('busctl', 'systemctl'):
            (bindir / name).chmod(0o755)
        self.env = patch.dict(os.environ, {'PATH': str(bindir) + os.pathsep + os.environ.get('PATH', ''),
                                           'XDG_CONFIG_HOME': str(self.home / '.config'),
                                           'XDG_DATA_HOME': str(self.home / '.local/share')})
        self.env.start()
        self.home_patch = patch.object(Path, 'home', return_value=self.home)
        self.home_patch.start()
        self.euid = patch.object(os, 'geteuid', return_value=1000)
        self.euid.start()

    def tearDown(self):
        self.euid.stop()
        self.home_patch.stop()
        self.env.stop()
        self.temp.cleanup()

    def write_rule(self, position, size):
        (self.home / '.config/kwinrulesrc').write_text(
            '[General]\nOrder=vboard\n\n[vboard]\nwmclass=io.github.archisman-panigrahi.vboard\n'
            f'position={position}\npositionrule=3\nsize={size}\nsizerule=3\n\n')

    def run_mode(self, mode):
        ns = {'__name__': 'startup_repair_test'}
        out = io.StringIO()
        with patch.object(sys, 'argv', ['installer', mode]), contextlib.redirect_stdout(out):
            exec(compile(payload(), 'startup-repair', 'exec'), ns)
            ns['PACKAGE_APP'] = self.app
            ns['check_vboard'] = lambda: None
            try:
                ns['main']()
                code = 0
            except (OSError, ValueError) as exc:
                out.write('ERROR: ' + str(exc))
                code = 1
        return code, out.getvalue()

    def manifest(self):
        return json.loads((self.vault / 'startup-repair-backup-r2/manifest.json').read_text())

    def test_check_apply_status_record_undo_with_rule(self):
        code, out = self.run_mode('--check')
        self.assertEqual(code, 0, out)
        self.assertIn('window rule: position 100,200, size 900,300', out)
        self.assertFalse((self.vault / 'session_start.py').exists())
        code, out = self.run_mode('--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.manifest()['state'], 'applied')
        self.assertEqual(self.manifest()['geometry']['position'], '100,200')
        geometry = json.loads((self.vault / 'startup-geometry.json').read_text())
        self.assertEqual(geometry['geometry']['size'], '900,300')
        self.assertIn('session_start.py', (self.home / '.local/share/applications/vboard-local-vault.desktop').read_text())
        self.assertIn('OnlyShowIn=KDE;', (self.home / '.config/autostart/vboard-local-vault.desktop').read_text())
        self.assertIn('NoDisplay=true', (self.home / '.local/share/applications/io.github.archisman-panigrahi.vboard.desktop').read_text())
        code, out = self.run_mode('--status')
        self.assertEqual(out.count('Verified'), 5, out)
        self.assertIn('Repair state: applied (r2)', out)
        code, out = self.run_mode('--check')
        self.assertEqual(code, 1)
        self.assertIn('the repair is installed', out)
        self.write_rule('40,50', '1200,400')
        code, out = self.run_mode('--record-geometry')
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads((self.vault / 'startup-geometry.json').read_text())['geometry']['position'], '40,50')
        code, out = self.run_mode('--status')
        self.assertEqual(out.count('Verified'), 5, out)
        code, out = self.run_mode('--undo')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.manifest()['state'], 'undone')
        for name in ('session_start.py', 'startup-geometry.json'):
            self.assertFalse((self.vault / name).exists(), name)
        self.assertFalse((self.home / '.config/autostart/vboard-local-vault.desktop').exists())
        self.assertIn('installer.sh', (self.home / '.local/share/applications/vboard-local-vault.desktop').read_text())
        self.assertIn('position=100,200', (self.home / '.config/kwinrulesrc').read_text())

    def test_reapply_after_undo_sets_the_old_backup_aside(self):
        self.run_mode('--apply')
        self.run_mode('--undo')
        code, out = self.run_mode('--check')
        self.assertEqual(code, 0, out)
        self.assertIn('set aside', out)
        code, out = self.run_mode('--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.manifest()['state'], 'applied')
        aside = [p for p in self.vault.iterdir() if p.name.startswith('startup-repair-backup-r2.undone-')]
        self.assertEqual(len(aside), 1)

    def test_without_a_window_rule(self):
        (self.home / '.config/kwinrulesrc').write_text('')
        code, out = self.run_mode('--check')
        self.assertEqual(code, 0, out)
        self.assertIn('window rule: none', out)
        code, out = self.run_mode('--apply')
        self.assertEqual(code, 0, out)
        self.assertIsNone(json.loads((self.vault / 'startup-geometry.json').read_text())['geometry'])
        self.assertIn('No window rule was found', out)
        code, out = self.run_mode('--record-geometry')
        self.assertEqual(code, 1)
        code, out = self.run_mode('--undo')
        self.assertEqual(code, 0, out)

    def test_refuses_while_r1_is_installed_and_as_root(self):
        r1 = self.vault / 'startup-repair-backup-r1'
        r1.mkdir()
        (r1 / 'manifest.json').write_text('{"state": "applied"}')
        code, out = self.run_mode('--check')
        self.assertEqual(code, 1)
        self.assertIn('r1 is installed', out)
        code, out = self.run_mode('--status')
        self.assertIn('r1 backup exists', out)
        with patch.object(os, 'geteuid', return_value=0):
            code, out = self.run_mode('--apply')
        self.assertEqual(code, 1)
        self.assertIn('without sudo', out)

    def test_an_undone_r1_backup_does_not_block_r2(self):
        r1 = self.vault / 'startup-repair-backup-r1'
        r1.mkdir()
        (r1 / 'manifest.json').write_text('{"state": "undone"}')
        code, out = self.run_mode('--check')
        self.assertEqual(code, 0, out)
        code, out = self.run_mode('--apply')
        self.assertEqual(code, 0, out)
        code, out = self.run_mode('--status')
        self.assertIn('r1 backup exists', out)
        self.assertIn('state: undone', out)

    def test_undo_refuses_when_an_installed_file_was_edited(self):
        self.run_mode('--apply')
        (self.vault / 'session_start.py').write_text('# edited by hand\n')
        code, out = self.run_mode('--undo')
        self.assertEqual(code, 1)
        self.assertIn('Undo stopped because this file changed', out)
        self.assertEqual(self.manifest()['state'], 'applied')

    def test_session_launcher_reads_saved_geometry(self):
        runtime = SCRIPT.read_text(encoding='utf-8')
        start = runtime.index("RUNTIME = '")
        ns = {}
        exec(runtime[start:runtime.index('\n', start)], ns)
        self.assertIn('def saved_geometry', ns['RUNTIME'])
        self.assertIn('startup-geometry.json', ns['RUNTIME'])
        self.assertNotIn('4173', ns['RUNTIME'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
