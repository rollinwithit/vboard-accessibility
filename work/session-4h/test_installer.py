import contextlib
import fcntl
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.ns = {'__name__':'four_hour_installer_test'}
        source = (ROOT/'deliverables/vboard-session-4h.sh').read_text().split("<<'VBOARD_SESSION_4H_PY'\n",1)[1].rsplit('\nVBOARD_SESSION_4H_PY',1)[0]
        with patch.object(sys,'argv',['updater','--check']), patch.object(Path,'home',return_value=self.home):
            exec(compile(source,'installer','exec'), self.ns)
        self.target = self.ns['TARGET']; self.target.mkdir(parents=True)
        for name, folder in [('vault_ui.py','session-60'),('integration.py','session-60'),('vault_store.py','local-vault')]:
            (self.target/name).write_bytes((ROOT/'work'/folder/name).read_bytes())
        # Every unrelated byte, including unparsed encrypted sentinels, must stay.
        for name in ('launcher.py','modifier_lock.py','next_word_prediction.py','linux_prediction.py'):
            (self.target/name).write_bytes(b'unchanged current add-on sentinel')
        data = self.target/'data'; data.mkdir()
        (data/'vault.json').write_bytes(b'encrypted vault sentinel, never parse or read in updater')
        (data/'vault.previous.json').write_bytes(b'encrypted previous version sentinel')
        (data/'vault.lock').touch()
        self.preserved = {p:p.read_bytes() for p in self.target.rglob('*') if p.is_file() and p.name!='vault_ui.py'}
        self.output = patch('sys.stdout', new_callable=io.StringIO); self.output.start()

    def tearDown(self):
        self.output.stop(); self.temp.cleanup()

    def run_mode(self, mode):
        self.ns['MODE'] = mode
        with patch.object(os,'geteuid',return_value=1000): return self.ns['main']()

    def assert_preserved(self):
        for path, data in self.preserved.items(): self.assertEqual(path.read_bytes(), data, str(path))

    def test_check_apply_reapply_undo_and_repeat_preserve_unrelated_files(self):
        before = {p:p.read_bytes() for p in self.target.rglob('*') if p.is_file()}
        self.run_mode('--check')
        self.assertEqual(before,{p:p.read_bytes() for p in self.target.rglob('*') if p.is_file()})
        self.assertFalse(self.ns['BACKUP'].exists())
        self.run_mode('--apply'); self.run_mode('--apply'); self.run_mode('--check')
        self.assertEqual((self.target/'vault_ui.py').read_text(), self.ns['FILES']['vault_ui.py'])
        self.assertEqual((self.ns['BACKUP']/'vault_ui.py').read_text(), self.ns['ORIGINAL_UI'])
        self.assertEqual((self.target/'vault_ui.py').stat().st_mode & 0o777, 0o600)
        self.assert_preserved()
        self.run_mode('--undo'); self.run_mode('--undo')
        self.assertEqual((self.target/'vault_ui.py').read_text(), self.ns['ORIGINAL_UI'])
        self.assertFalse((self.target/'README-session-4h.txt').exists())
        self.assert_preserved()

    def test_open_vault_rejected_before_any_writes(self):
        fd = os.open(self.target/'data/vault.lock', os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.run_mode('--check')
            with self.assertRaisesRegex(ValueError, 'Close the vault'): self.run_mode('--apply')
            self.assertFalse(self.ns['BACKUP'].exists())
            self.assertEqual((self.target/'vault_ui.py').read_text(), self.ns['ORIGINAL_UI'])
        finally: os.close(fd)
        self.assert_preserved()

    def test_unknown_or_symlinked_program_refused(self):
        path = self.target/'vault_ui.py'
        path.write_text('user edited version')
        with self.assertRaises(ValueError): self.run_mode('--apply')
        self.assertEqual(path.read_text(),'user edited version')
        path.unlink(); path.symlink_to(self.target/'integration.py')
        with self.assertRaises(OSError): self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists())
        self.assert_preserved()

    def test_unknown_integration_or_storage_refused_but_undo_still_available(self):
        self.run_mode('--apply')
        (self.target/'integration.py').write_text('a later integration revision')
        with self.assertRaises(ValueError): self.run_mode('--apply')
        self.run_mode('--undo')
        self.assertEqual((self.target/'vault_ui.py').read_text(), self.ns['ORIGINAL_UI'])
        self.assertEqual((self.target/'integration.py').read_text(),'a later integration revision')

    def test_failed_ui_write_rolls_back_notes_and_program(self):
        write = self.ns['write_atomic']
        def fail(path, content):
            if path == self.target/'vault_ui.py' and content == self.ns['FILES']['vault_ui.py'].encode():
                raise OSError('simulated disk error')
            return write(path, content)
        self.ns['write_atomic'] = fail
        with self.assertRaises(OSError): self.run_mode('--apply')
        self.assertEqual((self.target/'vault_ui.py').read_text(), self.ns['ORIGINAL_UI'])
        self.assertFalse((self.target/'README-session-4h.txt').exists())
        self.assert_preserved()

    def test_data_files_never_opened_by_updater(self):
        original_open = os.open
        def guarded(path,*args,**kwargs):
            if Path(path).name in ('vault.json','vault.previous.json'):
                raise AssertionError('Updater attempted to open encrypted data')
            return original_open(path,*args,**kwargs)
        with patch.object(os,'open',guarded):
            self.run_mode('--apply'); self.run_mode('--undo')
        self.assert_preserved()


if __name__ == '__main__': unittest.main(verbosity=2)
