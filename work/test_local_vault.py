import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import types
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).parent / 'local-vault'))
from vault_store import Store, VaultError, decode
from vault_ui import VaultWindow, ClipboardLease
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtCore import QEvent

ROOT = Path(__file__).resolve().parent.parent
PASS = 'dummy testing phrase only'
ENTRY = {'name': 'Dummy vault label', 'password': 'fake-$-long-秘密-&-password'}
app = QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.store = Store(self.directory)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def populated(self):
        self.store.create(PASS)
        self.store.save([ENTRY])

    def test_roundtrip_private_and_encrypted(self):
        self.populated()
        for file in self.directory.iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(ENTRY['password'].encode(), file.read_bytes())
            self.assertNotIn(ENTRY['name'].encode(), file.read_bytes())
            self.assertNotIn(PASS.encode(), file.read_bytes())
        self.assertEqual(self.directory.stat().st_mode & 0o777, 0o700)
        self.store.lock()
        self.store.unlock(PASS)
        self.assertEqual(self.store.entries, [ENTRY])

    def test_wrong_passphrase_and_tampering(self):
        self.populated()
        original = self.store.path.read_bytes()
        with self.assertRaises(VaultError):
            self.store.unlock('wrong passphrase')
        self.assertIsNone(self.store.key)
        for field in ('salt', 'nonce', 'ciphertext'):
            env = json.loads(original)
            data = bytearray(base64.b64decode(env[field])); data[-1] ^= 1
            env[field] = base64.b64encode(data).decode()
            with self.assertRaises(VaultError):
                decode(PASS, json.dumps(env).encode())

    def test_backup_passphrase_change_and_restore(self):
        self.populated()
        self.store.change_passphrase('new testing phrase only')
        self.store.unlock('new testing phrase only')
        before = self.store.path.read_bytes()
        with self.assertRaises(VaultError):
            self.store.restore_previous('wrong')
        self.assertEqual(self.store.path.read_bytes(), before)
        self.store.restore_previous(PASS)
        self.assertEqual(self.store.entries, [ENTRY])
        self.assertEqual((self.directory/'vault.before-restore.json').read_bytes(), before)

    def test_failed_write_and_external_change(self):
        self.populated()
        before = self.store.path.read_bytes()
        real_replace = os.replace
        def replace(source, target):
            if target == self.store.path:
                raise OSError('simulated disk failure')
            return real_replace(source, target)
        with patch('vault_store.os.replace', replace):
            with self.assertRaises(OSError):
                self.store.save([{'name': 'new', 'password': 'new'}])
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(self.store.entries, [ENTRY])
        self.assertEqual(list(self.directory.glob('.encrypted-*')), [])
        self.store.path.write_bytes(before + b' ')
        with self.assertRaises(VaultError):
            self.store.save([])

    def test_concurrency_permissions_and_symlinks(self):
        self.populated()
        with self.assertRaises(VaultError):
            Store(self.directory)
        self.store.path.chmod(0o644)
        with self.assertRaises(VaultError):
            self.store.unlock(PASS)
        self.store.path.chmod(0o600)
        original = self.store.path.read_bytes()
        self.store.path.unlink()
        other = self.directory/'other'; other.write_bytes(original); other.chmod(0o600)
        self.store.path.symlink_to(other)
        with self.assertRaises(OSError):
            self.store.unlock(PASS)


class UITests(unittest.TestCase):
    def click(self, window, label):
        buttons = [b for b in window.scroll.widget().findChildren(QPushButton) if b.text() == label]
        self.assertEqual(len(buttons), 1, label)
        buttons[0].click()
        app.processEvents()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_full_click_flow_and_clipboard(self):
        with tempfile.TemporaryDirectory() as td:
            store = Store(Path(td))
            window = VaultWindow(app, store)
            window.show(); app.processEvents()
            window.fields[0].setText(PASS); window.fields[1].setText(PASS)
            self.click(window, 'Create vault')
            self.click(window, 'Add password')
            window.fields[0].setText(ENTRY['name']); window.fields[1].setText(ENTRY['password'])
            self.click(window, 'Save password')
            self.assertEqual(store.entries, [ENTRY])
            window.grab().save(str(ROOT/'work/vault-list.png'))
            self.click(window, ENTRY['name'])
            self.assertIsNone(store.key)
            self.assertFalse(window.isVisible())
            self.assertTrue(all(not f.text() for f in window.fields))
            self.assertEqual(app.clipboard().text(), ENTRY['password'])
            self.assertEqual(bytes(app.clipboard().mimeData().data('x-kde-passwordManagerHint')), b'secret')
            app.clipboard().setText('Unrelated new clipboard text')
            window.lease.clear()
            self.assertEqual(app.clipboard().text(), 'Unrelated new clipboard text')
            window.present(); app.processEvents()
            window.fields[0].setText(PASS)
            self.click(window, 'Unlock')
            self.click(window, 'Manage')
            self.click(window, ENTRY['name'])
            window.fields[0].setText('Renamed dummy')
            self.click(window, 'Save password')
            self.assertEqual(store.entries[0]['password'], ENTRY['password'])
            # Idle lock also wipes a partially entered unlock field.
            window.last_activity = time.monotonic() - 301
            window.tick()
            self.assertIsNone(store.key)
            window.fields[0].setText('partial secret')
            window.last_activity = time.monotonic() - 301; window.tick()
            self.assertEqual(window.fields[0].text(), '')
            # Expiry clears this helper's clipboard data, without a real two-minute wait.
            window.lease.copy('dummy expiry'); window.lease.deadline = time.monotonic() - 1
            window.tick()
            self.assertEqual(app.clipboard().text(), '')
            window.shutdown()


