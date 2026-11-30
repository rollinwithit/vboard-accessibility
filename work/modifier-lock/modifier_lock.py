"""Double-click modifier locks with real uinput key-down/key-up events.

Single clicks retain Vboard's existing one-key modifier behaviour. Locks are
in-memory only and are released on hide, close, PW, or explicit release.
"""
import time
import weakref
from pathlib import Path

from prediction_upgrade import check_methods

LOCKABLE = frozenset(('Shift_L', 'Shift_R', 'Ctrl_L', 'Ctrl_R', 'Alt_L', 'Alt_R'))
DOUBLE_CLICK_MS = 600


class HeldBackend:
    """Keep persistent modifiers down; honour explicit temporary key chords."""
    def __init__(self, original):
        self.original = original
        self.locked = set()
        self.down = set()

    def __getattr__(self, name):
        return getattr(self.original, name)

    def press(self, key):
        if key not in self.down:
            # Track before writing: a failed sync may still have sent key-down.
            self.down.add(key)
            self.device.emit(self.key_map[key], 1)

    def release(self, key):
        if key in self.down:
            self.device.emit(self.key_map[key], 0)
            self.down.remove(key)

    def hold(self, key):
        if key not in LOCKABLE:
            raise ValueError('This modifier cannot be locked.')
        try:
            self.press(key)
            self.locked.add(key)
        except Exception:
            self.release_all()
            raise

    def unlock(self, key):
        self.release(key)
        self.locked.discard(key)

    def release_all(self):
        for _attempt in range(2):
            for key in tuple(self.down):
                try:
                    self.release(key)
                except Exception:
                    pass
            if not self.down:
                break
        # Don't show a falsely unlocked modifier if a release actually failed.
        self.locked = self.down.intersection(LOCKABLE)
        return not self.down

    def emit_key(self, key_label, modifiers):
        if key_label not in self.key_map or key_label in self.locked:
            return
        suspended = [key for key in self.modifier_order
                     if key in self.locked and not modifiers.get(key, False)]
        temporary = [key for key in self.modifier_order
                     if modifiers.get(key, False) and key not in self.locked]
        try:
            # Toolbar shortcuts and explicitly encoded characters retain their
            # exact modifiers, then the user's persistent locks resume.
            for key in suspended:
                self.release(key)
            for key in temporary:
                self.press(key)
            self.press(key_label)
            self.release(key_label)
            for key in temporary:
                self.release(key)
            for key in suspended:
                self.press(key)
        except Exception:
            self.release_all()
            raise


def backend_for(window):
    backend = getattr(window, 'backend', None)
    return backend if isinstance(backend, HeldBackend) else None


def locked_keys(window):
    backend = backend_for(window)
    return backend.locked if backend is not None else set()


def command_locked(window):
    return any(key.startswith(('Ctrl', 'Alt')) for key in locked_keys(window))


def clear_text_context(window):
    window.current_word = ''
    window.clear_suggestion_override(update=False)
    engine = getattr(window, 'suggestion_engine', None)
    if hasattr(engine, 'clear_context'):
        engine.clear_context()


def check_source(package=Path('/usr/share/vboard/vboard')):
    check_methods((package/'window.py').read_text(encoding='utf-8'),
                  'VirtualKeyboard', REFERENCE_WINDOW)
    check_methods((package/'input_backends.py').read_text(encoding='utf-8'),
                  'UInputBackend', REFERENCE_BACKEND)
    check_methods((package/'gesture.py').read_text(encoding='utf-8'),
                  'GestureTypingController', REFERENCE_GESTURE)


