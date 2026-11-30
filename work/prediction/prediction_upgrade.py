"""Offline English completion ranking and one trailing space per chosen word.
No network, learning, typing log, clipboard access, or new settings writes.
"""
import ast
import bisect
import heapq
import json
from pathlib import Path
import re

PACKAGE=Path('/usr/share/vboard/vboard')
DATA=Path(__file__).with_name('prediction-english.json')
WORD=re.compile("[a-z]+(?:['-][a-z]+)*\\Z")


def valid_word(word):
    return isinstance(word,str) and (2<=len(word)<=32 or word in ('a','i')) and WORD.fullmatch(word) is not None


def load_frequencies(path=DATA):
    return validate_frequencies(json.loads(Path(path).read_text(encoding='utf-8')))


def validate_frequencies(value):
    if not isinstance(value,dict) or value.get('format')!='vboard-english-frequency-1':
        raise ValueError('The prediction frequency file is invalid.')
    words=value.get('words')
    if not isinstance(words,dict) or not 1000<=len(words)<=100000:
        raise ValueError('The prediction word list is incomplete.')
    if any(not valid_word(w) or type(rank) is not int or not 0<=rank<=1000 for w,rank in words.items()):
        raise ValueError('The prediction word list has invalid entries.')
    return words


class RankedCompletionEngine:
    def __init__(self,original,frequencies=None):
        self.original=original
        self.frequencies=frequencies
        self.loaded=False
        self.words=[]
        self.completion_words=[]

    def __getattr__(self,name): return getattr(self.original,name)

    def ensure_loaded(self):
        if self.loaded:return
        self.original.ensure_loaded()
        frequencies=self.frequencies if self.frequencies is not None else load_frequencies()
        self.frequencies=frequencies
        self.completion_words=sorted(set(frequencies)|{w for w in self.original.words if valid_word(w)})
        # Keep the existing gesture dictionary when present.
        self.words=self.original.words or self.completion_words
        self.loaded=True

    def get_suggestions(self,prefix,limit=5):
        if not isinstance(prefix,str) or not prefix or len(prefix)>32 or not prefix.isascii():return []
        prefix=prefix.lower()
        if not prefix[0].isalpha() or any(c not in "abcdefghijklmnopqrstuvwxyz'-" for c in prefix):return []
        if not isinstance(limit,int) or limit<=0:return []
        self.ensure_loaded()
        start=bisect.bisect_left(self.completion_words,prefix)
        end=bisect.bisect_right(self.completion_words,prefix+'\uffff')
        def score(word):return (self.frequencies.get(word,1001),len(word),word)
        return heapq.nsmallest(min(limit,20),self.completion_words[start:end],key=score)


def check_methods(source,class_name,expected):
    tree=ast.parse(source)
    cls=next((node for node in tree.body if isinstance(node,ast.ClassDef) and node.name==class_name),None)
    if cls is None:raise ValueError(f'Vboard {class_name} has changed; no files changed.')
    methods={node.name:node for node in cls.body if isinstance(node,ast.FunctionDef)}
    for name,reference in expected.items():
        actual=methods.get(name)
        if actual is None or ast.dump(actual,include_attributes=False)!=ast.dump(ast.parse(reference).body[0],include_attributes=False):
            raise ValueError(f'Vboard {class_name}.{name} has changed; send its source file for review.')


def check_source(package=PACKAGE):
    check_methods((package/'window.py').read_text(encoding='utf-8'),'VirtualKeyboard',REFERENCE_WINDOW)
    check_methods((package/'suggestions.py').read_text(encoding='utf-8'),'HunspellSuggestionEngine',REFERENCE_ENGINE)
    check_methods((package/'gesture.py').read_text(encoding='utf-8'),'GestureTypingController',REFERENCE_GESTURE)


def plan_text(window,text):
    plan=[]
    for char in text:
        key,flags=window.character_to_key_event(char)
        if key is None:return None
        plan.append((key,flags))
    return plan


def send_plan(window,plan):
    for key,flags in plan:
        try:window.backend.emit_key(key,flags)
        except Exception:
            # Best-effort release for the failing key and any Shift it required.
            backend=window.backend
            if hasattr(backend,'device') and hasattr(backend,'key_map'):
                for token in [key]+[name for name,active in flags.items() if active]:
                    try:backend.device.emit(backend.key_map[token],0)
                    except Exception:pass
            raise


