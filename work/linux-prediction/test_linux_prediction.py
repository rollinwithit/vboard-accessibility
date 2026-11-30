import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'work/prediction'), str(ROOT/'work/next-word')]
import test_prediction as base
import test_next_word as previous
import prediction_upgrade as prediction
import next_word_prediction as next_word
import linux_prediction as linux

CATALOG = linux.load_catalog()
SHIFTED = dict(zip('`1234567890-=[]\\;\',./', '~!@#$%^&*()_+{}|:"<>?'))


def make_window(folder='local-vault', extra=()):
    callbacks = {}
    class Window(base.Window):
        def __init__(self):
            super().__init__('', module.HunspellSuggestionEngine())
            self.signals = {}
            for c in '`1234567890-=[]\\;\',./':
                self.layout_character_lookup[c] = (c, False)
            for key, c in SHIFTED.items():
                self.layout_character_lookup[c] = (key, True)
        def connect(self, event, callback): self.signals[event] = callback
        def create_row(self, *args): pass
        def enable_gesture_typing(self, *args, **kwargs): pass
        def set_keyboard_layout(self, *args):
            self.current_word = ''; self.update_suggestions()
        def toggle_caps_lock(self):
            self.caps_lock_active = not self.caps_lock_active
            self.current_word = ''; self.update_suggestions()
        def get_active_shifted_map(self): return SHIFTED
        on_suggestion_clicked = prediction.on_suggestion_clicked
    def timer(seconds, callback):
        callbacks[1] = callback
        return 1
    module = types.SimpleNamespace(VirtualKeyboard=Window, Gtk=None,
        GLib=types.SimpleNamespace(timeout_add_seconds=timer, source_remove=lambda i: callbacks.pop(i)),
        HunspellSuggestionEngine=base.new_engine)
    ns = {}; exec((ROOT/'work'/folder/'integration.py').read_text(), ns)
    ns['install_patches'](module)
    with patch.object(next_word, 'check_source'), patch.object(next_word, 'validate_model', return_value=previous.MODEL):
        next_word.install_next_word(module, previous.MODEL)
    with patch.object(linux, 'check_source'):
        linux.install_linux_prediction(module, CATALOG, extra)
    window = Window(); window.update_suggestions()
    return window, callbacks


labels, click, type_text = previous.labels, previous.click, previous.type_text


def output(window):
    names = {event:key for key,event in window.backend.key_map.items()}
    result = []; down = set()
    for event, pressed in window.backend.device.events:
        key = names[event]
        if key in window.modifiers:
            (down.add if pressed else down.discard)(key)
            continue
        if not pressed: continue
        shift = bool(down.intersection(('Shift_L', 'Shift_R')))
        if key == 'Space': result.append(' ')
        elif key == 'Backspace': result.append('<BS>')
        elif len(key) == 1:
            result.append((key.upper() if shift else key.lower()) if key.isalpha() else SHIFTED.get(key, key) if shift else key)
        else: result.append('<'+key+'>')
    return ''.join(result)


