"""English plus literal Linux command completions; no command execution.

Only Vboard's current token and a bounded, recognized command path are used.
No shell history, application text, clipboard, network or learning is read.
"""
import json
import os
from pathlib import Path
import re

from next_word_prediction import ContextualEngine, IDLE_SECONDS, prediction_allowed
from prediction_upgrade import check_methods, plan_text, send_plan

DATA = Path(__file__).with_name('linux-command-prediction.json')
TOKEN = re.compile(r'[A-Za-z0-9_./:+@%-]{1,128}\Z')
EXECUTABLE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.+-]{0,63}\Z')
EXCLUDED = {'dd'}
WRAPPERS = {'sudo', 'doas'}


def validate_catalog(value):
    if not isinstance(value, dict) or value.get('format') != 'vboard-linux-prediction-1':
        raise ValueError('Invalid Linux prediction catalog.')
    roots, paths = value.get('commands'), value.get('continuations')
    if not isinstance(roots, list) or not 20 <= len(roots) <= 1000:
        raise ValueError('Incomplete Linux command vocabulary.')
    if any(not isinstance(w, str) or not EXECUTABLE.fullmatch(w) or w in EXCLUDED for w in roots):
        raise ValueError('Invalid command name.')
    if len(set(roots)) != len(roots) or not isinstance(paths, dict) or not 20 <= len(paths) <= 5000:
        raise ValueError('Invalid Linux prediction paths.')
    for path, choices in paths.items():
        if not isinstance(path, str) or not 1 <= len(path.split(' ')) <= 6:
            raise ValueError('Invalid command context.')
        words = path.split(' ')
        if words[0] not in roots or not all(TOKEN.fullmatch(w) for w in words):
            raise ValueError('Invalid command context.')
        if not isinstance(choices, list) or not 1 <= len(choices) <= 200 or len(set(choices)) != len(choices):
            raise ValueError('Invalid command choices.')
        if any(not isinstance(w, str) or not TOKEN.fullmatch(w) for w in choices):
            raise ValueError('Invalid command token.')
        # Every context must actually be reachable by choosing its tokens.
        if len(words) > 1 and words[-1] not in paths.get(' '.join(words[:-1]), ()):
            raise ValueError('Unreachable command context.')
    return value


def load_catalog(path=DATA):
    return validate_catalog(json.loads(Path(path).read_text(encoding='utf-8')))


def check_source(package=Path('/usr/share/vboard/vboard')):
    check_methods((package/'window.py').read_text(encoding='utf-8'), 'VirtualKeyboard', REFERENCE_WINDOW)


def executable_names(path_value=None):
    """Read executable *names* on PATH once; never run them or a shell."""
    found = set()
    directories = (os.environ.get('PATH', '') if path_value is None else path_value).split(os.pathsep)
    scanned = 0
    for directory in dict.fromkeys(directories[:64]):
        if not os.path.isabs(directory):
            continue
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    scanned += 1
                    if scanned > 30000:
                        return sorted(found)
                    if (EXECUTABLE.fullmatch(entry.name) and entry.name not in EXCLUDED
                            and entry.is_file() and os.access(entry.path, os.X_OK)):
                        found.add(entry.name)
        except OSError:
            continue
    return sorted(found)


