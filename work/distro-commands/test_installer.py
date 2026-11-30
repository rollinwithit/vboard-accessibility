import ast,copy,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]


def payload(path,marker):
    raw=path.read_text();return raw.split("<<'"+marker+"'\n",1)[1].rsplit('\n'+marker,1)[0]

def literal_assignments(source,names):
    return {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names}

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
        self.home_patch=patch.object(Path,'home',return_value=self.home);self.home_patch.start()
        base=literal_assignments(payload(ROOT/'deliverables/vboard-accessibility-toolbar.sh','VBOARD_TOOLBAR_PY'),('FILES','UPDATED_LAUNCHER'))
        self.ns={'__name__':'distro_installer_test'}
        with patch.object(sys,'argv',['installer','--check']):exec(compile(payload(ROOT/'deliverables/vboard-command-distros.sh','VBOARD_DISTROS_PY'),'installer','exec'),self.ns)
        self.target=self.ns['TARGET'];self.target.mkdir(parents=True)
        for name,source in base['FILES'].items():(self.target/name).write_text(source)
        (self.target/'launcher.py').write_text(base['UPDATED_LAUNCHER'])
        (self.target/'data').mkdir();(self.target/'data/vault.json').write_bytes(b'Encrypted data sentinel')
        config=self.home/'.config/vboard/accessibility';config.mkdir(parents=True)
        (config/'commands.json').write_text('{"version":1,"entries":[{"label":"Custom","category":"Mine","command":"uname -a","note":""}]}')
        (config/'shortcuts.json').write_text('{"existing":"shortcut settings sentinel"}')
        self.preserved={p:p.read_bytes() for p in self.home.rglob('*') if p.is_file() and p.name!='accessibility_ui.py'}
    def tearDown(self):self.home_patch.stop();self.temp.cleanup()
    def run_mode(self,mode):
        self.ns['MODE']=mode
        with patch.object(os,'geteuid',return_value=1000):return self.ns['main']()
    def assert_kept(self):
        for p,original in self.preserved.items():self.assertEqual(p.read_bytes(),original,str(p))
    def test_full_readonly_apply_repeat_and_undo(self):
        before={p:p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        self.run_mode('--check')
        self.assertEqual({p:p.read_bytes() for p in self.home.rglob('*') if p.is_file()},before)
        self.run_mode('--apply');self.run_mode('--apply');self.run_mode('--check')
        self.assert_kept();self.assertEqual((self.target/'accessibility_ui.py').read_text(),self.ns['UPDATED']['accessibility_ui.py'])
        config=self.home/'.config/vboard/accessibility/command-profiles.json'
        config.write_text('new profile data sentinel retained by undo')
        self.run_mode('--undo');self.run_mode('--undo')
        self.assert_kept();self.assertEqual(config.read_text(),'new profile data sentinel retained by undo')
        self.assertEqual((self.target/'accessibility_ui.py').read_text(),self.ns['ORIGINAL_UI'])
        self.assertFalse((self.target/'command_profiles.py').exists())
    def test_rollback_if_final_ui_write_fails(self):
        write=self.ns['write_atomic']
        def fail_once(path,data):
            if path==self.target/'accessibility_ui.py' and data==self.ns['UPDATED']['accessibility_ui.py'].encode():raise OSError('simulated no space')
            return write(path,data)
        self.ns['write_atomic']=fail_once
        with self.assertRaises(OSError):self.run_mode('--apply')
        self.assertEqual((self.target/'accessibility_ui.py').read_text(),self.ns['ORIGINAL_UI'])
        self.assertFalse((self.target/'command_profiles.py').exists());self.assert_kept()
    def test_unknown_existing_file_and_missing_required_toolbar_refused(self):
        (self.target/'command_profiles.py').write_text('different code')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        (self.target/'command_profiles.py').unlink();(self.target/'launcher.py').write_text('unknown launcher')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists())
    def test_invalid_existing_commands_prevents_update(self):
        path=self.home/'.config/vboard/accessibility/commands.json';path.write_text('bad json')
        with self.assertRaises(ValueError):self.run_mode('--apply')
        self.assertFalse(self.ns['BACKUP'].exists())
        self.assertEqual((self.target/'accessibility_ui.py').read_text(),self.ns['ORIGINAL_UI'])

if __name__=='__main__':unittest.main()
