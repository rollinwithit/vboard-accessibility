"""Separate Qt process: the GTK keyboard remains usable during every prompt."""
import os
from pathlib import Path
import resource
import signal
import sys
import time
from PySide6.QtCore import QByteArray, QEvent, QMimeData, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLabel,
                              QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)
from vault_store import Store, VaultError, MAX_ENTRIES

CLIP_SECONDS = 120
IDLE_SECONDS = 300
SESSION_SECONDS = 4 * 60 * 60
WAKE = False
STOP = False


def elapsed_time():
    # Linux boot-time clock counts suspend time and ignores wall-clock changes.
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def report_state(state):
    try:
        print(state, flush=True)  # Only fixed control messages, never passwords.
    except (BrokenPipeError, OSError):
        pass


class SecretField(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setMaxLength(4096)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setInputMethodHints(Qt.InputMethodHint.ImhSensitiveData |
                                 Qt.InputMethodHint.ImhNoPredictiveText |
                                 Qt.InputMethodHint.ImhNoAutoUppercase)


class ClipboardLease:
    def __init__(self, clipboard):
        self.clipboard = clipboard
        self.mime = None
        self.deadline = 0

    def copy(self, password):
        self.clear()
        mime = QMimeData()
        mime.setText(password)
        # Convention used by KDE/KeePassXC; other clipboard managers may ignore it.
        mime.setData('x-kde-passwordManagerHint', QByteArray(b'secret'))
        mime.setData('application/x-copyq-secret', QByteArray(b'1'))
        self.mime = mime
        self.deadline = elapsed_time() + CLIP_SECONDS
        self.clipboard.setMimeData(mime)

    def clear(self):
        # Object identity avoids reading/comparing a replacement clipboard's text.
        if self.mime is not None and self.clipboard.mimeData() is self.mime:
            self.clipboard.clear()
        self.mime = None
        self.deadline = 0


class VaultWindow(QWidget):
    def __init__(self, app, store, parent_pid=None):
        super().__init__()
        self.app, self.store, self.parent_pid = app, store, parent_pid
        self.lease = ClipboardLease(app.clipboard())
        self.last_activity = elapsed_time()
        self.session_deadline = 0
        self.restore_mode = False
        self.fields = []
        self.closing = False
        self.setWindowTitle('Vboard — Local Passwords')
        self.setMinimumWidth(430)
        self.resize(520, 650)
        self.setStyleSheet("""
            QWidget { font-size: 18px; }
            QPushButton { min-height: 48px; padding: 6px 12px; }
            QLineEdit { min-height: 42px; padding: 4px 8px; }
            QCheckBox { min-height: 42px; }
            QCheckBox::indicator { width: 26px; height: 26px; }
            QLabel#title { font-size: 25px; font-weight: bold; }
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self.scroll)
        self.session_label = QLabel()
        self.session_label.setTextFormat(Qt.TextFormat.PlainText)
        self.session_label.setWordWrap(True)
        outer.addWidget(self.session_label)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        outer.addWidget(self.status)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(250)
        app.installEventFilter(self)
        self.lock_screen()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            # Consume an expired session's click before a stale button can copy.
            if self.expire_session():
                return True
            self.last_activity = elapsed_time()
        return False

    def page(self, title, explanation):
        for field in self.fields:
            field.clear()
        self.fields = []
        old = self.scroll.takeWidget()
        if old is not None:
            old.hide()
            old.deleteLater()
        content = QWidget()
        self.body = QVBoxLayout(content)
        self.body.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName('title')
        self.body.addWidget(heading)
        self.text(explanation)
        self.scroll.setWidget(content)
        self.status.setText('')
        self.last_activity = elapsed_time()

    def text(self, value):
        label = QLabel(value)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        self.body.addWidget(label)
        return label

    def button(self, label, callback, layout=None):
        button = QPushButton(label.replace('&', '&&'))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(callback)
        (layout or self.body).addWidget(button)
        return button

    def field(self, label, secret=True, value=''):
        self.text(label)
        field = SecretField() if secret else QLineEdit()
        if not secret:
            field.setMaxLength(64)
        field.setAccessibleName(label)
        field.setText(value)
        self.fields.append(field)
        self.body.addWidget(field)
        return field

    def perform(self, action):
        try:
            action()
        except VaultError as exc:
            self.status.setText(str(exc))
        except OSError:
            self.status.setText('Could not read or save the vault. Check free space and file permissions.')

    def lock_screen(self, note=''):
        self.session_deadline = 0
        self.store.lock()
        self.refresh_session_label()
        creating = not self.store.exists() and not self.restore_mode
        self.page('Create your local vault' if creating else 'Unlock local passwords',
                  'Choose a separate passphrase of at least 12 characters. Several memorable words work well. '
                  'Keep a safe copy: there is no passphrase recovery.' if creating else
                  ('Enter the passphrase used by the previous backup. Restoring replaces the current vault; '
                   'a separate encrypted copy of the current file is kept.' if self.restore_mode else
                   'Enter your separate vault passphrase using Vboard.'))
        password = self.field('Vault passphrase')
        confirm = self.field('Repeat passphrase') if creating else None
        keep_unlocked = QCheckBox('Keep unlocked for 4 hours')
        keep_unlocked.setChecked(True)
        keep_unlocked.setAccessibleName('Keep unlocked for 4 hours')
        keep_unlocked.setToolTip('PW opens without a passphrase during these four hours. Lock now ends the session.')
        self.body.addWidget(keep_unlocked)
        def unlock():
            value = password.text()
            repeated = confirm.text() if confirm is not None else None
            keep_session = keep_unlocked.isChecked()
            password.clear()
            if confirm is not None:
                confirm.clear()
            def action():
                if creating:
                    if value != repeated:
                        raise VaultError('The two passphrases did not match. Please try again.')
                    self.store.create(value)
                elif self.restore_mode:
                    self.store.restore_previous(value)
                    self.restore_mode = False
                else:
                    self.store.unlock(value)
                self.session_deadline = elapsed_time() + SESSION_SECONDS if keep_session else 0
                self.refresh_session_label()
                self.list_screen()
            self.perform(action)
        self.button('Create vault' if creating else ('Restore backup' if self.restore_mode else 'Unlock'), unlock)
        password.returnPressed.connect(unlock if confirm is None else confirm.setFocus)
        if confirm is not None:
            confirm.returnPressed.connect(unlock)
        if self.restore_mode:
            self.button('Cancel restore', self.cancel_restore)
        elif self.store.backup.exists():
            self.button('Recover previous saved version…', self.restore_screen)
        self.button('Close and clear copied password', self.shutdown)
        self.body.addStretch()
        self.status.setText(note)
        password.setFocus()

    def cancel_restore(self):
        self.restore_mode = False
        self.lock_screen()

    def restore_screen(self):
        self.lease.clear()
        self.restore_mode = True
        self.lock_screen()

    def list_screen(self, manage=False):
        self.page('Manage passwords' if manage else 'Choose a password',
                  'Choose an entry to edit it.' if manage else
                  ('One click copies it for 2 minutes. Click the destination and paste. PW reopens this list until the four-hour session ends.'
                   if self.session_deadline else
                   'One click copies it for 2 minutes and locks this vault. Then click the destination and paste.'))
        if not self.store.entries:
            self.text('No passwords saved yet. Start with a dummy entry to test copying and pasting.')
        for index, entry in enumerate(self.store.entries):
            if manage:
                self.button(entry['name'], lambda checked=False, i=index: self.edit_screen(i))
            else:
                self.button(entry['name'], lambda checked=False, i=index: self.copy_entry(i))
        row = QHBoxLayout()
        self.body.addLayout(row)
        if len(self.store.entries) < MAX_ENTRIES:
            self.button('Add password', lambda: self.edit_screen(None), row)
        self.button('Back' if manage else 'Manage', lambda: self.list_screen(not manage), row)
        if manage:
            self.button('Change vault passphrase', self.change_screen)
        if self.session_deadline:
            controls = QHBoxLayout()
            self.body.addLayout(controls)
            self.button('Hide', self.hide, controls)
            self.button('Lock now', self.shutdown, controls)
        else:
            self.button('Lock and close', self.shutdown)
        self.body.addStretch()

    def edit_screen(self, index):
        self.page('Add password' if index is None else 'Edit password',
                  'Use a short name, such as “Vaultwarden”. Passwords stay hidden.' +
                  (' Leave the password field empty to keep its current value.' if index is not None else ''))
        name = self.field('Name', secret=False, value='' if index is None else self.store.entries[index]['name'])
        password = self.field('Password')
        def paste():
            password.setText(self.app.clipboard().text())
            password.setFocus()
        self.button('Paste password into this field', paste)
        def save():
            entry = {'name': name.text().strip(), 'password': password.text()}
            if index is not None and not entry['password']:
                entry['password'] = self.store.entries[index]['password']
            entries = [dict(item) for item in self.store.entries]
            if index is None:
                entries.append(entry)
            else:
                entries[index] = entry
            def action():
                self.store.save(entries)
                self.list_screen()
                self.status.setText('Saved locally. The previous saved version is backed up, encrypted.')
            self.perform(action)
        self.button('Save password', save)
        if index is not None:
            self.button('Delete this entry…', lambda: self.delete_screen(index))
        self.button('Cancel', self.list_screen)
        self.body.addStretch()
        name.setFocus()

    def delete_screen(self, index):
        name = self.store.entries[index]['name']
        self.page('Delete this entry?', name + ' will be removed from the current vault. '
                  'Its previous encrypted version remains in the backup until the next save.')
        def remove():
            def action():
                self.store.save([item for i, item in enumerate(self.store.entries) if i != index])
                self.list_screen()
            self.perform(action)
        self.button('Delete entry', remove)
        self.button('Keep entry', self.list_screen)
        self.body.addStretch()

    def change_screen(self):
        self.page('Change vault passphrase',
                  'At least 12 characters. The backup made by this change still uses your old passphrase.')
        password = self.field('New passphrase')
        confirm = self.field('Repeat new passphrase')
        def change():
            value, repeated = password.text(), confirm.text()
            password.clear()
            confirm.clear()
            def action():
                if value != repeated:
                    raise VaultError('The two passphrases did not match. Please try again.')
                self.store.change_passphrase(value)
                self.list_screen()
                self.status.setText('Passphrase changed. Remember that the previous backup uses the old one.')
            self.perform(action)
        self.button('Save new passphrase', change)
        self.button('Cancel', self.list_screen)
        self.body.addStretch()
        password.setFocus()

    def copy_entry(self, index):
        if self.expire_session() or self.store.key is None:
            return
        self.lease.copy(self.store.entries[index]['password'])
        if self.session_deadline:
            self.status.setText('Copied. Paste within 2 minutes. PW reopens this list during the session.')
        else:
            self.lock_screen('Copied. Paste within 2 minutes. The vault is locked.')
        self.hide()

    def present(self):
        self.expire_session()
        report_state('PRIVATE')
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if self.fields:
            self.fields[0].setFocus()

    def hideEvent(self, event):
        report_state('IDLE')
        super().hideEvent(event)

    def refresh_session_label(self):
        if self.session_deadline:
            remaining = max(0, int(self.session_deadline - elapsed_time() + 0.999))
            hours, rest = divmod(remaining, 3600)
            minutes, seconds = divmod(rest, 60)
            self.session_label.setText(f'Unlocked — {hours}:{minutes:02d}:{seconds:02d} remaining')
            self.session_label.show()
        else:
            self.session_label.clear()
            self.session_label.hide()

    def expire_session(self):
        if self.session_deadline and elapsed_time() >= self.session_deadline:
            self.lease.clear()
            self.lock_screen('The 4-hour session ended. Enter your passphrase to unlock again.')
            return True
        return False

    def tick(self):
        global WAKE, STOP
        if STOP or (self.parent_pid is not None and os.getppid() != self.parent_pid):
            self.shutdown()
            return
        self.expire_session()
        if WAKE:
            WAKE = False
            self.present()
        now = elapsed_time()
        if self.lease.deadline and now >= self.lease.deadline:
            self.lease.clear()
            self.status.setText('The copied password has expired.' +
                                (' Choose a password to copy again.' if self.store.key is not None else ' Unlock to copy again.'))
        if not self.session_deadline and (self.store.key is not None or any(field.text() for field in self.fields)) and now - self.last_activity >= IDLE_SECONDS:
            self.lease.clear()
            self.lock_screen('Locked after 5 minutes without a click or keystroke.')
        self.refresh_session_label()
        if not self.isVisible() and self.store.key is None and not self.lease.deadline:
            self.shutdown()

    def shutdown(self):
        if self.closing:
            return
        self.closing = True
        self.session_deadline = 0
        self.timer.stop()
        self.lease.clear()
        for field in self.fields:
            field.clear()
        self.store.close()
        self.hide()
        self.app.quit()

    def closeEvent(self, event):
        self.shutdown()
        event.accept()


def main():
    global WAKE, STOP
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    app = QApplication(['vboard-local-vault'])
    app.setApplicationName('Vboard Local Passwords')
    app.setQuitOnLastWindowClosed(False)
    app.setDesktopFileName('vboard-local-vault')
    def wake(signum, frame):
        global WAKE
        WAKE = True
    def stop(signum, frame):
        global STOP
        STOP = True
    signal.signal(signal.SIGUSR1, wake)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    store = Store(Path.home() / '.local/share/vboard-local-vault/data')
    parent = int(sys.argv[1]) if len(sys.argv) == 2 else None
    window = VaultWindow(app, store, parent)
    def exception_hook(kind, value, traceback):
        # No exception repr/traceback: Qt callbacks can hold password variables.
        window.lease.clear()
        window.lock_screen('An unexpected error occurred. The vault was locked; try again.')
        window.present()
    sys.excepthook = exception_hook
    app.aboutToQuit.connect(store.close)
    window.present()
    print('READY', flush=True)  # Parent control message; never contains secrets.
    return app.exec()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, VaultError):
        print('Local vault could not start. Check permissions or close an already-open vault.', file=sys.stderr)
        raise SystemExit(1)
