import ast,copy,importlib.util,sys,tempfile,time,types,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'work/toolbar'))
from test_toolbar import module,load_backend
import prediction_upgrade as upgrade
backend,constants=load_backend()
source=(ROOT/'work/prediction/upstream-suggestions.py').read_text()
suggestion_module=module('vboard.suggestions',source)
window_source=(ROOT/'work/window-original.py').read_text()
cls=next(n for n in ast.parse(window_source).body if isinstance(n,ast.ClassDef) and n.name=='VirtualKeyboard')
names=('emit_key','emit_text','track_current_word','clear_suggestion_override','has_active_command_modifier','key_event_to_character','reset_modifiers','update_suggestions','character_to_key_event')
methods={n.name:ast.unparse(n) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in names}
class Style:
    def add_class(self,*a):pass
    def remove_class(self,*a):pass
class Button:
    def __init__(self,text=''):self.text=text;self.sensitive=True
    def get_label(self):return self.text
    def set_label(self,text):self.text=text
    def get_sensitive(self):return self.sensitive
    def set_sensitive(self,value):self.sensitive=value
    def get_style_context(self):return Style()
    def show(self):pass
class Revealer:
    def set_reveal_child(self,value):pass

namespace={'MODIFIER_KEYS':constants.MODIFIER_KEYS,'COMMAND_MODIFIER_KEYS':constants.COMMAND_MODIFIER_KEYS,'SUGGESTION_LIMIT':5}
for text in methods.values():exec(text,namespace)
class Window:
    def __init__(self,prefix='th',engine=None):
        self.modifiers=dict.fromkeys(constants.MODIFIER_KEYS,False)
        self.backend=backend.UInputBackend();self.text_prediction_enabled=True;self._local_vault_private=False
        self.current_word=prefix;self.gesture_controller=None;self.suggestion_override=None;self.caps_lock_active=False
        self.suggestion_buttons=[Button() for _ in range(5)];self.suggestion_revealer=Revealer()
        self.suggestion_engine=engine or new_engine()
        self.layout_character_lookup={char:(char.upper(),False) for char in 'abcdefghijklmnopqrstuvwxyz'}
        self.layout_character_lookup.update({char:(char,True) for char in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'})
        self.layout_character_lookup.update({"'":("'",False),'-':('-',False)})
    def stop_key_repeat(self):self.repeat_stopped=True
    def update_modifier(self,key,value):self.modifiers[key]=value
    def update_key_labels(self):pass
    def get_active_key_labels(self):return {}
    def get_active_shifted_map(self):return {}
    apply_suggestion_case=upgrade.apply_suggestion_case
for name in names:setattr(Window,name,namespace[name])


def new_engine(extra=()):
    original=suggestion_module.HunspellSuggestionEngine();original.loaded=True;original.words=sorted(set(extra))
    return upgrade.RankedCompletionEngine(original,upgrade.load_frequencies())


def output(window):
    names={event:key for key,event in window.backend.key_map.items()}
    letters=[];shift=False
    for event,pressed in window.backend.device.events:
        key=names[event]
        if key=='Shift_L':shift=bool(pressed);continue
        if not pressed:continue
        if key=='Space':letters.append(' ')
        elif key=='Backspace':letters.append('<BS>')
        elif len(key)==1:letters.append(key.upper() if shift else key.lower())
        else:letters.append('<'+key+'>')
    return ''.join(letters)

class PredictionTests(unittest.TestCase):
    def test_common_frequency_ranking_early_prefix_and_dictionary_fallback(self):
        engine=new_engine(['thzzzzspecial'])
        self.assertEqual(engine.get_suggestions('th'),['the','that','this','they','their'])
        self.assertIn('the',engine.get_suggestions('t'))
        self.assertEqual(engine.get_suggestions('thzz'),['thzzzzspecial'])
        self.assertIn("don't",engine.get_suggestions("don'"))
        self.assertIn('proxmox',engine.get_suggestions('proxm'))
        self.assertEqual(engine.get_suggestions(''),[])
        self.assertEqual(engine.get_suggestions('user@'),[])
    def test_normal_click_adds_suffix_and_one_space(self):
        window=Window();window.modifiers['Ctrl_L']=True
        upgrade.on_suggestion_clicked(window,Button('there'))
        self.assertEqual(output(window),'ere ');self.assertEqual(window.current_word,'')
        self.assertFalse(any(window.modifiers.values()))
        self.assertTrue(all(not b.sensitive for b in window.suggestion_buttons))
        upgrade.on_suggestion_clicked(window,Button('there'))
        self.assertEqual(output(window),'ere ')
    def test_fully_typed_word_click_adds_space_only(self):
        window=Window('hello');upgrade.on_suggestion_clicked(window,Button('hello'))
        self.assertEqual(output(window),' ')
    def test_titlecase_after_one_uppercase_letter_and_caps_lock(self):
        window=Window('T')
        self.assertEqual(upgrade.apply_suggestion_case(window,'there'),'There')
        upgrade.on_suggestion_clicked(window,Button('There'));self.assertEqual(output(window),'here ')
        window=Window('TH');self.assertEqual(upgrade.apply_suggestion_case(window,'there'),'THERE')
        window=Window('T');window.caps_lock_active=True
        self.assertEqual(upgrade.apply_suggestion_case(window,'there'),'THERE')
    def test_private_disabled_and_unmappable_or_nonprefix_suggestions_emit_nothing(self):
        window=Window('th');window._local_vault_private=True
        upgrade.on_suggestion_clicked(window,Button('there'));self.assertEqual(output(window),'')
        window._local_vault_private=False;window.text_prediction_enabled=False
        upgrade.on_suggestion_clicked(window,Button('there'));self.assertEqual(output(window),'')
        window.text_prediction_enabled=True
        for candidate in ('another','théré'):
            upgrade.on_suggestion_clicked(window,Button(candidate));self.assertEqual(output(window),'')
    def test_gesture_choice_clears_pending_space_and_commit(self):
        gesture_source=ast.parse((ROOT/'work/prediction/upstream-gesture.py').read_text())
        cls=next(n for n in gesture_source.body if isinstance(n,ast.ClassDef) and n.name=='GestureTypingController')
        ns={}
        for node in cls.body:
            if isinstance(node,ast.FunctionDef) and node.name in ('replace_committed_word','has_committed_text','note_non_gesture_key','clear_committed_text'):
                exec(ast.unparse(node),ns)
        Gesture=type('Gesture',(),{name:ns[name] for name in ns if not name.startswith('__')})
        for choice,expected in [('hello',' '),('help','<BS>'*5+'help ')]:
            window=Window('hello');controller=Gesture();controller.keyboard=window
            controller.gesture_committed_text='hello';controller.auto_space_pending=True
            window.gesture_controller=controller;window.suggestion_override=['hello','help']
            upgrade.on_suggestion_clicked(window,Button(choice))
            self.assertEqual(output(window),expected);self.assertFalse(controller.auto_space_pending)
            self.assertFalse(controller.has_committed_text());self.assertIsNone(window.suggestion_override)
    def test_both_vault_integrations_still_suppress_prediction(self):
        # Use actual original/hour-session wrappers around our window class.
        for folder in ('local-vault','session-60'):
            class PrivateWindow(Window):
                def create_row(self,*a):pass
                def enable_gesture_typing(self,*a,**kw):pass
            mod=types.SimpleNamespace(Gtk=None,GLib=None,VirtualKeyboard=PrivateWindow)
            namespace={};exec((ROOT/'work'/folder/'integration.py').read_text(),namespace)
            namespace['install_patches'](mod)
            window=PrivateWindow('abc');window._local_vault_private=True
            window.track_current_word('X');window.update_suggestions()
            self.assertEqual(window.current_word,'');self.assertTrue(all(not b.sensitive for b in window.suggestion_buttons))
            upgrade.on_suggestion_clicked(window,Button('abcd'));self.assertEqual(output(window),'')
    def test_guards_parse_both_sources_on_current_interpreter(self):
        upgrade.check_methods(window_source,'VirtualKeyboard',upgrade.REFERENCE_WINDOW)
        upgrade.check_methods(source,'HunspellSuggestionEngine',upgrade.REFERENCE_ENGINE)
        upgrade.check_methods((ROOT/'work/prediction/upstream-gesture.py').read_text(),'GestureTypingController',upgrade.REFERENCE_GESTURE)
        with self.assertRaises(ValueError):upgrade.check_methods(window_source.replace('completion = suggestion[len(self.current_word):]','completion = suggestion'),'VirtualKeyboard',upgrade.REFERENCE_WINDOW)

if __name__=='__main__':
    unittest.main()