class LinuxEngine(ContextualEngine):
    def __init__(self, original, catalog, executables=()):
        super().__init__(original.original, original.model, original.clock)
        self.catalog = catalog
        self.roots = list(dict.fromkeys(catalog['commands'] + list(executables)))
        self.paths = catalog['continuations']
        self.clear_context()
        self.prefix_expired = False

    def clear_context(self):
        super().clear_context()
        self.command_mode = False
        self.command_path = ()
        self.partial = False
        self.overflow = False
        self.literal_suggestions = set()

    def expire(self):
        if (self.context or self.command_mode or self.partial or self.overflow) and self.clock() - self.last_input >= IDLE_SECONDS:
            self.clear_context()
            self.prefix_expired = True
            return True
        return False

    def touch(self):
        self.partial = True
        self.ready = False
        self.last_input = self.clock()

    def children(self):
        if self.command_path in (('sudo',), ('doas',)):
            # All supported package managers remain available; typing narrows.
            preferred = ['pacman', 'apt', 'dnf', 'zypper', 'apk']
            return list(dict.fromkeys(preferred + [w for w in self.roots if w not in WRAPPERS]))
        return self.paths.get(' '.join(self.command_path), [])

    def complete(self, word):
        self.partial = False
        self.literal_suggestions = set()
        if self.command_mode:
            children = self.children()
            if word in children:
                self.command_path = ((word,) if self.command_path in (('sudo',), ('doas',))
                                     else (*self.command_path, word))
            else:
                # Do not retain arbitrary arguments, paths, hostnames or secrets.
                # Unknown syntax stops structured prediction until a boundary.
                self.command_path = ()
            ContextualEngine.clear_context(self)
            self.last_input = self.clock()
        elif word in self.paths or word in WRAPPERS:
            ContextualEngine.clear_context(self)
            self.command_mode = True
            self.command_path = (word,)
            self.last_input = self.clock()
        else:
            super().complete(word)

    def get_suggestions(self, prefix, limit=5):
        self.literal_suggestions = set()
        self.expire()
        if self.prefix_expired or self.overflow or not isinstance(prefix, str) or type(limit) is not int or limit <= 0:
            return []
        limit = min(limit, 20)
        if self.command_mode:
            result = [w for w in self.children() if w.startswith(prefix)][:limit]
            self.literal_suggestions = set(result)
            return result
        base = super().get_suggestions(prefix, limit)
        if len(prefix) < 2:
            return base
        commands = [w for w in self.roots if w.startswith(prefix)]
        if not commands:
            return base
        # An exact command is easy to accept; otherwise reserve the first two
        # places for everyday English, and at most two for command completions.
        if prefix in commands:
            commands.remove(prefix)
            commands.insert(0, prefix)
            order = commands[:1] + base[:2] + commands[1:2] + base[2:] + commands[2:]
        else:
            order = base[:2] + commands[:2] + base[2:] + commands[2:]
        result = list(dict.fromkeys(order))[:limit]
        self.literal_suggestions = set(result).intersection(commands)
        return result