class IntegrationTests(unittest.TestCase):
    def test_compatibility_guard_on_actual_supplied_source(self):
        import compatibility
        reference = ast.parse((ROOT/'work/window-original.py').read_text())
        cls = next(n for n in reference.body if isinstance(n,ast.ClassDef) and n.name=='VirtualKeyboard')
        compatibility.check_privacy_methods(cls)
        cls.body = [n for n in cls.body if getattr(n, 'name', '') != 'emit_key']
        with self.assertRaises(ValueError):
            compatibility.check_privacy_methods(cls)

    def test_button_geometry_and_privacy_restoration(self):
        from integration import install_patches
        class Button:
            def __init__(self,label=''): self.label=label; self.sensitive=True
            def set_can_focus(self,x): pass
            def set_tooltip_text(self,x): pass
            def get_accessible(self): return self
            def set_name(self,x): pass
            def connect(self,event,callback,window): self.callback=callback; self.window=window
            def set_label(self,x): self.label=x
            def set_sensitive(self,x): self.sensitive=x
            def get_style_context(self): return self
            def remove_class(self,x): pass
        class Keyboard:
            def create_row(self,*args): pass
            def track_current_word(self,*args): self.current_word += 'ordinary'
            def update_suggestions(self): self.suggestion_buttons[0].set_label('ordinary')
            def enable_gesture_typing(self,**kw): self.gesture_controller='controller'; self.enabled=True
            def disable_gesture_typing(self,**kw): self.gesture_controller=None; self.gesture_enabled=False
            def stop_key_repeat(self): pass
            def reset_modifiers(self): pass
            def clear_suggestion_override(self,**kw): self.suggestion_override=None
        callbacks=[]
        module=types.SimpleNamespace(Gtk=types.SimpleNamespace(Button=Button),
                                     GLib=types.SimpleNamespace(timeout_add=lambda ms, fn:callbacks.append(fn)),
                                     VirtualKeyboard=Keyboard)
        install_patches(module)
        keyboard=Keyboard(); keyboard.gesture_enabled=True; keyboard.current_word='old'
        keyboard.suggestion_buttons=[Button('old')]
        keyboard.gesture_controller='oldcontroller'
        attachments=[]
        grid=types.SimpleNamespace(attach=lambda *args: attachments.append(args))
        import compatibility
        keyboard.create_row(grid,3,compatibility.EXPECTED_ROWS[3])
        self.assertEqual(attachments[0][1:],(28,3,2,1))
        button=attachments[0][0]
        class Child:
            state=None
            stdout=types.SimpleNamespace(fileno=lambda:123, read=lambda n:b'READY\n',close=lambda:None)
            def poll(self): return self.state
        child=Child()
        with patch('integration.subprocess.Popen',return_value=child),patch('integration.os.set_blocking'):
            button.callback(button, keyboard)
        self.assertTrue(keyboard._local_vault_private)
        self.assertTrue(keyboard.gesture_enabled)
        self.assertIsNone(keyboard.gesture_controller)
        keyboard.track_current_word('secret')
        self.assertEqual(keyboard.current_word,'')
        self.assertEqual(keyboard.suggestion_buttons[0].label,' ')
        self.assertTrue(callbacks[0]())
        child.state=0
        self.assertFalse(callbacks[0]())
        self.assertFalse(keyboard._local_vault_private)
        self.assertEqual(keyboard.gesture_controller,'controller')
        keyboard.track_current_word('x')
        self.assertEqual(keyboard.current_word,'ordinary')


class InstallerTests(unittest.TestCase):
    def test_install_repeat_conflict_and_undo(self):
        installer=ROOT/'deliverables/vboard-local-vault-r1.sh'
        body=installer.read_text().split("<<'VBOARD_LOCAL_VAULT_PY'\n",1)[1].rsplit('\nVBOARD_LOCAL_VAULT_PY',1)[0]
        with tempfile.TemporaryDirectory() as td:
            with patch.object(sys,'argv',[str(installer),str(installer),'--install']),patch('os.geteuid',return_value=1000),patch('pathlib.Path.home',return_value=Path(td)):
                ns={'__name__':'installer_test'}
                exec(compile(body,str(installer),'exec'), ns)
                # Actual compatibility privacy check is separately exercised above.
                ns['FILES']['compatibility.py']='def check_source(): pass\n'
                self.assertEqual(ns['main'](),0)
                target=ns['TARGET']; desktop=ns['DESKTOP']
                self.assertIn('/usr/bin/bash',desktop.read_text())
                self.assertIn(' --run',desktop.read_text())
                self.assertEqual(ns['main'](),0)
                p=target/'launcher.py'; expected=p.read_bytes(); p.write_text('different')
                with self.assertRaises(ValueError): ns['main']()
                self.assertEqual(p.read_text(),'different')
                p.write_bytes(expected)
                data=target/'data'; data.mkdir(); (data/'vault.json').write_text('preserve encrypted data')
                ns['MODE']='--uninstall'
                self.assertEqual(ns['main'](),0)
                self.assertFalse(desktop.exists())
                self.assertEqual((data/'vault.json').read_text(),'preserve encrypted data')


if __name__=='__main__':
    unittest.main(verbosity=2)
