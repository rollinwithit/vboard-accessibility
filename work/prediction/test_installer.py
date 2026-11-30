import ast,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]

def payload(path,marker):
    text=path.read_text();return text.split("<<'"+marker+"'\n",1)[1].rsplit('\n'+marker,1)[0]

def literals(source,names):
    return {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names}

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        self.home_patch=patch.object(Path,'home',return_value=self.home);self.home_patch.start()
        self.ns={'__name__':'prediction_installer_test'}
        with patch.object(sys,'argv',['installer','--check']):exec(compile(payload(ROOT/'deliverables/vboard-prediction-upgrade.sh','VBOARD_PREDICTION_PY'),'installer','exec'),self.ns)
        self.target=self.ns['TARGET'];self.target.mkdir(parents=True)
        base=literals(payload(ROOT/'deliverables/vboard-accessibility-toolbar.sh','VBOARD_TOOLBAR_PY'),('FILES','UPDATED_LAUNCHER'))
        for name,value in base['FILES'].items():(self.target/name).write_text(value)
        (self.target/'launcher.py').write_text(base['UPDATED_LAUNCHER'])
        for name in ('compatibility.py','integration.py','vault_store.py','vault_ui.py'):(self.target/name).write_bytes((ROOT/'work/local-vault'/name).read_bytes())
        (self.target/'data').mkdir();(self.target/'data/vault.json').write_bytes(b'encrypted sentinel')
        config=self.home/'.config/vboard/accessibility';config.mkdir(parents=True)
        for name in ('shortcuts.json','commands.json','command-profiles.json'):(config/name).write_text('user settings sentinel')
        self.preserved={p:p.read_bytes() for p in self.home.rglob('*') if p.is_file() and p.name!='launcher.py'}
        # Package-source validation is independently exercised against real reviewed source.
        self.ns['check_source']=lambda:None
    def tearDown(self):self.home_patch.stop();self.temp.cleanup()
    def run_mode(self,mode):
        self.ns['MODE']=mode
        with patch.object(os,'geteuid',return_value=1000):return self.ns['main']()
    def assert_kept(self):
        for path,value in self.preserved.items():self.assertEqual(path.read_bytes(),value,str(path))
    def test_check_apply_repeat_and_undo(self):
        before={p:p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        self.run_mode('--check');self.assertEqual(before,{p:p.read_bytes() for p in self.home.rglob('*') if p.is_file()})
        self.run_mode('--apply');self.run_mode('--apply');self.run_mode('--check');self.assert_kept()
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['UPDATED_LAUNCHER'])
        self.assertGreater((self.target/'prediction-english.json').stat().st_size,300000)
        self.run_mode('--undo');self.run_mode('--undo');self.assert_kept()
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assertFalse((self.target/'prediction_upgrade.py').exists())
    def test_hour_session_and_distro_code_are_preserved(self):
        for name in ('integration.py','vault_ui.py'):
            data=(ROOT/'work/session-60'/name).read_bytes();(self.target/name).write_bytes(data);self.preserved[self.target/name]=data
        for name in ('accessibility_ui.py','command_profiles.py'):
            data=(ROOT/'work/distro-commands'/name).read_bytes();(self.target/name).write_bytes(data);self.preserved[self.target/name]=data
        self.run_mode('--apply');self.assert_kept();self.run_mode('--undo');self.assert_kept()
    def test_failed_final_launcher_write_rolls_back_helpers(self):
        write=self.ns['write_atomic']
        def fail(path,content):
            if path==self.target/'launcher.py' and content==self.ns['UPDATED_LAUNCHER'].encode():raise OSError('simulated no space')
            return write(path,content)
        self.ns['write_atomic']=fail
        with self.assertRaises(OSError):self.run_mode('--apply')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assertFalse((self.target/'prediction-english.json').exists());self.assert_kept()
    def test_changed_program_and_symlink_refused_before_changes(self):
        (self.target/'prediction_upgrade.py').write_text('different code')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists())
        (self.target/'prediction_upgrade.py').unlink();(self.target/'prediction_upgrade.py').symlink_to(self.target/'vault_store.py')
        with self.assertRaises(OSError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists());self.assert_kept()

if __name__=='__main__':unittest.main()
