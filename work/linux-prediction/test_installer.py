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
        self.ns={'__name__':'linux_prediction_installer_test'}
        with patch.object(sys,'argv',['installer','--check']):exec(compile(payload(ROOT/'deliverables/vboard-linux-prediction.sh','VBOARD_LINUX_PREDICTION_PY'),'installer','exec'),self.ns)
        self.ns['ORIGINAL_LAUNCHER']=self.ns['LAUNCHERS']['next-word']['original']
        self.ns['UPDATED_LAUNCHER']=self.ns['LAUNCHERS']['next-word']['updated']
        self.target=self.ns['TARGET'];self.target.mkdir(parents=True)
        base=literals(payload(ROOT/'deliverables/vboard-accessibility-toolbar.sh','VBOARD_TOOLBAR_PY'),('FILES','UPDATED_LAUNCHER'))
        for name,value in base['FILES'].items():(self.target/name).write_text(value)
        previous=literals(payload(ROOT/'deliverables/vboard-prediction-upgrade.sh','VBOARD_PREDICTION_PY'),('FILES','UPDATED_LAUNCHER'))
        for name,value in previous['FILES'].items():(self.target/name).write_text(value)
        next_word=literals(payload(ROOT/'deliverables/vboard-next-word.sh','VBOARD_NEXT_WORD_PY'),('FILES','UPDATED_LAUNCHER'))
        for name,value in next_word['FILES'].items():(self.target/name).write_text(value)
        (self.target/'launcher.py').write_text(next_word['UPDATED_LAUNCHER'])
        for name in ('compatibility.py','integration.py','vault_store.py','vault_ui.py'):(self.target/name).write_bytes((ROOT/'work/local-vault'/name).read_bytes())
        (self.target/'data').mkdir();(self.target/'data/vault.json').write_bytes(b'encrypted sentinel')
        config=self.home/'.config/vboard/accessibility';config.mkdir(parents=True)
        for name in ('shortcuts.json','commands.json','command-profiles.json'):(config/name).write_text('user settings sentinel')
        self.preserved={p:p.read_bytes() for p in self.home.rglob('*') if p.is_file() and p.name!='launcher.py'}
        # Package-source validation is independently exercised against real reviewed source.
        self.real_check_source=self.ns['check_source']
        self.ns['check_source']=lambda *args:None
    def add_locks(self):
        locks=literals(payload(ROOT/'deliverables/vboard-modifier-lock.sh','VBOARD_MODIFIER_LOCK_PY'),('FILES','UPDATED_LAUNCHER'))
        for name,value in locks['FILES'].items():
            path=self.target/name;path.write_text(value);self.preserved[path]=path.read_bytes()
        (self.target/'launcher.py').write_text(locks['UPDATED_LAUNCHER'])
        self.ns['ORIGINAL_LAUNCHER']=self.ns['LAUNCHERS']['modifier-lock']['original']
        self.ns['UPDATED_LAUNCHER']=self.ns['LAUNCHERS']['modifier-lock']['updated']

    def test_optional_modifier_lock_variant_restores_exact_launcher(self):
        self.add_locks()
        self.run_mode('--check');self.run_mode('--apply');self.run_mode('--apply')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['UPDATED_LAUNCHER'])
        self.assert_kept();self.run_mode('--undo');self.assert_kept()
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])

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
        self.assertGreater((self.target/'linux_prediction.py').stat().st_size,9000)
        self.run_mode('--undo');self.run_mode('--undo');self.assert_kept()
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assertFalse((self.target/'linux_prediction.py').exists())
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
        self.assertFalse((self.target/'linux_prediction.py').exists());self.assert_kept()
    def test_changed_program_and_symlink_refused_before_changes(self):
        (self.target/'linux_prediction.py').write_text('different code')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists())
        (self.target/'linux_prediction.py').unlink();(self.target/'linux_prediction.py').symlink_to(self.target/'vault_store.py')
        with self.assertRaises(OSError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists());self.assert_kept()

    def test_full_readonly_source_and_model_checks(self):
        import importlib.util,json
        source_map={
            'constants.py':(ROOT/'work/constants-original.py').read_text(),
            'window.py':(ROOT/'work/window-original.py').read_text(),
            'suggestions.py':(ROOT/'work/prediction/upstream-suggestions.py').read_text(),
            'input_backends.py':(ROOT/'work/input-backends-upstream.py').read_text(),
            'gesture.py':(ROOT/'work/prediction/upstream-gesture.py').read_text()}
        compat={};exec((self.target/'compatibility.py').read_text(),compat)
        layout=self.home/'.config/vboard/layouts';layout.mkdir(parents=True)
        (layout/'en.json').write_text(json.dumps({'id':'en','rows':compat['EXPECTED_ROWS']}))
        original_read=Path.read_text
        def read(path,*args,**kwargs):
            if str(path.parent)=='/usr/share/vboard/vboard':return source_map[path.name]
            return original_read(path,*args,**kwargs)
        self.ns['check_source']=self.real_check_source
        with patch.object(Path,'read_text',read),patch.object(importlib.util,'find_spec',return_value=object()):
            self.run_mode('--check')
            self.assertFalse(self.ns['BACKUP'].exists())
            self.add_locks();self.run_mode('--check')
            source_map['window.py']=source_map['window.py'].replace('self.set_caps_lock_active(not self.caps_lock_active)', 'self.set_caps_lock_active(True)')
            with self.assertRaises(ValueError):self.run_mode('--apply')
            self.assertFalse(self.ns['BACKUP'].exists())
        self.assert_kept()

    def test_undo_does_not_need_matching_system_package(self):
        self.run_mode('--apply')
        def incompatible(*args):raise ValueError('upstream changed')
        self.ns['check_source']=incompatible
        self.run_mode('--undo')
        self.assertEqual((self.target/'launcher.py').read_text(),self.ns['ORIGINAL_LAUNCHER'])
        self.assert_kept()

if __name__=='__main__':unittest.main()