def install_linux_prediction(window_module, catalog=None, executables=None):
    check_source()
    catalog = load_catalog() if catalog is None else validate_catalog(catalog)
    executables = executable_names() if executables is None else executables
    original_engine = window_module.HunspellSuggestionEngine
    def factory():
        engine = original_engine()
        if not isinstance(engine, ContextualEngine):
            raise ValueError('Linux prediction requires the next-word prediction update.')
        return LinuxEngine(engine, catalog, executables)
    window_module.HunspellSuggestionEngine = factory
    cls = window_module.VirtualKeyboard
    original_track = cls.track_current_word
    original_update = cls.update_suggestions
    original_case = cls.apply_suggestion_case
    original_click = cls.on_suggestion_clicked

    def engine_for(window):
        engine = getattr(window, 'suggestion_engine', None)
        return engine if isinstance(engine, LinuxEngine) else None

    def allowed(window):
        return prediction_allowed(window) and not window.has_active_command_modifier(window.modifiers)

    def update(window):
        engine = engine_for(window)
        if engine is not None:
            engine.expire()
            if not allowed(window):
                engine.clear_context()
                window.current_word = ''
            if engine.prefix_expired:
                window.current_word = ''
                window.clear_suggestion_override(update=False)
                engine.prefix_expired = False
        # Retain the vault's blank/disabled bar and the lock layer's releases.
        return original_update(window)

    def track(window, key_event, modifiers=None):
        engine = engine_for(window)
        if engine is None:
            return original_track(window, key_event, modifiers)
        engine.expire()
        if engine.prefix_expired:
            window.current_word = ''
            engine.prefix_expired = False
        flags = window.modifiers if modifiers is None else modifiers
        window.clear_suggestion_override(update=False)
        if not prediction_allowed(window) or window.has_active_command_modifier(flags):
            engine.clear_context()
            window.current_word = ''
        elif key_event == 'Backspace':
            if engine.overflow:
                engine.touch()
            elif window.current_word:
                window.current_word = window.current_word[:-1]
                engine.touch()
            else:
                engine.clear_context()
                window.current_word = ''
        elif key_event == 'Space':
            if engine.overflow:
                engine.clear_context()
            elif window.current_word:
                engine.complete(window.current_word)
            window.current_word = ''
        else:
            char = window.key_event_to_character(key_event, flags)
            if char and char.isascii() and all(c.isalnum() or c in "'_./:+@%-" for c in char):
                engine.touch()
                if not engine.overflow:
                    if len(window.current_word) + len(char) <= 128:
                        window.current_word += char
                    else:
                        engine.overflow = True
                        window.current_word = ''
            else:
                engine.clear_context()
                window.current_word = ''
        window.update_suggestions()

    def case(window, suggestion):
        engine = engine_for(window)
        # Shell tokens are case sensitive even while Shift is locked. English
        # still passes through the existing Caps/Shift case implementation.
        if engine is not None and suggestion in engine.literal_suggestions and window.suggestion_override is None:
            return suggestion
        return original_case(window, suggestion)

    def clicked(window, widget):
        engine = engine_for(window)
        if engine is None:
            return original_click(window, widget)
        if not allowed(window):
            window.update_suggestions()
            return
        if widget not in window.suggestion_buttons or not widget.get_sensitive():
            return
        if engine.expire() or engine.prefix_expired:
            window.update_suggestions()
            return
        # Committed gesture alternatives remain under their original handler.
        if window.suggestion_override is not None:
            engine.command_mode = False
            engine.command_path = ()
            return original_click(window, widget)
        suggestion = widget.get_label().strip()
        prefix = window.current_word
        engine.get_suggestions(prefix, len(window.suggestion_buttons))
        if suggestion not in engine.literal_suggestions:
            return original_click(window, widget)
        if not suggestion.startswith(prefix) or (not prefix and not engine.command_mode):
            return
        plan = plan_text(window, suggestion[len(prefix):])
        if plan is None:
            return
        try:
            window.stop_key_repeat()
            window.reset_modifiers()
            send_plan(window, plan)
            window.current_word = suggestion
            # One ordinary separator, never Enter and never a subprocess.
            window.emit_key('Space', {key: False for key in window.modifiers})
        except Exception:
            engine.clear_context()
            window.current_word = ''
            window.clear_suggestion_override(update=False)
            window.update_suggestions()
            raise

    cls.track_current_word = track
    cls.update_suggestions = update
    cls.apply_suggestion_case = case
    cls.on_suggestion_clicked = clicked


REFERENCE_WINDOW = {'has_active_command_modifier': 'def has_active_command_modifier(self, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    return any((active_modifiers[modifier] for modifier in COMMAND_MODIFIER_KEYS))', 'key_event_to_character': "def key_event_to_character(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    shift_active = active_modifiers['Shift_L'] or active_modifiers['Shift_R']\n    key_labels = self.get_active_key_labels()\n    shifted_map = self.get_active_shifted_map()\n    key_label = key_labels.get(key_event, key_event)\n    if len(key_label) == 1 and key_label.isalpha():\n        uppercase_active = shift_active != self.caps_lock_active\n        return key_label.upper() if uppercase_active else key_label.lower()\n    if shift_active and key_event in shifted_map:\n        return shifted_map[key_event]\n    if len(key_label) == 1:\n        return key_label\n    return None"}
