#!/usr/bin/env bash
# Vboard Local Vault revision 2. Run as your desktop user; no sudo or package downloads.
# Usage: bash vboard-local-vault-r2.sh --install | --check | --run | --uninstall | --notes
# This is a readable, self-contained installer. Embedded source is below.
# New program: $HOME/.local/share/vboard-local-vault/
# New menu entry: $HOME/.local/share/applications/vboard-local-vault.desktop
# Encrypted data: $HOME/.local/share/vboard-local-vault/data/
# Undo: quit new Vboard, use Vboard - Wide Shift, run --uninstall (keeps data).
set -euo pipefail
exec python3 -B - "$0" "${1:---help}" <<'VBOARD_LOCAL_VAULT_PY'
import os
from pathlib import Path
import subprocess
import sys

SOURCE = Path(sys.argv[1]).resolve()
MODE = sys.argv[2]
TARGET = Path.home() / '.local/share/vboard-local-vault'
DESKTOP = Path.home() / '.local/share/applications/vboard-local-vault.desktop'
FILES = {
'compatibility.py': r'''import ast
import configparser
import importlib.util
import json
import os
from pathlib import Path
import sys


ROOT = Path('/usr/share/vboard')

PACKAGE = ROOT / 'vboard'

EXPECTED_CREATE_ROW = 'def create_row(self, grid, row_index, keys):\n    col = 0\n\n    for key_event in keys:\n        button = Gtk.Button(label=self.get_button_label(key_event))\n        button.add_events(\n            Gdk.EventMask.BUTTON_PRESS_MASK\n            | Gdk.EventMask.BUTTON_RELEASE_MASK\n            | Gdk.EventMask.POINTER_MOTION_MASK\n        )\n        button.connect("button-press-event", self.on_key_button_press_event, key_event)\n        button.connect("motion-notify-event", self.on_key_button_motion_event, key_event)\n        button.connect("button-release-event", self.on_key_button_release_event, key_event)\n        self.key_buttons[key_event] = button\n        if key_event in self.modifiers:\n            self.modifier_buttons[key_event] = button\n\n        width = KEY_WIDTHS.get(key_event, 2)\n\n        grid.attach(button, col, row_index, width, 1)\n        col += width'

EXPECTED_ROWS = [
    ['`', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', 'Backspace'],
    ['Tab', 'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '[', ']', '\\'],
    ['CapsLock', 'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ';', "'", 'Enter'],
    ['Shift_L', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'Shift_R', '↑'],
    ['Ctrl_L', 'Super_L', 'Alt_L', 'Space', 'Alt_R', 'Super_R', 'Ctrl_R', '←', '↓', '→'],
]

def check_source():
    tree = ast.parse((PACKAGE / 'constants.py').read_text(encoding='utf-8'))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('VERSION', 'KEY_WIDTHS'):
                    values[target.id] = ast.literal_eval(node.value)
    if values.get('VERSION') != '2.7.0':
        raise ValueError('This revision was checked against Vboard 2.7.0. Send the new version for review.')
    widths = values['KEY_WIDTHS']
    if widths.get('Shift_L') != 2:
        raise ValueError('The installed left Shift width has changed; no adjustment was made.')
    tree = ast.parse((PACKAGE / 'window.py').read_text(encoding='utf-8'))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'VirtualKeyboard')
    method = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == 'create_row')
    # Parse both trees here: ast.dump formatting changes between Python versions.
    # Keep the source compatibility check without a cross-version fingerprint.
    expected_method = ast.parse(EXPECTED_CREATE_ROW).body[0]
    if ast.dump(method, include_attributes=False) != ast.dump(expected_method, include_attributes=False):
        raise ValueError(
            'The installed create_row function differs from the supplied reference '
            f'(Python {sys.version.split()[0]}). No files were changed; send window.py for review.'
        )
    config = configparser.ConfigParser()
    config.read(Path.home() / '.config/vboard/settings.conf')
    if config.get('DEFAULT', 'keyboard_layout', fallback='en') != 'en':
        raise ValueError('Select English (US) in Vboard first; this revision matches your English screenshot.')
    effective = None
    for directory in (PACKAGE / 'layouts', Path.home() / '.config/vboard/layouts'):
        if directory.is_dir():
            for filename in sorted(directory.glob('*.json')):
                try:
                    layout = json.loads(filename.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if isinstance(layout, dict) and layout.get('id') == 'en':
                    effective = layout
    if effective is None or effective.get('rows') != EXPECTED_ROWS:
        raise ValueError('The English key arrangement differs from the one reviewed; no adjustment was made.')
    def positions(width_map):
        result = {}
        row_ends = []
        for row_index, row in enumerate(EXPECTED_ROWS):
            column = 0
            for key in row:
                width = width_map.get(key, 2)
                result[key] = (column, row_index, width)
                column += width
            row_ends.append(column)
        return result, max(row_ends)
    before, old_width = positions(widths)
    after, new_width = positions({**widths, 'Shift_L': 4})
    if (before['↑'][0], after['↑'][0], after['↓'][0], old_width, new_width) != (24, 26, 26, 30, 30):
        raise ValueError('The installed key widths differ from the reviewed geometry.')
    check_privacy_methods(klass)
    for module in ('cryptography', 'PySide6'):
        if importlib.util.find_spec(module) is None:
            raise ValueError(f'Missing Python dependency: {module}. No packages were installed.')
    print('Checked: Vboard 2.7.0; Shift width 4; aligned arrows; PW slot; privacy hooks; dependencies.', flush=True)

EXPECTED_PRIVACY = {'enable_gesture_typing': 'def enable_gesture_typing(self, sync_controls=True, save=True):\n    if self.gesture_controller is None:\n        gesture_module = importlib.import_module(f"{__package__}.gesture")\n        self.gesture_controller = gesture_module.GestureTypingController(\n            self,\n            self.grid_overlay,\n        )\n        self.gesture_controller.refresh_layout_cache()\n        self.gesture_controller.queue_overlay_draw()\n    self.gesture_controller.set_visual_feedback_enabled(\n        self.gesture_visual_feedback_enabled\n    )\n\n    self.gesture_enabled = True\n    if sync_controls:\n        self.sync_gesture_controls()\n        self.sync_visual_feedback_controls()\n    if save:\n        self.save_settings()', 'disable_gesture_typing': 'def disable_gesture_typing(self, sync_controls=True, save=True):\n    had_gesture_commit = (\n        self.gesture_controller is not None and self.gesture_controller.has_committed_text()\n    )\n\n    if self.gesture_controller is not None:\n        self.gesture_controller.destroy()\n        self.gesture_controller = None\n\n    self.gesture_enabled = False\n    if had_gesture_commit:\n        self.suggestion_override = None\n        self.update_suggestions()\n\n    sys.modules.pop(f"{__package__}.gesture", None)\n    if sync_controls:\n        self.sync_gesture_controls()\n        self.sync_visual_feedback_controls()\n    if save:\n        self.save_settings()', 'on_key_button_press_event': 'def on_key_button_press_event(self, widget, event, key_event):\n    if event.type in (Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS):\n        return True\n\n    self.stop_key_repeat()\n    self.clear_suggestion_override(update=False)\n\n    if event.button == 3:\n        if key_event not in self.modifiers:\n            self.emit_shifted_key(key_event)\n        return True\n\n    if event.button != 1:\n        return False\n\n    if key_event == "CapsLock":\n        self.toggle_caps_lock()\n        self.reset_modifiers()\n        return False\n\n    if key_event in self.modifiers:\n        self.update_modifier(key_event, not self.modifiers[key_event])\n\n        if self.modifiers["Shift_L"] and self.modifiers["Shift_R"]:\n            self.update_modifier("Shift_L", False)\n            self.update_modifier("Shift_R", False)\n\n        self.update_key_labels()\n        return False\n\n    if self.gesture_controller is not None and self.gesture_controller.handle_key_press(\n        widget,\n        event,\n        key_event,\n    ):\n        return False\n\n    self.emit_key(key_event)\n    self.delay_source = GLib.timeout_add(400, self.start_repeat, key_event)\n    return False', 'on_key_button_motion_event': 'def on_key_button_motion_event(self, widget, event, key_event):\n    if self.gesture_controller is not None:\n        self.gesture_controller.handle_key_motion(widget, event)\n    return False', 'on_key_button_release_event': 'def on_key_button_release_event(self, widget, event, key_event):\n    if event.button != 1:\n        return False\n\n    if self.gesture_controller is not None and self.gesture_controller.handle_key_release(\n        widget,\n        event,\n        key_event,\n    ):\n        return False\n\n    self.stop_key_repeat()\n    return False', 'emit_key': 'def emit_key(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    if self.gesture_controller is not None:\n        self.gesture_controller.note_non_gesture_key()\n    self.track_current_word(key_event, active_modifiers)\n    self.backend.emit_key(key_event, active_modifiers)\n    self.reset_modifiers()', 'track_current_word': 'def track_current_word(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    self.clear_suggestion_override(update=False)\n\n    if not self.text_prediction_enabled:\n        self.current_word = ""\n        return\n\n    if self.has_active_command_modifier(active_modifiers):\n        self.current_word = ""\n        self.update_suggestions()\n        return\n\n    if key_event == "Backspace":\n        self.current_word = self.current_word[:-1]\n        self.update_suggestions()\n        return\n\n    if key_event in {"Space", "Tab", "Enter", "Esc", "CapsLock", "←", "→", "↑", "↓"}:\n        self.current_word = ""\n        self.update_suggestions()\n        return\n\n    typed_char = self.key_event_to_character(key_event, active_modifiers)\n    if typed_char and all(char.isalpha() or char in {"\'", "-"} for char in typed_char):\n        self.current_word += typed_char\n    else:\n        self.current_word = ""\n\n    self.update_suggestions()', 'update_suggestions': 'def update_suggestions(self):\n    if not self.text_prediction_enabled:\n        suggestions = []\n    elif self.suggestion_override is not None:\n        suggestions = self.suggestion_override\n    else:\n        suggestions = self.suggestion_engine.get_suggestions(\n            self.current_word,\n            SUGGESTION_LIMIT,\n        )\n\n    for index, button in enumerate(self.suggestion_buttons):\n        style_context = button.get_style_context()\n        if index < len(suggestions):\n            label = suggestions[index]\n            if self.suggestion_override is None:\n                label = self.apply_suggestion_case(label)\n            button.set_label(label)\n            button.set_sensitive(True)\n            style_context.add_class("has-suggestion")\n        else:\n            button.set_label(" ")\n            button.set_sensitive(False)\n            style_context.remove_class("has-suggestion")\n        button.show()\n\n    self.suggestion_revealer.set_reveal_child(self.text_prediction_enabled)'}


def check_privacy_methods(klass):
    methods = {n.name:n for n in klass.body if isinstance(n, ast.FunctionDef)}
    for name, expected_source in EXPECTED_PRIVACY.items():
        expected = ast.parse(expected_source).body[0]
        actual = methods.get(name)
        if actual is None or ast.dump(actual, include_attributes=False) != ast.dump(expected, include_attributes=False):
            raise ValueError(f'Vboard {name} has changed. No files were changed; send window.py for review.')
''',
'launcher.py': r'''import sys
from compatibility import check_source, ROOT

def main():
    check_source()
    sys.path.insert(0, str(ROOT))
    sys.argv = ['/usr/bin/vboard']
    from vboard import main as vboard_main
    from vboard import window
    from vboard.constants import KEY_WIDTHS
    if window.KEY_WIDTHS is not KEY_WIDTHS:
        raise ValueError('Vboard uses a different width table; no adjustment made.')
    KEY_WIDTHS['Shift_L'] = 4
    from integration import install_patches
    cleanup = install_patches(window)
    try:
        return vboard_main()
    finally:
        cleanup()

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f'Vboard Local Vault: {exc}', file=sys.stderr)
        raise SystemExit(1)
''',
'integration.py': r'''"""In-process Vboard patch; installed package files are never modified."""
import os
from pathlib import Path
import signal
import subprocess
import sys


def install_patches(window_module):
    Gtk, GLib = window_module.Gtk, window_module.GLib
    cls = window_module.VirtualKeyboard
    original_row = cls.create_row
    original_track = cls.track_current_word
    original_suggest = cls.update_suggestions
    original_enable = cls.enable_gesture_typing
    children = []

    def private(window):
        return getattr(window, '_local_vault_private', False)

    def track(window, *args, **kwargs):
        if private(window):
            window.current_word = ''
            window.suggestion_override = None
            return
        return original_track(window, *args, **kwargs)

    def suggest(window):
        if private(window):
            window.current_word = ''
            window.suggestion_override = None
            for button in window.suggestion_buttons:
                button.set_label(' ')
                button.set_sensitive(False)
                button.get_style_context().remove_class('has-suggestion')
            return
        return original_suggest(window)

    def enable(window, sync_controls=True, save=True):
        if private(window):
            # Remember the user's preference, but do not create a gesture buffer.
            window.gesture_enabled = True
            if sync_controls:
                window.sync_gesture_controls()
                window.sync_visual_feedback_controls()
            if save:
                window.save_settings()
            return
        return original_enable(window, sync_controls=sync_controls, save=save)

    def finish(window):
        window._local_vault_private = False
        window._local_vault_process = None
        window.current_word = ''
        window.suggestion_override = None
        if window.gesture_enabled:
            original_enable(window, sync_controls=False, save=False)
        window.update_suggestions()

    def error(window):
        dialog = Gtk.MessageDialog(transient_for=window, modal=False,
                                   message_type=Gtk.MessageType.ERROR,
                                   buttons=Gtk.ButtonsType.CLOSE,
                                   text='The local password window could not start.')
        dialog.format_secondary_text('Your keyboard is still available. Try closing any existing vault window, then press PW again.')
        dialog.connect('response', lambda widget, response: widget.destroy())
        dialog.show_all()

    def open_vault(button, window):
        window.stop_key_repeat()
        window.reset_modifiers()
        child = getattr(window, '_local_vault_process', None)
        if child is not None and child.poll() is None:
            # Signal handler is installed before the first window appears.
            # Do not signal during startup, when SIGUSR1 would terminate Python.
            if getattr(window, '_local_vault_ready', False):
                try:
                    child.send_signal(signal.SIGUSR1)
                except ProcessLookupError:
                    pass
            return
        window._local_vault_private = True
        window._local_vault_ready = False
        gesture_preference = window.gesture_enabled
        window.disable_gesture_typing(sync_controls=False, save=False)
        window.gesture_enabled = gesture_preference
        window.current_word = ''
        window.clear_suggestion_override(update=False)
        window.update_suggestions()
        try:
            child = subprocess.Popen([sys.executable, '-B', str(Path(__file__).with_name('vault_ui.py')), str(os.getpid())],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, close_fds=True)
            os.set_blocking(child.stdout.fileno(), False)
            window._local_vault_process = child
            children.append(child)
        except OSError:
            finish(window)
            error(window)
            return
        def poll():
            try:
                ready = child.stdout.read(64)
            except OSError:
                ready = None
            if ready and b'READY' in ready:
                window._local_vault_ready = True
            code = child.poll()
            if code is None:
                return True
            child.stdout.close()
            if getattr(window, '_local_vault_process', None) is child:
                finish(window)
                if code != 0:
                    error(window)
            children.remove(child)
            return False
        GLib.timeout_add(200, poll)

    def row(window, grid, row_index, keys):
        original_row(window, grid, row_index, keys)
        if row_index == 3 and list(keys) == ['Shift_L', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'Shift_R', '↑']:
            button = Gtk.Button(label='PW')
            button.set_can_focus(False)
            button.set_tooltip_text('Open your local encrypted passwords')
            button.get_accessible().set_name('Local passwords')
            button.connect('clicked', open_vault, window)
            grid.attach(button, 28, 3, 2, 1)

    cls.create_row = row
    cls.track_current_word = track
    cls.update_suggestions = suggest
    cls.enable_gesture_typing = enable

    def cleanup():
        for child in children:
            if child.poll() is None:
                child.terminate()
    return cleanup
''',
'vault_store.py': r'''"""Encrypted local storage. No GUI, networking, or plaintext disk writes."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

FORMAT = 'vboard-local-vault-1'
AAD = FORMAT.encode('ascii')
MAX_FILE = 262144
MAX_ENTRIES = 12


class VaultError(Exception):
    pass


def private_directory(path):
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise VaultError('The vault directory must be a real directory owned by you.')
    os.chmod(path, 0o700)


def read_private(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise VaultError('The vault must be a regular file owned by you.')
        if st.st_mode & 0o077:
            raise VaultError('Vault permissions are too open; it must have mode 600.')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            content = stream.read(MAX_FILE + 1)
        if len(content) > MAX_FILE:
            raise VaultError('The vault file is unexpectedly large.')
        return content
    finally:
        os.close(fd)


def atomic_write(path, content):
    if Path(path).is_symlink():
        raise VaultError('Refusing to replace a symbolic link.')
    fd, temporary = tempfile.mkstemp(prefix='.encrypted-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def derive(password, salt):
    # Fixed parameters: 128 MiB memory, no attacker-controlled KDF cost.
    return bytearray(Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode('utf-8')))


def wipe(key):
    if key is not None:
        key[:] = b'\0' * len(key)


def validate_entries(entries):
    if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
        raise VaultError('Invalid vault entries.')
    names = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {'name', 'password'}:
            raise VaultError('Invalid vault entry.')
        name, password = entry['name'], entry['password']
        if not isinstance(name, str) or not 1 <= len(name) <= 64 or any(ord(c) < 32 for c in name):
            raise VaultError('Use a name of 1 to 64 characters.')
        if name.casefold() in names:
            raise VaultError('Each password needs a different name.')
        names.add(name.casefold())
        if not isinstance(password, str) or not 1 <= len(password) <= 4096:
            raise VaultError('The password must contain 1 to 4096 characters.')


def encode(key, salt, entries):
    validate_entries(entries)
    nonce = os.urandom(12)
    plain = json.dumps({'entries': entries}, ensure_ascii=False).encode('utf-8')
    cipher = AESGCM(bytes(key)).encrypt(nonce, plain, AAD)
    b64 = lambda value: base64.b64encode(value).decode('ascii')
    blob = json.dumps({'format': FORMAT, 'salt': b64(salt), 'nonce': b64(nonce),
                       'ciphertext': b64(cipher)}, sort_keys=True).encode('ascii') + b'\n'
    if len(blob) > MAX_FILE:
        raise VaultError('These entries exceed the vault size limit.')
    return blob


def decode(password, blob):
    key = None
    try:
        envelope = json.loads(blob)
        if set(envelope) != {'format', 'salt', 'nonce', 'ciphertext'} or envelope['format'] != FORMAT:
            raise ValueError()
        salt, nonce, cipher = (base64.b64decode(envelope[k], validate=True)
                               for k in ('salt', 'nonce', 'ciphertext'))
        if len(salt) != 16 or len(nonce) != 12 or len(cipher) < 16:
            raise ValueError()
        key = derive(password, salt)
        plain = AESGCM(bytes(key)).decrypt(nonce, cipher, AAD)
        payload = json.loads(plain)
        if set(payload) != {'entries'}:
            raise ValueError()
        validate_entries(payload['entries'])
        return key, salt, payload['entries']
    except (ValueError, KeyError, TypeError, InvalidTag, VaultError):
        wipe(key)
        raise VaultError('Could not unlock. Check the passphrase; the file may also be damaged.') from None


class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        private_directory(self.directory)
        self.path = self.directory / 'vault.json'
        self.backup = self.directory / 'vault.previous.json'
        self.lock_fd = os.open(self.directory / 'vault.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self.lock_fd)
            raise VaultError('The vault is already open. Use its existing window.') from None
        self.key = None
        self.salt = None
        self.entries = []
        self.revision = None

    def exists(self):
        return self.path.exists() or self.path.is_symlink()

    def create(self, password):
        if self.exists():
            raise VaultError('A vault already exists. Unlock it instead.')
        if len(password) < 12:
            raise VaultError('Use at least 12 characters; several memorable words work well.')
        self.salt = os.urandom(16)
        self.key = derive(password, self.salt)
        try:
            self.save([])
        except Exception:
            self.lock()
            raise

    def unlock(self, password):
        self.lock()
        blob = read_private(self.path)
        self.key, self.salt, self.entries = decode(password, blob)
        self.revision = hashlib.sha256(blob).digest()

    def save(self, entries):
        if self.key is None:
            raise VaultError('Unlock the vault first.')
        blob = encode(self.key, self.salt, entries)
        previous = read_private(self.path) if self.exists() else None
        actual = hashlib.sha256(previous).digest() if previous is not None else None
        if actual != self.revision:
            raise VaultError('The vault changed outside this window. Lock and unlock it before saving.')
        if previous is not None:
            atomic_write(self.backup, previous)
        atomic_write(self.path, blob)
        self.revision = hashlib.sha256(blob).digest()
        self.entries = [dict(entry) for entry in entries]

    def change_passphrase(self, password):
        if len(password) < 12:
            raise VaultError('Use at least 12 characters; several memorable words work well.')
        old_key, old_salt = self.key, self.salt
        self.salt = os.urandom(16)
        self.key = derive(password, self.salt)
        try:
            self.save(self.entries)
        except Exception:
            wipe(self.key)
            self.key, self.salt = old_key, old_salt
            raise
        wipe(old_key)

    def restore_previous(self, password):
        # Authenticate the backup BEFORE replacing anything; preserve current ciphertext.
        blob = read_private(self.backup)
        key, salt, entries = decode(password, blob)
        try:
            if self.exists():
                atomic_write(self.directory / 'vault.before-restore.json', read_private(self.path))
            atomic_write(self.path, blob)
        finally:
            wipe(key)
        self.unlock(password)

    def lock(self):
        wipe(self.key)
        self.key = None
        self.salt = None
        self.entries = []
        self.revision = None

    def close(self):
        self.lock()
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None
''',
'vault_ui.py': r'''"""Separate Qt process: the GTK keyboard remains usable during every prompt."""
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
WAKE = False
STOP = False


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
        self.deadline = time.monotonic() + CLIP_SECONDS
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
        self.last_activity = time.monotonic()
        self.restore_mode = False
        self.fields = []
        self.closing = False
        self.setWindowTitle('Vboard — Local Passwords')
        self.setMinimumWidth(430)
        self.resize(520, 600)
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
        if event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress):
            self.last_activity = time.monotonic()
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
        self.last_activity = time.monotonic()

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
        self.store.lock()
        creating = not self.store.exists() and not self.restore_mode
        self.page('Create your local vault' if creating else 'Unlock local passwords',
                  'Choose a separate passphrase of at least 12 characters. Several memorable words work well. '
                  'Keep a safe copy: there is no passphrase recovery.' if creating else
                  ('Enter the passphrase used by the previous backup. Restoring replaces the current vault; '
                   'a separate encrypted copy of the current file is kept.' if self.restore_mode else
                   'Enter your separate vault passphrase using Vboard.'))
        password = self.field('Vault passphrase')
        confirm = self.field('Repeat passphrase') if creating else None
        def unlock():
            value = password.text()
            repeated = confirm.text() if confirm is not None else None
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
                  'One click copies it for 2 minutes and locks this vault. Then click the destination and paste.')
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
        self.lease.copy(self.store.entries[index]['password'])
        self.lock_screen('Copied. Paste within 2 minutes. The vault is locked.')
        self.hide()

    def present(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if self.fields:
            self.fields[0].setFocus()

    def tick(self):
        global WAKE, STOP
        if STOP or (self.parent_pid is not None and os.getppid() != self.parent_pid):
            self.shutdown()
            return
        if WAKE:
            WAKE = False
            self.present()
        now = time.monotonic()
        if self.lease.deadline and now >= self.lease.deadline:
            self.lease.clear()
            if not self.isVisible():
                self.shutdown()
                return
            self.status.setText('The copied password has expired. Unlock to copy again.')
        if (self.store.key is not None or any(field.text() for field in self.fields)) and now - self.last_activity >= IDLE_SECONDS:
            self.lease.clear()
            self.lock_screen('Locked after 5 minutes without a click or keystroke.')

    def shutdown(self):
        if self.closing:
            return
        self.closing = True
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
''',
'README.txt': r'''Vboard Local Vault — revision 2 (revision 1 of 9 October 2026 with updated notes)

WHAT THIS ADDS
Vboard - Local Vault is a separate application-menu entry. It preserves the
working wide left Shift and aligned arrows, and adds PW in the empty position
above Right. Your existing Vboard - Wide Shift launcher stays available.

No sudo, package installation, network connection, Vaultwarden integration,
autostart change, or edits under /usr. The keyboard still saves its usual
$HOME/.config/vboard/settings.conf. Vault privacy mode does not change the
saved gesture or text-prediction preferences.

FILES
Program: $HOME/.local/share/vboard-local-vault/
  installer.sh, launcher.py, compatibility.py, integration.py,
  vault_store.py, vault_ui.py, README.txt
Menu: $HOME/.local/share/applications/vboard-local-vault.desktop
Data, created on first opening PW:
  $HOME/.local/share/vboard-local-vault/data/vault.json
  $HOME/.local/share/vboard-local-vault/data/vault.previous.json
  $HOME/.local/share/vboard-local-vault/data/vault.lock
Recovery also writes vault.before-restore.json in that data directory.
The installer prints the resolved full paths. Data files use mode 600;
the vault directory uses mode 700.

INSTALL / START (Bash scripts; run them from the repository folder in a terminal)
bash deliverables/vboard-local-vault-r2.sh --install
Use Vboard Options > Quit; X can merely hide the old keyboard.
Open application menu > Utilities > Vboard - Local Vault.
If the menu has not refreshed, launch directly:
bash "$HOME/.local/share/vboard-local-vault/installer.sh" --run

FIRST USE
1. Click PW. Create a separate passphrase (at least 12 characters; several
   memorable words are useful). Do not send your passphrase or passwords
   to anyone, including AI assistants. Keep a safe copy of the passphrase;
   it cannot be reset.
2. Use Add password to save a DUMMY entry before any real credentials.
3. Click its large name button. The vault locks and its window hides.
   Click a normal text editor and paste using Vboard Ctrl then V.
4. Verify that the dummy text is absent from clipboard history, and that
   it can no longer be pasted after two minutes. Also check that typing
   the unlock passphrase with Vboard shows no word suggestions and that
   keyboard focus stays in the password field.
5. Only after these checks, replace the dummy entry with your real entries.

DAILY USE
PW > enter vault passphrase > click a name > click the destination > paste.
The clipboard lasts 120 seconds. There is no automatic typing or submission.
Clicking PW again brings the locked window back. Closing that window clears
its copied password immediately. A hidden helper stays alive to serve the
clipboard, then exits after its timer. It does not start at login.

The unlocked vault and partially typed fields lock/clear after five minutes
without a click or keystroke in the vault window. The keyboard's suggestions
and gesture recognition are temporarily suppressed while the helper is
running, including during the clipboard interval. They resume when it exits.
This applies to this customized Vboard instance, not another keyboard or IME.

Manage lets you edit/delete entries and change the vault passphrase. During
editing, an empty password field means keep the existing password. Names
are encrypted too. Single left clicks suffice; no right click, double click,
drag, or physical shortcut is required by the vault's controls.

BACKUPS / RECOVERY
Every save keeps the previous encrypted vault as vault.previous.json.
This is one previous version, not unlimited history or a disk-failure backup.
Copy the encrypted data directory to your usual backup location for protection
against disk loss. Keep the passphrase separately; forgetting it loses access.

Recover previous saved version on the unlock screen authenticates the backup
before restoring it. Recovery preserves the current encrypted file as
vault.before-restore.json. The backup created when changing the passphrase
still uses the OLD passphrase. A later save updates the rolling backup.
Deletion is from the current vault; an older encrypted copy can remain in
backups. No secure-erasure guarantee is made, particularly on SSDs.

ENCRYPTION AND LIMITS
Uses cryptography's AES-256-GCM, random 16-byte salt and 12-byte nonce,
and scrypt with n=131072, r=8, p=1 (about 128 MiB per derivation).
The version identifier is authenticated. Parameters are fixed in code;
the file cannot request arbitrary KDF resource usage. An exclusive file
lock prevents simultaneous helpers from writing. Writes and backups use
encrypted temporary files, atomic replacement, and fsync. No plaintext
passwords are intentionally written to files, arguments, environment,
logs, or notifications. Core dumps are disabled for the vault process.

This is a small custom utility, not an independently audited password
manager. Local checks do not establish that it is free of security defects.
Encryption protects the file at rest. It cannot protect an unlocked desktop
against malware, root, or software that can capture keys/read process memory.
Python and Qt cannot promise complete erasure of all freed memory copies;
unlocked values may also reach swap or hibernation depending on your system.

Copying necessarily exposes the selected password to the desktop clipboard.
The MIME markers x-kde-passwordManagerHint=secret and
application/x-copyq-secret=1 request exclusion from compatible clipboard
histories. Other history/sync tools may ignore them. Source references:
https://github.com/keepassxreboot/keepassxc/issues/10634
https://github.com/hluk/CopyQ/blob/master/docs/security.rst
https://doc.qt.io/qt-6/qclipboard.html
https://cryptography.io/en/stable/hazmat/primitives/aead/
https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/

The timer clears the clipboard only while this helper's MIME object still
owns its contents. It does not erase text copied afterward. Expiry relies
on the running event loop and desktop clipboard implementation; a crashed,
frozen, or suspended process cannot run its timer on time. Clearing cannot
remove a copy already retained by another app, history service, or device.
Verify the dummy flow on your own desktop before saving real secrets.

ROLLBACK (in a terminal)
Quit Vboard - Local Vault with Options > Quit. Reopen Vboard - Wide Shift.
To remove the new launcher and its program files:
bash "$HOME/.local/share/vboard-local-vault/installer.sh" --uninstall
(the installed copy of this installer always matches the installed files)
The encrypted data is deliberately kept. Existing Wide Shift files remain.
The installer refuses to overwrite or remove different existing program
files. A Vboard package update can make its source checks reject a launch;
send the new window.py for review if that occurs.

VALIDATION / CHANGELOG DRAFT
Status: unconfirmed until you verify the installation and the dummy flow.
Local tests cover authenticated encryption, wrong-passphrase/tamper rejection,
backup/recovery, access modes, concurrent access, failed writes, GUI workflows,
clipboard replacement/expiry, privacy hooks, and installation/rollback.
Native Wayland placement, focus, clipboard history and uinput typing require
the user's desktop test. Offscreen Qt tests cannot verify those behaviours.
Changelog ID/template pending: the user's CHANGELOG.md was not supplied.
Change: Add separate Vboard - Local Vault launcher, PW key, local encrypted
password storage, named copy buttons, two-minute clipboard expiry, five-minute
idle lock, and encrypted previous-version backup. Keep working Wide Shift.
Verify: complete the dummy-password flow above and check normal keyboard use.
Undo: quit new launcher, reopen Vboard - Wide Shift, run --uninstall.
''',

}

