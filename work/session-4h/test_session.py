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

    def unlock(self, keep=None):
        self.window.fields[0].setText(PASS)
        checkbox = self.window.scroll.widget().findChild(QCheckBox)
        self.assertTrue(checkbox.isChecked())
        self.assertEqual(checkbox.text(), 'Keep unlocked for 4 hours')
        if keep is not None: checkbox.setChecked(keep)
        self.click('Unlock')

    def test_session_copy_hide_reopen_clipboard_independent(self):
        self.unlock()
        deadline=self.window.session_deadline
        self.assertEqual(deadline,self.now+14400)
        self.assertIn('4:00:00',self.window.session_label.text())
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
        # Five-minute idle locking must not cut short the selected four hours.
        self.now += 601; self.window.tick(); self.assertIsNotNone(self.store.key)
        self.now = deadline - 3*3600 + 1
        self.window.tick(); self.assertIsNotNone(self.store.key)
        self.assertIn('2:59:59', self.window.session_label.text())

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
        self.assertTrue(window2.scroll.widget().findChild(QCheckBox).isChecked())
        window2.shutdown()

    def test_screen_layout(self):
        self.window.grab().save(str(HERE/'unlock-preview.png'))
        self.unlock()
        self.store.save([{'name':n,'password':'dummy'} for n in ('Vaultwarden','Desktop wallet','Server access','Backup account')])
        self.window.list_screen(); app.processEvents()
        self.assertEqual(self.window.scroll.verticalScrollBar().maximum(),0)
        self.window.grab().save(str(HERE/'session-preview.png'))

    def test_default_restored_after_one_copy_opt_out(self):
        self.unlock(False); self.click(ENTRY['name'])
        self.window.present()
        self.assertTrue(self.window.scroll.widget().findChild(QCheckBox).isChecked())
        self.unlock()
        self.assertEqual(self.window.session_deadline, self.now+14400)

    def test_failed_unlock_does_not_start_session(self):
        self.window.fields[0].setText('incorrect dummy passphrase')
        self.click('Unlock')
        self.assertEqual(self.window.session_deadline, 0)
        self.assertIsNone(self.store.key)
        self.assertTrue(self.window.scroll.widget().findChild(QCheckBox).isChecked())

    def test_recovery_defaults_checked_and_can_unlock_for_four_hours(self):
        self.window.restore_screen()
        self.assertTrue(self.window.scroll.widget().findChild(QCheckBox).isChecked())
        self.window.fields[0].setText(PASS)
        self.click('Restore backup')
        self.assertEqual(self.window.session_deadline, self.now+14400)
        self.assertIsNotNone(self.store.key)

    def test_new_vault_defaults_checked_but_keeps_twelve_character_minimum(self):
        with tempfile.TemporaryDirectory() as temp:
            store2 = Store(Path(temp))
            w = ui.VaultWindow(app, store2)
            try:
                self.assertTrue(w.scroll.widget().findChild(QCheckBox).isChecked())
                self.assertEqual(len(w.fields), 2)
                for field in w.fields: field.setText('short')
                button = next(b for b in w.scroll.widget().findChildren(QPushButton) if b.text()=='Create vault')
                button.click()
                self.assertIsNone(store2.key)
                self.assertEqual(w.session_deadline, 0)
                self.assertIn('12', w.status.text())
                for field in w.fields: field.setText(PASS)
                button.click()
                self.assertIsNotNone(store2.key)
                self.assertEqual(w.session_deadline, self.now+14400)
            finally:
                w.shutdown()


if __name__ == '__main__': unittest.main(verbosity=2)
