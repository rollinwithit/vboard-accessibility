import ast,hashlib,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from test_toolbar import ROOT

def installer():
    raw=(ROOT/'deliverables/vboard-accessibility-toolbar.sh').read_text()
    source=raw.split("<<'VBOARD_TOOLBAR_PY'\n",1)[1].rsplit('\nVBOARD_TOOLBAR_PY',1)[0]
    namespace={'__name__':'installer_test'}
    with patch('sys.argv',['installer','--check']): exec(compile(source,'installer','exec'),namespace)
    return namespace

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.target=Path(self.temp.name)/'vboard-local-vault';self.target.mkdir()
        self.ns=installer();self.ns['TARGET']=self.target;self.ns['BACKUP']=self.target/'toolbar-backup-r1';self.ns['check_source']=lambda:None
        (self.target/'launcher.py').write_text(self.ns['ORIGINAL_LAUNCHER'])
        for name in ('vault_store.py','vault_ui.py','integration.py','compatibility.py'):
            (self.target/name).write_bytes((ROOT/'work/local-vault'/name).read_bytes())
        (self.target/'data').mkdir();(self.target/'data/vault.json').write_bytes(b'DUMMY encrypted data sentinel')
        self.sentinels={p:p.read_bytes() for p in self.target.rglob('*') if p.is_file() and p.name!='launcher.py'}
    def tearDown(self): self.temp.cleanup()
    def run_mode(self,mode):
        self.ns['MODE']=mode
        with patch.object(os,'geteuid',return_value=1000): return self.ns['main']()
    def assert_kept(self):
        for path,content in self.sentinels.items(): self.assertEqual(path.read_bytes(),content)
    def test_apply_idempotent_undo_preserves_vault(self):
        self.run_mode('--check');self.run_mode('--apply');self.run_mode('--apply')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['UPDATED_LAUNCHER'])
        self.assert_kept();self.run_mode('--undo');self.run_mode('--undo')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assertFalse((self.target/'accessibility_ui.py').exists());self.assert_kept()
    def test_session_update_preserved(self):
        for name in ('vault_ui.py','integration.py'):
            data=(ROOT/'work/session-60'/name).read_bytes(); (self.target/name).write_bytes(data);self.sentinels[self.target/name]=data
        self.run_mode('--apply');self.assert_kept();self.run_mode('--undo');self.assert_kept()
    def test_unknown_program_refused_before_changes(self):
        (self.target/'accessibility_ui.py').write_text('user code')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER']);self.assert_kept()
    def test_write_failure_rolls_back(self):
        original=self.ns['write_atomic']
        def fail_once(path,content):
            if path.name=='accessibility_ui.py':raise OSError('simulated full disk')
            return original(path,content)
        self.ns['write_atomic']=fail_once
        with self.assertRaises(OSError):self.run_mode('--apply')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assertFalse((self.target/'accessibility_model.py').exists());self.assert_kept()
    def test_bad_backend_and_header_stop(self):
        import accessibility_toolbar as t
        with self.assertRaises(ValueError):t.backend_init_node('class UInputBackend:\n def __init__(self): pass')
        source=(ROOT/'work/window-original.py').read_text()
        t.check_header_source(source)
        with self.assertRaises(ValueError):t.check_header_source(source.replace('label="ESC"','label="Escape"'))

if __name__=='__main__':unittest.main()