def on_suggestion_clicked(window,widget):
    # Explicitly guard stale clicks while PW has suppressed prediction.
    if getattr(window,'_local_vault_private',False) or not window.text_prediction_enabled:return
    if not widget.get_sensitive():return
    suggestion=widget.get_label().strip()
    if not suggestion:return
    controller=window.gesture_controller
    gesture=(controller is not None and window.suggestion_override is not None and controller.has_committed_text())
    if gesture:
        if suggestion not in window.suggestion_override or plan_text(window,suggestion) is None:return
    else:
        prefix=window.current_word
        if not prefix or not suggestion.casefold().startswith(prefix.casefold()):return
        plan=plan_text(window,suggestion[len(prefix):])
        if plan is None:return
    window.stop_key_repeat()
    window.reset_modifiers()
    if gesture:
        if not controller.replace_committed_word(suggestion):return
    else:
        send_plan(window,plan)
        window.current_word=suggestion
    # The normal Space path clears the prefix and gesture's pending auto-space.
    # Thus a subsequent gesture does not insert a second space.
    window.emit_key('Space',{key:False for key in window.modifiers})


def apply_suggestion_case(window,suggestion):
    prefix=window.current_word
    if window.caps_lock_active or (len(prefix)>1 and prefix.isupper()):return suggestion.upper()
    if prefix[:1].isupper():return suggestion[:1].upper()+suggestion[1:]
    return suggestion


def install_prediction(window_module):
    check_source()
    frequencies=load_frequencies()
    original_engine=window_module.HunspellSuggestionEngine
    window_module.HunspellSuggestionEngine=lambda:RankedCompletionEngine(original_engine(),frequencies)
    cls=window_module.VirtualKeyboard
    cls.on_suggestion_clicked=on_suggestion_clicked
    cls.apply_suggestion_case=apply_suggestion_case

REFERENCE_WINDOW = {'emit_key': 'def emit_key(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    if self.gesture_controller is not None:\n        self.gesture_controller.note_non_gesture_key()\n    self.track_current_word(key_event, active_modifiers)\n    self.backend.emit_key(key_event, active_modifiers)\n    self.reset_modifiers()', 'emit_text': 'def emit_text(self, text):\n    for char in text:\n        key_event, modifiers = self.character_to_key_event(char)\n        if key_event is None:\n            continue\n        self.backend.emit_key(key_event, modifiers)', 'clear_suggestion_override': 'def clear_suggestion_override(self, update=False):\n    has_gesture_commit = self.gesture_controller is not None and self.gesture_controller.has_committed_text()\n    if self.suggestion_override is None and (not has_gesture_commit):\n        return\n    self.suggestion_override = None\n    if self.gesture_controller is not None:\n        self.gesture_controller.clear_committed_text()\n    if update:\n        self.update_suggestions()', 'track_current_word': 'def track_current_word(self, key_event, modifiers=None):\n    active_modifiers = self.modifiers if modifiers is None else modifiers\n    self.clear_suggestion_override(update=False)\n    if not self.text_prediction_enabled:\n        self.current_word = \'\'\n        return\n    if self.has_active_command_modifier(active_modifiers):\n        self.current_word = \'\'\n        self.update_suggestions()\n        return\n    if key_event == \'Backspace\':\n        self.current_word = self.current_word[:-1]\n        self.update_suggestions()\n        return\n    if key_event in {\'Space\', \'Tab\', \'Enter\', \'Esc\', \'CapsLock\', \'←\', \'→\', \'↑\', \'↓\'}:\n        self.current_word = \'\'\n        self.update_suggestions()\n        return\n    typed_char = self.key_event_to_character(key_event, active_modifiers)\n    if typed_char and all((char.isalpha() or char in {"\'", \'-\'} for char in typed_char)):\n        self.current_word += typed_char\n    else:\n        self.current_word = \'\'\n    self.update_suggestions()', 'update_suggestions': "def update_suggestions(self):\n    if not self.text_prediction_enabled:\n        suggestions = []\n    elif self.suggestion_override is not None:\n        suggestions = self.suggestion_override\n    else:\n        suggestions = self.suggestion_engine.get_suggestions(self.current_word, SUGGESTION_LIMIT)\n    for index, button in enumerate(self.suggestion_buttons):\n        style_context = button.get_style_context()\n        if index < len(suggestions):\n            label = suggestions[index]\n            if self.suggestion_override is None:\n                label = self.apply_suggestion_case(label)\n            button.set_label(label)\n            button.set_sensitive(True)\n            style_context.add_class('has-suggestion')\n        else:\n            button.set_label(' ')\n            button.set_sensitive(False)\n            style_context.remove_class('has-suggestion')\n        button.show()\n    self.suggestion_revealer.set_reveal_child(self.text_prediction_enabled)", 'apply_suggestion_case': 'def apply_suggestion_case(self, suggestion):\n    if self.current_word.isupper():\n        return suggestion.upper()\n    if self.current_word[:1].isupper() and self.current_word[1:].islower():\n        return suggestion.capitalize()\n    return suggestion', 'on_suggestion_clicked': 'def on_suggestion_clicked(self, widget):\n    suggestion = widget.get_label().strip()\n    if not suggestion:\n        return\n    if self.gesture_controller is not None and self.suggestion_override is not None and self.gesture_controller.has_committed_text():\n        self.gesture_controller.replace_committed_word(suggestion)\n        return\n    if not self.current_word:\n        return\n    completion = suggestion[len(self.current_word):]\n    if not completion:\n        return\n    for modifier in MODIFIER_KEYS:\n        if self.modifiers[modifier]:\n            self.update_modifier(modifier, False)\n    for char in completion:\n        key_event, modifiers = self.character_to_key_event(char)\n        if key_event is None:\n            continue\n        self.backend.emit_key(key_event, modifiers)\n    self.current_word = suggestion\n    self.update_suggestions()', 'character_to_key_event': "def character_to_key_event(self, char):\n    modifiers = {modifier: False for modifier in MODIFIER_KEYS}\n    if char == ' ':\n        return ('Space', modifiers)\n    key_event_with_shift = self.layout_character_lookup.get(char)\n    if key_event_with_shift is not None:\n        key_event, needs_shift = key_event_with_shift\n        if self.caps_lock_active and char.isalpha():\n            needs_shift = not needs_shift\n        if needs_shift:\n            modifiers['Shift_L'] = True\n        return (key_event, modifiers)\n    return (None, modifiers)"}

