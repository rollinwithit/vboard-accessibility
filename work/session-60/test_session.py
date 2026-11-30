import ast
import contextlib
import fcntl
import io
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent/'local-vault'))
sys.path.insert(0, str(HERE))
import vault_ui as ui
from vault_store import Store, VaultError
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton

PASS = 'twelve or more for testing'
ENTRY = {'name':'Dummy password', 'password':'long-dummy-secret'}
app = QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name))
        self.store.create(PASS); self.store.save([ENTRY]); self.store.lock()
        self.now = 10000.0
        self.clock = patch('vault_ui.elapsed_time', lambda:self.now); self.clock.start()
        self.output = patch('vault_ui.report_state'); self.report=self.output.start()
        self.window = ui.VaultWindow(app, self.store)
        self.window.present(); app.processEvents()

    def tearDown(self):
        self.window.shutdown()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.clock.stop(); self.output.stop(); self.temp.cleanup()
        ui.WAKE = ui.STOP = False

    def click(self, label):
        buttons = [b for b in self.window.scroll.widget().findChildren(QPushButton) if b.text()==label]
        self.assertEqual(len(buttons),1,label)
        buttons[0].click(); app.processEvents()

    def unlock(self, keep=True):
        self.window.fields[0].setText(PASS)
        checkbox = self.window.scroll.widget().findChild(QCheckBox)
        self.assertFalse(checkbox.isChecked())
        checkbox.setChecked(keep)
        self.click('Unlock')

    def test_session_copy_hide_reopen_clipboard_independent(self):
        self.unlock()
        deadline=self.window.session_deadline
        self.assertEqual(deadline,self.now+3600)
        self.assertIn('60:00',self.window.session_label.text())
        self.click(ENTRY['name'])
        self.assertFalse(self.window.isVisible())
        self.assertIsNotNone(self.store.key)
        self.assertEqual(app.clipboard().text(),ENTRY['password'])
        self.report.assert_any_call('IDLE')
        self.now += 121; self.window.tick()
        self.assertEqual(app.clipboard().text(),'')
        self.assertFalse(self.window.closing)
        self.assertEqual(self.window.session_deadline,deadline)
        self.window.present(); self.assertIsNotNone(self.store.key)
        self.assertFalse(self.window.fields)
        self.click(ENTRY['name'])
        self.assertEqual(self.window.session_deadline,deadline)
        # Five-minute idle locking must not cut short the selected hour.
        self.now += 601; self.window.tick(); self.assertIsNotNone(self.store.key)

    def test_expiry_before_copy_including_simulated_resume(self):
        self.unlock()
        self.now=self.window.session_deadline+1
        self.window.copy_entry(0)
        self.assertIsNone(self.store.key)
        self.assertEqual(self.window.session_deadline,0)
        self.assertNotEqual(app.clipboard().text(),ENTRY['password'])
        self.assertIn('session ended',self.window.status.text())

    def test_expired_hidden_session_reopens_locked(self):
        self.unlock(); self.click(ENTRY['name'])
        self.now=self.window.session_deadline+1800
        self.window.present()
        self.assertIsNone(self.store.key)
        self.assertTrue(self.window.isVisible())
        self.assertEqual(app.clipboard().text(),'')
        self.assertEqual(len(self.window.fields),1)

    def test_fixed_timeout_despite_activity(self):
        self.unlock(); deadline=self.window.session_deadline
        self.now=deadline-1
        self.window.eventFilter(None,QEvent(QEvent.Type.MouseButtonPress))
        self.assertEqual(self.window.session_deadline,deadline)
        self.now=deadline
        self.assertTrue(self.window.eventFilter(None,QEvent(QEvent.Type.MouseButtonRelease)))
        self.assertIsNone(self.store.key)

    def test_no_checkbox_original_behavior_and_idle(self):
        self.unlock(False)
        self.click(ENTRY['name'])
        self.assertIsNone(self.store.key)
        self.assertEqual(app.clipboard().text(),ENTRY['password'])
        self.window.present(); self.unlock(False)
        self.now+=301; self.window.tick()
        self.assertIsNone(self.store.key)

    def test_manual_lock_and_replacement_clipboard(self):
        self.unlock(); self.click(ENTRY['name']); self.window.present()
        app.clipboard().setText('later unrelated text')
        self.click('Lock now')
        self.assertIsNone(self.store.key)
        self.assertTrue(self.window.closing)
        self.assertEqual(app.clipboard().text(),'later unrelated text')

    def test_hidden_expiry_exits_helper(self):
        self.unlock(); self.click('Hide')
        self.now=self.window.session_deadline+1; self.window.tick()
        self.assertTrue(self.window.closing)
        self.assertIsNone(self.store.key)

    def test_new_window_has_no_cached_unlock(self):
        self.unlock(); self.window.shutdown()
        store2=Store(Path(self.temp.name))
        window2=ui.VaultWindow(app,store2)
        self.assertIsNone(store2.key)
        self.assertEqual(window2.session_deadline,0)
        window2.shutdown()

    def test_screen_layout(self):
        self.window.grab().save(str(HERE/'unlock-preview.png'))
        self.unlock()
        self.store.save([{'name':n,'password':'dummy'} for n in ('Vaultwarden','Desktop wallet','Server access','Backup account')])
        self.window.list_screen(); app.processEvents()
        self.assertEqual(self.window.scroll.verticalScrollBar().maximum(),0)
        self.window.grab().save(str(HERE/'session-preview.png'))