def install_modifier_lock(window_module):
    check_source()
    cls = window_module.VirtualKeyboard
    Gtk, Gdk, GLib = window_module.Gtk, window_module.Gdk, window_module.GLib
    windows = weakref.WeakSet()
    original_init = cls.__init__
    original_press = cls.on_key_button_press_event
    original_release = cls.on_key_button_release_event
    original_labels = cls.update_key_labels
    original_update_modifier = cls.update_modifier
    original_reset = cls.reset_modifiers
    original_emit = cls.emit_key
    original_suggest = cls.update_suggestions
    original_click = cls.on_suggestion_clicked
    original_case = cls.apply_suggestion_case
    original_layout = cls.set_keyboard_layout
    original_enable = cls.enable_gesture_typing
    original_settings = cls.open_settings_dialog

    def decorate(window):
        backend = backend_for(window)
        if backend is None:
            return
        for key in LOCKABLE:
            button = window.modifier_buttons.get(key)
            if button is None:
                continue
            style = button.get_style_context()
            provider = getattr(window, '_modifier_lock_css', None)
            if provider is not None and not getattr(button, '_modifier_lock_styled', False):
                style.add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_USER+2)
                button.get_child().get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_USER+2)
                button._modifier_lock_styled = True
            is_locked = key in backend.locked
            if is_locked:
                style.add_class('modifier-locked')
                caption = GLib.markup_escape_text(window.get_button_label(key))
                button.get_child().set_markup(caption+'\n<span size="9000" weight="bold">LOCK</span>')
            else:
                style.remove_class('modifier-locked')
            button.get_accessible().set_name(
                ('Left ' if key.endswith('_L') else 'Right ')+key[:-2]+(' locked' if is_locked else ''))
            button.set_tooltip_text('Locked — click once to release' if is_locked else
                                    'Click for one key; double-click to hold until clicked again')

    def sync(window, clear_one_shot=False):
        backend = backend_for(window)
        if backend is None:
            return
        previous = getattr(window, '_modifier_lock_previous', set())
        for key in window.modifiers:
            if key in backend.locked:
                original_update_modifier(window, key, True)
            elif clear_one_shot or key in previous:
                original_update_modifier(window, key, False)
        window._modifier_lock_previous = set(backend.locked)
        original_labels(window)
        decorate(window)

    def release_all(window, refresh=True, visual=True):
        backend = backend_for(window)
        window._modifier_lock_last_click = None
        if backend is None:
            return True
        success = backend.release_all()
        if visual:
            sync(window, clear_one_shot=True)
        else:
            for key in window.modifiers:
                window.modifiers[key] = key in backend.locked
        clear_text_context(window)
        if refresh:
            original_suggest(window)
        return success

    def changed(window):
        sync(window)
        if command_locked(window):
            clear_text_context(window)
        window.update_suggestions()

    def press(window, widget, event, key):
        if event.type in (Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS):
            return True  # GTK also emits the ordinary second/third press.
        backend = backend_for(window)
        if key not in LOCKABLE or event.button != 1 or backend is None:
            window._modifier_lock_last_click = None
            return original_press(window, widget, event, key)
        window.stop_key_repeat()
        window.clear_suggestion_override(update=False)
        now = int(getattr(event, 'time', 0) or time.monotonic()*1000) & 0xffffffff
        last = getattr(window, '_modifier_lock_last_click', None)
        interval = getattr(window, '_modifier_lock_interval', DOUBLE_CLICK_MS)
        double = last is not None and last[0] == key and ((now-last[1]) & 0xffffffff) <= interval
        try:
            if key in backend.locked:
                backend.unlock(key)
                original_update_modifier(window, key, False)
                window._modifier_lock_last_click = None
            else:
                if key.startswith('Shift'):
                    other = 'Shift_R' if key == 'Shift_L' else 'Shift_L'
                    if other in backend.locked:
                        backend.unlock(other)
                    original_update_modifier(window, other, False)
                if double:
                    backend.hold(key)
                    original_update_modifier(window, key, True)
                    window._modifier_lock_last_click = None
                else:
                    original_update_modifier(window, key, not window.modifiers[key])
                    window._modifier_lock_last_click = (key, now)
        except Exception:
            release_all(window)
            print('Vboard modifier lock: input write failed; release was attempted. Click the locked key again if still shown.')
        changed(window)
        return True

    def released(window, widget, event, key):
        if key in LOCKABLE and event.button == 1 and backend_for(window) is not None:
            window.stop_key_repeat()
            return True
        return original_release(window, widget, event, key)

    def reset(window):
        window._modifier_lock_last_click = None
        if backend_for(window) is None:
            return original_reset(window)
        sync(window, clear_one_shot=True)

    def labels(window):
        original_labels(window)
        decorate(window)

    def emit(window, key, modifiers=None):
        window._modifier_lock_last_click = None
        if key == 'Esc':
            release_all(window)
        try:
            return original_emit(window, key, modifiers)
        finally:
            sync(window)

    def suggest(window):
        private = bool(getattr(window, '_local_vault_private', False))
        if private != getattr(window, '_modifier_lock_private', False):
            window._modifier_lock_private = private
            release_all(window, refresh=False)
        elif command_locked(window):
            clear_text_context(window)
        sync(window)
        return original_suggest(window)

    def click(window, widget):
        window._modifier_lock_last_click = None
        if command_locked(window):
            window.update_suggestions()
            return
        try:
            return original_click(window, widget)
        finally:
            sync(window)

    def force_shift_case(window, word):
        if any(key.startswith('Shift') for key in locked_keys(window)):
            return word.lower() if window.caps_lock_active else word.upper()
        return None

    def case(window, word):
        forced = force_shift_case(window, word)
        return forced if forced is not None else original_case(window, word)

    def enable(window, *args, **kwargs):
        result = original_enable(window, *args, **kwargs)
        controller = window.gesture_controller
        if controller is not None and not getattr(controller, '_modifier_lock_case', False):
            old_case = controller.apply_word_case
            def gesture_case(word):
                forced = force_shift_case(window, word)
                return forced if forced is not None else old_case(word)
            controller.apply_word_case = gesture_case
            controller._modifier_lock_case = True
        return result

    def layout(window, *args, **kwargs):
        release_all(window)
        result = original_layout(window, *args, **kwargs)
        decorate(window)
        return result

    def settings(window, *args, **kwargs):
        release_all(window)
        return original_settings(window, *args, **kwargs)

    def initialize(window, *args, **kwargs):
        original_init(window, *args, **kwargs)
        if getattr(window.backend, 'name', None) != 'uinput':
            return
        window.backend = HeldBackend(window.backend)
        window._modifier_lock_last_click = None
        window._modifier_lock_previous = set()
        configured = Gtk.Settings.get_default().get_property('gtk-double-click-time')
        window._modifier_lock_interval = max(DOUBLE_CLICK_MS, int(configured))
        provider = Gtk.CssProvider()
        provider.load_from_data(b'''
            button.modifier-locked {background-image:none; background-color:#805000;
                border:2px solid #ffe19b; color:#ffffff;}
            button.modifier-locked label {color:#ffffff; font-weight:bold;}
        ''')
        window._modifier_lock_css = provider
        windows.add(window)
        window.connect('hide', lambda *_: release_all(window))
        window.connect('destroy', lambda *_: release_all(window, refresh=False, visual=False))
        # Release before opening auxiliary controls where held Ctrl/Alt/Shift
        # would otherwise affect their mouse and text input.
        def before_helper(*_):
            release_all(window)
            return False
        def walk(widget):
            if isinstance(widget, Gtk.MenuButton) or widget.get_name() == 'commands-button':
                widget.connect('button-press-event', before_helper)
                widget.connect('clicked', before_helper)
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    walk(child)
        walk(window.header)
        for index, button in enumerate(getattr(window, '_custom_buttons', ())):
            def unassigned(_widget, _event=None, i=index):
                if not window._accessibility_settings['slots'][i]['key']:
                    release_all(window)
                return False
            button.connect('button-press-event', unassigned)
            button.connect('clicked', unassigned)
        decorate(window)

    cls.__init__ = initialize
    cls.on_key_button_press_event = press
    cls.on_key_button_release_event = released
    cls.reset_modifiers = reset
    cls.update_key_labels = labels
    cls.emit_key = emit
    cls.update_suggestions = suggest
    cls.on_suggestion_clicked = click
    cls.apply_suggestion_case = case
    cls.enable_gesture_typing = enable
    cls.set_keyboard_layout = layout
    cls.open_settings_dialog = settings

    def cleanup():
        for window in tuple(windows):
            release_all(window, refresh=False, visual=False)
    return cleanup


