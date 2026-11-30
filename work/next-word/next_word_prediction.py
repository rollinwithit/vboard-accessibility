"""Local next-word suggestions. Holds at most two completed words in RAM.

No learning, text log, network requests, clipboard reads or settings writes.
Requires the reviewed prediction upgrade and existing PW privacy wrappers.
"""
import json
from pathlib import Path
import time

from prediction_upgrade import check_methods, plan_text, send_plan, valid_word

DATA = Path(__file__).with_name('next-word-english.json')
IDLE_SECONDS = 300


def validate_model(value):
    if not isinstance(value, dict) or value.get('format') != 'vboard-next-word-1':
        raise ValueError('The next-word model is invalid.')
    for name, size in (('bigrams', 1), ('trigrams', 2)):
        table = value.get(name)
        if not isinstance(table, dict) or not 100 <= len(table) <= 100000:
            raise ValueError('The next-word model is incomplete.')
        for context, choices in table.items():
            if not isinstance(context, str) or len(context.split(' ')) != size or not all(valid_word(w) for w in context.split(' ')):
                raise ValueError('The next-word model has an invalid context.')
            if not isinstance(choices, list) or not 1 <= len(choices) <= 20:
                raise ValueError('The next-word model has invalid choices.')
            seen = set()
            for item in choices:
                if not isinstance(item, list) or len(item) != 2:
                    raise ValueError('The next-word model has an invalid entry.')
                word, count = item
                if not valid_word(word) or type(count) is not int or not 1 <= count <= 10000000 or word in seen:
                    raise ValueError('The next-word model has an invalid entry.')
                seen.add(word)
    return value


def load_model(path=DATA):
    return validate_model(json.loads(Path(path).read_text(encoding='utf-8')))


class ContextualEngine:
    def __init__(self, original, model, clock=time.monotonic):
        self.original = original
        self.model = model
        self.clock = clock
        self.context = ()
        self.ready = False
        self.last_input = 0.0

    def __getattr__(self, name):
        return getattr(self.original, name)

    def clear_context(self):
        self.context = ()
        self.ready = False
        self.last_input = 0.0

    def expire(self):
        if self.context and self.clock() - self.last_input >= IDLE_SECONDS:
            self.clear_context()
            return True
        return False

    def complete(self, word):
        self.expire()
        word = word.lower()
        if not valid_word(word):
            self.clear_context()
            return
        self.context = (*self.context, word)[-2:]
        self.ready = True
        self.last_input = self.clock()

    def next_words(self, prefix=''):
        self.expire()
        if not self.context:
            return []
        choices = []
        if len(self.context) == 2:
            choices.extend(self.model['trigrams'].get(' '.join(self.context), ()))
        choices.extend(self.model['bigrams'].get(self.context[-1], ()))
        result = []
        for word, _count in choices:
            if word.startswith(prefix) and word not in result:
                result.append(word)
        return result

    def get_suggestions(self, prefix, limit=5):
        self.expire()
        if not isinstance(prefix, str) or type(limit) is not int or limit <= 0:
            return []
        limit = min(limit, 20)
        if not prefix:
            return self.next_words()[:limit] if self.ready else []
        base = self.original.get_suggestions(prefix, limit)
        contextual = self.next_words(prefix.lower())
        # Leave room for the existing common-word completions as well.
        result = contextual[:min(3, limit)]
        for word in base + contextual:
            if word not in result:
                result.append(word)
        return result[:limit]


def engine_for(window):
    engine = getattr(window, 'suggestion_engine', None)
    return engine if isinstance(engine, ContextualEngine) else None


def prediction_allowed(window):
    return (window.text_prediction_enabled and
            not getattr(window, '_local_vault_private', False))


def check_source(package=Path('/usr/share/vboard/vboard')):
    check_methods((package/'window.py').read_text(encoding='utf-8'), 'VirtualKeyboard', REFERENCE_EXTRA)