class LinuxPredictionTests(unittest.TestCase):
    def test_chained_pacman_is_case_sensitive_and_never_enters(self):
        w,_ = make_window(); type_text(w, 'su'); click(w, 'sudo')
        self.assertEqual(labels(w), ['pacman', 'apt', 'dnf', 'zypper', 'apk'])
        click(w, 'pacman'); click(w, '-Syu')
        self.assertEqual(output(w), 'sudo pacman -Syu ')
        self.assertEqual(labels(w), [])
        self.assertEqual(w.suggestion_engine.context, ())

    def test_each_distro_and_nested_command(self):
        cases = [('apt', ['install']), ('apt-get', ['update']), ('apt-cache', ['search']),
                 ('dnf', ['upgrade', '--refresh']), ('dnf5', ['repo', 'list', '--all']),
                 ('yum', ['search']), ('zypper', ['refresh']), ('apk', ['info', '-L']),
                 ('flatpak', ['remote-add', '--if-not-exists']), ('snap', ['find']),
                 ('paru', ['-Ss']), ('yay', ['-Qi']), ('dpkg-query', ['-W']),
                 ('git', ['remote', '-v']), ('systemctl', ['--user', 'status']),
                 ('docker', ['compose', 'up', '-d'])]
        for root, tokens in cases:
            with self.subTest(root=root):
                w,_ = make_window(); type_text(w, root+' ')
                for token in tokens:
                    if token not in labels(w):
                        type_text(w, token)
                    click(w, token)
                self.assertEqual(output(w), root+' '+' '.join(tokens)+' ')

    def test_literal_hyphen_digits_dots_underscores_and_prefix_preserved(self):
        for token in ('python3.14', 'my_cmd2', 'apt-get', 'dpkg-query', 'wl-copy'):
            w,_ = make_window(extra=['my_cmd2', 'python3.14'])
            type_text(w, token[:-1]); click(w, token)
            self.assertEqual(output(w), token+' ')
        w,_ = make_window(); type_text(w, 'pacman -Q'); click(w, '-Qi')
        self.assertEqual(output(w), 'pacman -Qi ')
        w,_ = make_window(); type_text(w, 'pacman -s')
        self.assertNotIn('-Syu', labels(w))

    def test_normal_english_stays_ranked_and_chains(self):
        w,_ = make_window(); type_text(w, 'I want '); click(w, 'to')
        self.assertEqual(output(w), 'I want to ')
        w.emit_key('Enter'); type_text(w, 'th')
        self.assertEqual(labels(w)[:2], ['the', 'that'])
        click(w, 'the'); self.assertTrue(labels(w))
        w.emit_key('Enter'); type_text(w, "don'"); click(w, "don't")
        self.assertTrue(output(w).endswith("don't "))
        w.emit_key('Enter'); type_text(w, 'cat ')
        self.assertFalse(w.suggestion_engine.command_mode)

    def test_boundary_navigation_shortcut_and_partial_backspace(self):
        for key in ('Tab', 'Enter', 'Esc', 'Delete', '←', 'Backspace'):
            w,_ = make_window(); type_text(w, 'sudo pacman '); w.emit_key(key)
            self.assertFalse(w.suggestion_engine.command_mode)
            self.assertEqual(labels(w), [])
        w,_ = make_window(); type_text(w, 'sudo pacman -Qz'); w.emit_key('Backspace'); click(w, '-Qi')
        self.assertEqual(output(w), 'sudo pacman -Qz<BS>i ')
        flags = dict.fromkeys(w.modifiers, False); flags['Ctrl_L'] = True
        w.emit_key('V', flags); self.assertFalse(w.suggestion_engine.command_mode)

    def test_private_disabled_and_lifecycle_forget_all_context(self):
        for folder in ('local-vault', 'session-60'):
            w,_ = make_window(folder); type_text(w, 'sudo pacman ')
            stale = w.suggestion_buttons[0]; before = output(w)
            w._local_vault_private = True; w.on_suggestion_clicked(stale)
            type_text(w, 'dummy'); w.update_suggestions()
            self.assertEqual(output(w), before+'dummy'); self.assertEqual(w.current_word, '')
            self.assertEqual(labels(w), []); self.assertFalse(w.suggestion_engine.command_mode)
            w._local_vault_private = False; w.update_suggestions(); self.assertEqual(labels(w), [])
        for action in ('hide', 'layout', 'caps', 'disable', 'idle'):
            w,timers = make_window(); type_text(w, 'pacman -Q')
            if action == 'hide': w.signals['hide']()
            elif action == 'layout': w.set_keyboard_layout('en')
            elif action == 'caps': w.toggle_caps_lock()
            elif action == 'disable': w.text_prediction_enabled = False; w.update_suggestions()
            else:
                engine = w.suggestion_engine
                engine.clock = lambda: engine.last_input + 301
                timers[1]()
            self.assertFalse(w.suggestion_engine.command_mode, action)
            self.assertEqual(labels(w), [], action)

    def test_expired_prefix_and_unknown_arguments_are_not_retained(self):
        w,timers = make_window(); type_text(w, 'pacm')
        engine = w.suggestion_engine; engine.clock = lambda: engine.last_input+301
        timers[1](); self.assertEqual(w.current_word, ''); self.assertEqual(labels(w), [])
        w,_ = make_window(); type_text(w, 'apt install dummy-package ')
        self.assertTrue(w.suggestion_engine.command_mode)
        self.assertEqual(w.suggestion_engine.command_path, ())
        self.assertEqual(w.suggestion_engine.context, ())
        self.assertEqual(labels(w), [])
        w.emit_key('Enter'); type_text(w, 'I would '); click(w, 'like')
        self.assertTrue(output(w).endswith('I would like '))

    def test_backend_failure_and_unmappable_token_emit_no_retry(self):
        w,_ = make_window(); type_text(w, 'pacman ')
        with patch.object(w.backend, 'emit_key', side_effect=OSError('test')):
            with self.assertRaises(OSError): click(w, '-Syu')
        self.assertEqual(w.current_word, ''); self.assertFalse(w.suggestion_engine.command_mode)
        w,_ = make_window(); type_text(w, 'pacman '); before = output(w)
        del w.layout_character_lookup['-']; click(w, '-Syu')
        self.assertEqual(output(w), before)

    def test_local_executable_discovery_is_names_only_and_not_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name in ('my_cmd2', 'python3.14', 'bad;name', 'two words', 'dd'):
                p = directory/name; p.write_text('this is not executable code'); p.chmod(0o700)
            (directory/'not-executable').write_text('text')
            self.assertEqual(linux.executable_names(temp+':.:missing'), ['my_cmd2', 'python3.14'])

    def test_every_catalog_path_can_be_typed_and_every_choice_mapped(self):
        for path, choices in CATALOG['continuations'].items():
            w,_ = make_window(); type_text(w, path+' ')
            engine = w.suggestion_engine
            for choice in choices:
                self.assertIn(choice, engine.get_suggestions(choice, 20), (path, choice))
                self.assertIsNotNone(prediction.plan_text(w, choice), choice)


if __name__ == '__main__': unittest.main()
