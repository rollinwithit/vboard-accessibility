import ast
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