REFERENCE_ENGINE = {'__init__': 'def __init__(self):\n    self.words = []\n    self.dictionary_path = None\n    self.loaded = False', 'ensure_loaded': "def ensure_loaded(self):\n    if self.loaded:\n        return\n    self.loaded = True\n    self.dictionary_path = self.find_dictionary_path()\n    if self.dictionary_path is None:\n        return\n    words = set()\n    try:\n        with open(self.dictionary_path, 'r', encoding='utf-8', errors='ignore') as handle:\n            for index, line in enumerate(handle):\n                if index == 0 and line.strip().isdigit():\n                    continue\n                word = self.parse_dictionary_line(line)\n                if word is not None:\n                    words.add(word)\n    except OSError as exc:\n        print(f'Warning: Could not read Hunspell dictionary ({exc}). Suggestions disabled.')\n        self.dictionary_path = None\n        return\n    self.words = sorted(words)", 'get_suggestions': 'def get_suggestions(self, prefix, limit=SUGGESTION_LIMIT):\n    self.ensure_loaded()\n    prefix = self.normalize_word(prefix)\n    if not prefix or not self.words:\n        return []\n    start_index = bisect.bisect_left(self.words, prefix)\n    matches = []\n    for word in self.words[start_index:]:\n        if not word.startswith(prefix):\n            break\n        if word == prefix:\n            continue\n        matches.append(word)\n        if len(matches) >= 50:\n            break\n    matches.sort(key=lambda word: (len(word), word))\n    return matches[:limit]', 'normalize_word': 'def normalize_word(self, word):\n    if not word or not word.isascii():\n        return None\n    normalized = word.strip().lower()\n    if len(normalized) < 2:\n        return None\n    if any((char not in SUPPORTED_WORD_CHARS for char in normalized)):\n        return None\n    if not any((char.isalpha() for char in normalized)):\n        return None\n    return normalized'}

REFERENCE_GESTURE = {'has_committed_text': 'def has_committed_text(self):\n    return bool(self.gesture_committed_text)', 'clear_committed_text': "def clear_committed_text(self):\n    self.gesture_committed_text = ''", 'note_non_gesture_key': 'def note_non_gesture_key(self):\n    self.auto_space_pending = False', 'replace_committed_word': "def replace_committed_word(self, suggestion):\n    suggestion = suggestion.strip()\n    if not suggestion or not self.gesture_committed_text:\n        return False\n    if suggestion == self.gesture_committed_text:\n        return True\n    empty_modifiers = {modifier: False for modifier in self.keyboard.modifiers}\n    for _ in self.gesture_committed_text:\n        self.keyboard.backend.emit_key('Backspace', empty_modifiers)\n    self.keyboard.emit_text(suggestion)\n    self.keyboard.current_word = suggestion\n    self.gesture_committed_text = suggestion\n    if self.keyboard.suggestion_override is not None:\n        remaining = [word for word in self.keyboard.suggestion_override if word != suggestion]\n        self.keyboard.suggestion_override = [suggestion] + remaining\n    self.keyboard.update_suggestions()\n    return True"}