def install_next_word(window_module, model=None):
    check_source()
    model = load_model() if model is None else validate_model(model)
    cls = window_module.VirtualKeyboard
    original_engine = window_module.HunspellSuggestionEngine
    window_module.HunspellSuggestionEngine = lambda: ContextualEngine(original_engine(), model)
    original_track = cls.track_current_word
    original_update = cls.update_suggestions
    original_click = cls.on_suggestion_clicked
    original_case = cls.apply_suggestion_case
    original_init = cls.__init__
    original_layout = cls.set_keyboard_layout
    original_caps = cls.toggle_caps_lock

    def clear(window):
        engine = engine_for(window)
        if engine is not None:
            engine.clear_context()

    def track(window, key_event, modifiers=None):
        engine = engine_for(window)
        if engine is not None:
            engine.expire()
            flags = window.modifiers if modifiers is None else modifiers
            if not prediction_allowed(window) or window.has_active_command_modifier(flags):
                engine.clear_context()
            elif key_event == 'Space':
                if window.current_word:
                    engine.complete(window.current_word)
            elif key_event == 'Backspace':
                if not window.current_word:
                    engine.clear_context()
                else:
                    engine.ready = False
                    engine.last_input = engine.clock()
            else:
                char = window.key_event_to_character(key_event, flags)
                if char and all(c.isalpha() or c in "'-" for c in char) and char.isascii():
                    engine.ready = False
                    engine.last_input = engine.clock()
                else:
                    engine.clear_context()
        return original_track(window, key_event, modifiers)

    def update(window):
        if not prediction_allowed(window):
            clear(window)
        engine = engine_for(window)
        if engine is not None:
            engine.expire()
        # Retain the existing privacy wrapper, including its blank/disabled bar.
        return original_update(window)

    def case(window, suggestion):
        result = original_case(window, suggestion)
        if not window.caps_lock_active and result.lower() == 'i':
            return 'I'
        return result

    def clicked(window, widget):
        engine = engine_for(window)
        if engine is None:
            return original_click(window, widget)
        if not prediction_allowed(window):
            clear(window)
            window.update_suggestions()
            return
        if widget not in window.suggestion_buttons or not widget.get_sensitive():
            return
        if engine.expire():
            window.update_suggestions()
            return
        suggestion = widget.get_label().strip()
        if not suggestion:
            return
        controller = window.gesture_controller
        gesture = (controller is not None and window.suggestion_override is not None
                   and controller.has_committed_text())
        try:
            if window.current_word or gesture:
                return original_click(window, widget)
            # An empty prefix is only accepted when we really inserted a separator
            # and the label is still one of this context's displayed predictions.
            expected = {window.apply_suggestion_case(w)
                        for w in engine.get_suggestions('', len(window.suggestion_buttons))}
            if not engine.ready or suggestion not in expected:
                return
            plan = plan_text(window, suggestion)
            if plan is None:
                return
            window.stop_key_repeat()
            window.reset_modifiers()
            send_plan(window, plan)
            window.current_word = suggestion
            window.emit_key('Space', {key: False for key in window.modifiers})
        except Exception:
            # A failed emission invalidates our view of the insertion point.
            clear(window)
            window.current_word = ''
            window.clear_suggestion_override(update=False)
            window.update_suggestions()
            raise

    def layout(window, *args, **kwargs):
        clear(window)
        return original_layout(window, *args, **kwargs)

    def caps(window):
        # Original Caps Lock clears current_word; don't leave the preceding
        # boundary marked ready after a partial word was abandoned.
        clear(window)
        return original_caps(window)

    def initialize(window, *args, **kwargs):
        original_init(window, *args, **kwargs)
        def expire():
            engine = engine_for(window)
            if engine is not None and engine.expire():
                window.update_suggestions()
            return True
        timer = window_module.GLib.timeout_add_seconds(30, expire)
        def hide(*_args):
            clear(window)
            window.current_word = ''
            window.clear_suggestion_override(update=False)
            window.update_suggestions()
        def destroy(*_args):
            clear(window)
            window_module.GLib.source_remove(timer)
        window.connect('hide', hide)
        window.connect('destroy', destroy)

    cls.__init__ = initialize
    cls.track_current_word = track
    cls.update_suggestions = update
    cls.on_suggestion_clicked = clicked
    cls.apply_suggestion_case = case
    cls.set_keyboard_layout = layout
    cls.toggle_caps_lock = caps


REFERENCE_EXTRA = {'set_keyboard_layout': "def set_keyboard_layout(self, layout_key):\n    normalized_layout = self.normalize_keyboard_layout(layout_key)\n    if normalized_layout == self.keyboard_layout:\n        return\n    self.keyboard_layout = normalized_layout\n    self.refresh_layout_character_lookup()\n    self.rebuild_keyboard_grid()\n    if self.gesture_controller is not None:\n        self.gesture_controller.refresh_layout_cache()\n        self.gesture_controller.queue_overlay_draw()\n    self.clear_suggestion_override(update=False)\n    self.current_word = ''\n    self.update_suggestions()\n    self.sync_tray_items()\n    self.save_settings()", 'toggle_caps_lock': "def toggle_caps_lock(self):\n    self.set_caps_lock_active(not self.caps_lock_active)\n    self.current_word = ''\n    self.update_suggestions()"}