class IntegrationTests(unittest.TestCase):
    def test_privacy_control_partial_lines_and_reopen_race(self):
        from integration import install_patches
        class Button:
            def __init__(self,label=''): self.label=label
            def set_can_focus(self,x): pass
            def set_tooltip_text(self,x): pass
            def get_accessible(self): return self
            def set_name(self,x): pass
            def connect(self,event,callback,window): self.callback=callback; self.window=window
            def set_label(self,x): self.label=x
            def set_sensitive(self,x): pass
            def get_style_context(self): return self
            def remove_class(self,x): pass
        class Keyboard:
            def create_row(self,*args): pass
            def track_current_word(self,*args): self.current_word='normal'
            def update_suggestions(self): pass
            def enable_gesture_typing(self,**kwargs): self.gesture_controller='controller'
            def disable_gesture_typing(self,**kwargs): self.gesture_controller=None; self.gesture_enabled=False
            def stop_key_repeat(self): pass
            def reset_modifiers(self): pass
        callbacks=[]
        module=types.SimpleNamespace(Gtk=types.SimpleNamespace(Button=Button),
                                    GLib=types.SimpleNamespace(timeout_add=lambda ms,fn:callbacks.append(fn)),VirtualKeyboard=Keyboard)
        install_patches(module)
        k=Keyboard(); k.gesture_enabled=True; k.current_word=''; k.suggestion_buttons=[Button()]
        attached=[]
        grid=types.SimpleNamespace(attach=lambda *args:attached.append(args))
        k.create_row(grid,3,['Shift_L','Z','X','C','V','B','N','M',',','.','/','Shift_R','↑'])
        button=attached[0][0]
        chunks=[]
        class Child:
            state=None
            stdout=types.SimpleNamespace(fileno=lambda:123,read=lambda n:chunks.pop(0) if chunks else None,close=lambda:None)
            def poll(self): return self.state
            def send_signal(self,sig): pass
        child=Child()
        with patch('integration.subprocess.Popen',return_value=child),patch('integration.os.set_blocking'):
            button.callback(button,k)
        self.assertTrue(k._local_vault_private)
        chunks.extend([b'PRI',b'VATE\nREADY\n']); callbacks[0](); callbacks[0]()
        self.assertFalse(k._local_vault_open_pending)
        chunks.append(b'IDLE\n'); callbacks[0]()
        self.assertFalse(k._local_vault_private)
        self.assertEqual(k.gesture_controller,'controller')
        k.track_current_word('x'); self.assertEqual(k.current_word,'normal')
        # An old hide event cannot undo privacy while a reopen is pending.
        button.callback(button,k); self.assertTrue(k._local_vault_private)
        chunks.append(b'IDLE\n'); callbacks[0](); self.assertTrue(k._local_vault_private)
        chunks.append(b'PRIVATE\n'); callbacks[0]()
        self.assertFalse(k._local_vault_open_pending)
        k.track_current_word('secret'); self.assertEqual(k.current_word,'')
        child.state=0; callbacks[0](); self.assertFalse(k._local_vault_private)


class UpdaterTests(unittest.TestCase):
    def namespace(self,home):
        script=(ROOT/'deliverables/vboard-session-60.sh').read_text().split("<<'VBOARD_SESSION_60_PY'\n",1)[1].rsplit('\nVBOARD_SESSION_60_PY',1)[0]
        ns={'__name__':'updater_test'}
        with patch.object(sys,'argv',['updater','--apply']),patch('pathlib.Path.home',return_value=home):
            exec(compile(script,'updater','exec'),ns)
        return ns

    def test_update_and_undo_original_and_short_variants(self):
        shortscript=(ROOT/'deliverables/vboard-short-unlock.sh').read_text().split("<<'VBOARD_SHORT_UNLOCK_PY'\n",1)[1].rsplit('\nVBOARD_SHORT_UNLOCK_PY',1)[0]
        tree=ast.parse(shortscript)
        patches=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PATCHES' for t in n.targets))
        for variant in ('original','short'):
            with self.subTest(variant=variant),tempfile.TemporaryDirectory() as td,patch('os.geteuid',return_value=1000),contextlib.redirect_stdout(io.StringIO()):
                ns=self.namespace(Path(td)); target=ns['TARGET']; target.mkdir(parents=True)
                for name,content in ns['ORIGINALS'].items():
                    if variant=='short':
                        for before,after,count in patches.get(name,[]): content=content.replace(before,after)
                    (target/name).write_text(content)
                data=target/'data'; data.mkdir(); (data/'vault.json').write_bytes(b'unchanged encrypted bytes')
                ns['MODE']='--check'; ns['main'](); self.assertFalse(ns['BACKUP'].exists())
                fd=os.open(data/'vault.lock',os.O_RDWR|os.O_CREAT,0o600); fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                ns['MODE']='--apply'
                with self.assertRaises(ValueError): ns['main']()
                os.close(fd)
                ns['main'](); ns['main']()
                for name,content in ns['UPDATED'].items(): self.assertEqual((target/name).read_text(),content)
                self.assertIn('len(password) < 12',(target/'vault_store.py').read_text())
                ns['MODE']='--undo'; ns['main']()
                for name,content in ns['ORIGINALS'].items(): self.assertEqual((target/name).read_text(),content)
                self.assertEqual((data/'vault.json').read_bytes(),b'unchanged encrypted bytes')
                (target/'vault_ui.py').write_text('user changes')
                ns['MODE']='--apply'
                with self.assertRaises(ValueError): ns['main']()
                self.assertEqual((target/'vault_ui.py').read_text(),'user changes')


if __name__=='__main__':
    unittest.main(verbosity=2)