REFERENCE_WINDOW = {'get_button_label': "def get_button_label(self, key_event):\n    if key_event == 'CapsLock':\n        return 'Caps'\n    if key_event in MODIFIER_KEYS:\n        return key_event[:-2]\n    key_labels = self.get_active_key_labels()\n    shifted_map = self.get_active_shifted_map()\n    shift_active = self.modifiers['Shift_L'] or self.modifiers['Shift_R']\n    key_label = key_labels.get(key_event, key_event)\n    if len(key_label) == 1 and key_label.isalpha():\n        uppercase_active = shift_active != self.caps_lock_active\n        return key_label.upper() if uppercase_active else key_label.lower()\n    if shift_active and key_event in shifted_map:\n        return shifted_map[key_event]\n    return key_label", 'update_key_labels': 'def update_key_labels(self):\n    for key_label, button in self.key_buttons.items():\n        button.set_label(self.get_button_label(key_label))', 'update_modifier': "def update_modifier(self, key_event, value):\n    self.modifiers[key_event] = value\n    button = self.modifier_buttons[key_event]\n    style_context = button.get_style_context()\n    modifier_class = 'active-command-modifier' if key_event.startswith(('Shift', 'Ctrl', 'Alt')) else 'active-modifier'\n    style_context.remove_class('active-modifier')\n    style_context.remove_class('active-command-modifier')\n    if value:\n        style_context.add_class(modifier_class)", 'on_key_button_press_event': "def on_key_button_press_event(self, widget, event, key_event):\n    if event.type in (Gdk.EventType._2BUTTON_PRESS, Gdk.EventType._3BUTTON_PRESS):\n        return True\n    self.stop_key_repeat()\n    self.clear_suggestion_override(update=False)\n    if event.button == 3:\n        if key_event not in self.modifiers:\n            self.emit_shifted_key(key_event)\n        return True\n    if event.button != 1:\n        return False\n    if key_event == 'CapsLock':\n        self.toggle_caps_lock()\n        self.reset_modifiers()\n        return False\n    if key_event in self.modifiers:\n        self.update_modifier(key_event, not self.modifiers[key_event])\n        if self.modifiers['Shift_L'] and self.modifiers['Shift_R']:\n            self.update_modifier('Shift_L', False)\n            self.update_modifier('Shift_R', False)\n        self.update_key_labels()\n        return False\n    if self.gesture_controller is not None and self.gesture_controller.handle_key_press(widget, event, key_event):\n        return False\n    self.emit_key(key_event)\n    self.delay_source = GLib.timeout_add(400, self.start_repeat, key_event)\n    return False", 'on_key_button_release_event': 'def on_key_button_release_event(self, widget, event, key_event):\n    if event.button != 1:\n        return False\n    if self.gesture_controller is not None and self.gesture_controller.handle_key_release(widget, event, key_event):\n        return False\n    self.stop_key_repeat()\n    return False', 'emit_key': 'def emit_key(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    if self.gesture_controller is not None:\n        self.gesture_controller.note_non_gesture_key()\n    self.track_current_word(key_event, active_modifiers)\n    self.backend.emit_key(key_event, active_modifiers)\n    self.reset_modifiers()', 'reset_modifiers': 'def reset_modifiers(self):\n    for mod_key, active in self.modifiers.items():\n        if active:\n            self.update_modifier(mod_key, False)\n    self.update_key_labels()'}


