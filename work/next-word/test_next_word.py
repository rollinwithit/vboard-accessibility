import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'work/prediction'))
import test_prediction as base
import prediction_upgrade as prediction
import next_word_prediction as next_word

MODEL = next_word.load_model()


def make_window(prefix='', folder='local-vault'):
    callbacks = {}
    class Window(base.Window):
        def __init__(self):
            super().__init__(prefix, module.HunspellSuggestionEngine())
            self.signals = {}
        def connect(self, event, callback): self.signals[event] = callback
        def create_row(self, *args): pass
        def enable_gesture_typing(self, *args, **kwargs): pass
        def set_keyboard_layout(self, *args):
            self.current_word = ''; self.update_suggestions()
        def toggle_caps_lock(self):
            self.caps_lock_active = not self.caps_lock_active
            self.current_word = ''; self.update_suggestions()
        on_suggestion_clicked = prediction.on_suggestion_clicked
    def timer(seconds, callback):
        callbacks[1] = callback
        return 1
    module = types.SimpleNamespace(VirtualKeyboard=Window, Gtk=None,
            GLib=types.SimpleNamespace(timeout_add_seconds=timer, source_remove=lambda i: callbacks.pop(i)),
            HunspellSuggestionEngine=base.new_engine)
    namespace = {}
    exec((ROOT/'work'/folder/'integration.py').read_text(), namespace)
    namespace['install_patches'](module)
    with patch.object(next_word, 'check_source'):
        next_word.install_next_word(module, MODEL)
    window = Window()
    window.update_suggestions()
    return window, callbacks


def labels(window):
    return [b.get_label() for b in window.suggestion_buttons if b.get_sensitive()]


def click(window, label):
    candidates = [b for b in window.suggestion_buttons if b.get_label() == label and b.get_sensitive()]
    if not candidates:
        raise AssertionError(f'{label!r} not offered; got {labels(window)!r}')
    window.on_suggestion_clicked(candidates[0])


def type_text(window, text):
    for char in text:
        key, flags = window.character_to_key_event(char)
        if key is None:
            raise AssertionError(char)
        window.emit_key(key, flags)


class NextWordTests(unittest.TestCase):
    def test_chained_clicks_insert_whole_next_words_with_one_space(self):
        window, _ = make_window('would')
        window.suggestion_engine.complete('I')
        click(window, 'would')
        self.assertIn('like', labels(window))
        click(window, 'like')
        self.assertEqual(labels(window)[0], 'to')
        click(window, 'to')
        self.assertEqual(base.output(window), ' like to ')
        self.assertEqual(window.current_word, '')
        self.assertEqual(window.suggestion_engine.context, ('like', 'to'))
        self.assertTrue(labels(window))

    def test_manual_space_context_and_partial_completion(self):
        window, _ = make_window()
        type_text(window, 'I want ')
        self.assertEqual(labels(window)[0], 'to')
        type_text(window, 't')
        self.assertEqual(labels(window)[0], 'to')
        click(window, 'to')
        self.assertEqual(base.output(window), 'I want to ')
        self.assertEqual(window.suggestion_engine.context, ('want', 'to'))
        self.assertEqual(len(window.suggestion_engine.context), 2)

    def test_idle_has_no_starters_and_i_is_capitalized(self):
        window, _ = make_window()
        self.assertEqual(labels(window), [])
        type_text(window, 'i')
        self.assertIn('I', labels(window))
        click(window, 'I')
        # Already typed prefix is preserved; the next word I is capitalized.
        self.assertEqual(base.output(window), 'i ')
        self.assertEqual(window.apply_suggestion_case('i'), 'I')

    def test_navigation_shortcut_and_boundary_backspace_forget_context(self):
        for key in ('←', 'Delete', 'Tab', 'Enter', 'Esc', 'Backspace'):
            window, _ = make_window('would'); click(window, 'would')
            window.emit_key(key)
            self.assertEqual(window.suggestion_engine.context, (), key)
            self.assertEqual(labels(window), [], key)
        window, _ = make_window('would'); click(window, 'would')
        flags = dict.fromkeys(window.modifiers, False); flags['Ctrl_L'] = True
        window.emit_key('V', flags)
        self.assertEqual(window.suggestion_engine.context, ())

    def test_partial_backspace_preserves_known_completed_words(self):
        window, _ = make_window()
        type_text(window, 'I want tz')
        window.emit_key('Backspace')
        click(window, 'to')
        self.assertEqual(base.output(window), 'I want tz<BS>o ')

    def test_pw_suppresses_and_forgets_for_both_integrations(self):
        for folder in ('local-vault', 'session-60'):
            window, _ = make_window('would', folder); click(window, 'would')
            stale = window.suggestion_buttons[0]
            before = base.output(window)
            window._local_vault_private = True
            window.on_suggestion_clicked(stale)
            type_text(window, 'dummy')
            window.update_suggestions()
            self.assertEqual(window.suggestion_engine.context, ())
            self.assertEqual(window.current_word, '')
            self.assertEqual(labels(window), [])
            self.assertEqual(base.output(window), before+'dummy')
            window._local_vault_private = False
            window.update_suggestions()
            self.assertEqual(labels(window), [])

    def test_disable_hide_layout_and_idle_expiry_clear_context(self):
        for action in ('disable', 'hide', 'layout', 'caps', 'idle'):
            window, timers = make_window('would'); click(window, 'would')
            before = base.output(window)
            if action == 'disable':
                window.text_prediction_enabled = False; window.update_suggestions()
                window.text_prediction_enabled = True; window.update_suggestions()
            elif action == 'hide': window.signals['hide']()
            elif action == 'layout': window.set_keyboard_layout('en')
            elif action == 'caps': window.toggle_caps_lock()
            else:
                engine = window.suggestion_engine
                engine.clock = lambda: engine.last_input + next_word.IDLE_SECONDS + 1
                window.on_suggestion_clicked(window.suggestion_buttons[0])
            self.assertEqual(window.suggestion_engine.context, (), action)
            self.assertEqual(labels(window), [], action)
            self.assertEqual(base.output(window), before, action)
            window.signals['destroy'](); self.assertEqual(timers, {})

    def test_backend_failure_drops_context_without_repeating_text(self):
        window, _ = make_window('would'); click(window, 'would')
        with patch.object(window.backend, 'emit_key', side_effect=OSError('test write failed')):
            with self.assertRaises(OSError): click(window, labels(window)[0])
        self.assertEqual(window.suggestion_engine.context, ())
        self.assertEqual(labels(window), [])

    def test_gesture_choice_adds_one_separator_and_seeds_next_words(self):
        namespace = {}
        for source in prediction.REFERENCE_GESTURE.values(): exec(source, namespace)
        Gesture = type('Gesture', (), {k:v for k,v in namespace.items() if callable(v)})
        window, _ = make_window('would')
        window.suggestion_engine.complete('I')
        controller = Gesture(); controller.keyboard = window
        controller.gesture_committed_text = 'would'; controller.auto_space_pending = True
        window.gesture_controller = controller
        window.suggestion_override = ['would', 'could']
        window.update_suggestions(); click(window, 'would'); click(window, 'like')
        self.assertEqual(base.output(window), ' like ')
        self.assertFalse(controller.auto_space_pending)
        self.assertFalse(controller.has_committed_text())
        self.assertEqual(window.suggestion_engine.context, ('would', 'like'))


if __name__ == '__main__': unittest.main()