def desktop_content():
    argument = str(TARGET / 'installer.sh').replace('%', '%%')
    for char in ('\\', '"', '`', '$'):
        argument = argument.replace(char, '\\' + char)
    command = '/usr/bin/bash "' + argument + '" --run'
    command = command.replace('\\', '\\\\')
    return ('[Desktop Entry]\nType=Application\nName=Vboard - Local Vault\n'
            'Comment=Wide Shift keyboard with a local encrypted password button\n'
            'Exec=' + command + '\nIcon=io.github.archisman-panigrahi.vboard\n'
            'Terminal=false\nCategories=Utility;Accessibility;\n').encode()

def main():
    if MODE == '--notes':
        print(FILES['README.txt'])
        return 0
    if MODE == '--help':
        print('Vboard Local Vault r2. No sudo.\n'
              '--check: read-only compatibility check\n'
              '--install: install separate personal launcher\n'
              '--run: start the installed keyboard\n'
              '--uninstall: remove this launcher/program; KEEP encrypted data\n'
              '--notes: full instructions, paths, backup and security details')
        return 0
    if MODE not in ('--install', '--check', '--run', '--uninstall'):
        raise ValueError('Unknown option. Use --help.')
    if os.geteuid() == 0:
        raise ValueError('Run as your desktop user, without sudo.')
    if MODE in ('--install', '--check'):
        namespace = {'__name__': 'vault_compatibility_check'}
        exec(compile(FILES['compatibility.py'], 'compatibility.py', 'exec'), namespace)
        namespace['check_source']()
    if MODE == '--check':
        print('Read-only check passed. No files changed.')
        return 0
    if MODE == '--run':
        launcher = TARGET / 'launcher.py'
        if not launcher.is_file():
            raise ValueError('Install first with --install.')
        os.execv(sys.executable, [sys.executable, '-B', str(launcher)])
    expected = {TARGET / name: value.encode('utf-8') for name, value in FILES.items()}
    expected[TARGET / 'installer.sh'] = SOURCE.read_bytes()
    expected[DESKTOP] = desktop_content()
    if TARGET.is_symlink():
        raise ValueError('The target directory is a symbolic link; refusing to change it.')
    for path, content in expected.items():
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_bytes() != content)):
            raise ValueError(f'Refusing to change a different existing file: {path}')
    if MODE == '--uninstall':
        for path in expected:
            if path.exists():
                path.unlink()
                print(f'Removed: {path}')
        try:
            TARGET.rmdir()
        except OSError:
            pass
        print('Program removed. Encrypted data kept. Reopen Vboard - Wide Shift.')
        return 0
    created = []
    try:
        TARGET.mkdir(parents=True, exist_ok=True, mode=0o700)
        DESKTOP.parent.mkdir(parents=True, exist_ok=True)
        for path, content in expected.items():
            if not path.exists():
                with path.open('xb') as stream:
                    created.append(path)
                    stream.write(content)
                path.chmod(0o644 if path == DESKTOP else 0o600)
            print(f'Personal file: {path}')
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    print('\nInstalled Vboard - Local Vault. No sudo; Wide Shift remains available.\n'
          'Quit the old Vboard using Options > Quit, then launch Vboard - Local Vault.\n'
          'Click PW and test a dummy password first. Native desktop behaviour UNCONFIRMED.\n'
          f'Encrypted data will be kept in: {TARGET / "data"}\n'
          f'Full instructions: {TARGET / "README.txt"}')
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, SyntaxError, KeyError, StopIteration) as exc:
        print(f'Vboard Local Vault: {exc}', file=sys.stderr)
        raise SystemExit(1)
VBOARD_LOCAL_VAULT_PY