REFERENCE_BACKEND = {'__init__': 'def __init__(self):\n    if uinput is None:\n        raise RuntimeError(\'python-uinput is not installed\')\n    less_key = self._uinput_key(\'KEY_LESS\', \'KEY_102ND\', required=False)\n    self.key_map = {\'Esc\': uinput.KEY_ESC, \'1\': uinput.KEY_1, \'2\': uinput.KEY_2, \'3\': uinput.KEY_3, \'4\': uinput.KEY_4, \'5\': uinput.KEY_5, \'6\': uinput.KEY_6, \'7\': uinput.KEY_7, \'8\': uinput.KEY_8, \'9\': uinput.KEY_9, \'0\': uinput.KEY_0, \'-\': uinput.KEY_MINUS, \'=\': uinput.KEY_EQUAL, \'Backspace\': uinput.KEY_BACKSPACE, \'Tab\': uinput.KEY_TAB, \'Q\': uinput.KEY_Q, \'W\': uinput.KEY_W, \'E\': uinput.KEY_E, \'R\': uinput.KEY_R, \'T\': uinput.KEY_T, \'Y\': uinput.KEY_Y, \'U\': uinput.KEY_U, \'I\': uinput.KEY_I, \'O\': uinput.KEY_O, \'P\': uinput.KEY_P, \'[\': uinput.KEY_LEFTBRACE, \']\': uinput.KEY_RIGHTBRACE, \'Enter\': uinput.KEY_ENTER, \'Ctrl_L\': uinput.KEY_LEFTCTRL, \'Ctrl_R\': uinput.KEY_RIGHTCTRL, \'A\': uinput.KEY_A, \'S\': uinput.KEY_S, \'D\': uinput.KEY_D, \'F\': uinput.KEY_F, \'G\': uinput.KEY_G, \'H\': uinput.KEY_H, \'J\': uinput.KEY_J, \'K\': uinput.KEY_K, \'L\': uinput.KEY_L, \';\': uinput.KEY_SEMICOLON, "\'": uinput.KEY_APOSTROPHE, \'`\': uinput.KEY_GRAVE, \'Shift_L\': uinput.KEY_LEFTSHIFT, \'Shift_R\': uinput.KEY_RIGHTSHIFT, \'\\\\\': uinput.KEY_BACKSLASH, \'Z\': uinput.KEY_Z, \'X\': uinput.KEY_X, \'C\': uinput.KEY_C, \'V\': uinput.KEY_V, \'B\': uinput.KEY_B, \'N\': uinput.KEY_N, \'M\': uinput.KEY_M, \',\': uinput.KEY_COMMA, \'.\': uinput.KEY_DOT, \'/\': uinput.KEY_SLASH, \'Alt_L\': uinput.KEY_LEFTALT, \'Alt_R\': uinput.KEY_RIGHTALT, \'Space\': uinput.KEY_SPACE, \'CapsLock\': uinput.KEY_CAPSLOCK, \'→\': uinput.KEY_RIGHT, \'←\': uinput.KEY_LEFT, \'↓\': uinput.KEY_DOWN, \'↑\': uinput.KEY_UP, \'Super_L\': uinput.KEY_LEFTMETA, \'Super_R\': uinput.KEY_RIGHTMETA}\n    if less_key is not None:\n        self.key_map[\'<\'] = less_key\n    self.modifier_order = list(MODIFIER_KEYS)\n    self.device = uinput.Device(list(self.key_map.values()))', 'emit_key': 'def emit_key(self, key_label, modifiers):\n    key_event = self.key_map.get(key_label)\n    if key_event is None:\n        return\n    for mod_key in self.modifier_order:\n        if modifiers.get(mod_key, False):\n            self.device.emit(self.key_map[mod_key], 1)\n    self.device.emit(key_event, 1)\n    self.device.emit(key_event, 0)\n    for mod_key in self.modifier_order:\n        if modifiers.get(mod_key, False):\n            self.device.emit(self.key_map[mod_key], 0)'}


REFERENCE_GESTURE = {'apply_word_case': "def apply_word_case(self, word):\n    if self.keyboard.modifiers['Shift_L'] or self.keyboard.modifiers['Shift_R']:\n        return word[:1].upper() + word[1:]\n    return word"}
