import ast, copy, importlib.util, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent))
import accessibility_model as model
import accessibility_toolbar as toolbar

class Device:
    def __init__(self,keys): self.keys=list(keys); self.events=[]
    def emit(self,key,value):
        assert key in self.keys
        self.events.append((key,value))

class Uinput(types.ModuleType):
    Device=Device
    def __getattr__(self,key):
        if key.startswith('KEY_'): return (1,key)
        raise AttributeError(key)

def module(name,source='',**values):
    mod=types.ModuleType(name); mod.__dict__.update(values); sys.modules[name]=mod
    if source: exec(compile(source,name,'exec'),mod.__dict__)
    return mod

def load_backend():
    package=module('vboard'); package.__path__=[]
    constants=module('vboard.constants',(ROOT/'work/constants-original.py').read_text())
    sys.modules['uinput']=Uinput('uinput')
    backend=module('vboard.input_backends',(ROOT/'work/input-backends-upstream.py').read_text())
    toolbar.patch_backend(backend,(ROOT/'work/input-backends-upstream.py').read_text())
    return backend,constants

class ModelTests(unittest.TestCase):
    def test_persist_and_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            first=model.shortcut_file(directory); second=model.shortcut_file(directory)
            value=first.read(); second.read()
            value['slots'][0]={'label':'Select all','key':'A','modifiers':['Ctrl']}
            first.save(value); self.assertEqual(model.shortcut_file(directory).read(),value)
            with self.assertRaises(model.ConfigError): second.save(value)
            self.assertEqual(first.path.stat().st_mode & 0o777,0o600)
    def test_command_validation_and_discovery_never_executes(self):
        model.validate_commands(model.DEFAULT_COMMANDS)
        bad=copy.deepcopy(model.DEFAULT_COMMANDS); bad['entries'][0]['command']='pwd\n'
        with self.assertRaises(model.ConfigError): model.validate_commands(bad)
        with tempfile.TemporaryDirectory() as directory:
            exe=Path(directory)/'never-run-me'; exe.write_text('#!/bin/sh\nexit 99\n'); exe.chmod(0o700)
            with patch.object(model.subprocess,'run',side_effect=AssertionError('unexpected execution')):
                entries=model.discover_commands(directory,include_fish=False)
            self.assertEqual([e['command'] for e in entries],['never-run-me'])
    def test_backend_registers_extra_keys_before_device_creation(self):
        backend,_=load_backend(); instance=backend.UInputBackend()
        self.assertTrue(set(model.KEYS)<=set(instance.key_map))
        for key in ['PrintScreen','PageUp','PageDown','Delete','F12']:
            instance.emit_key(key,{})
            self.assertEqual(instance.device.events[-2:],[(instance.key_map[key],1),(instance.key_map[key],0)])
    def test_exact_combo_releases_modifiers(self):
        backend,constants=load_backend()
        class Window:
            modifiers={name:True for name in constants.MODIFIER_KEYS}
            def stop_key_repeat(self): self.stopped=True
            def reset_modifiers(self): self.modifiers=dict.fromkeys(self.modifiers,False)
            def emit_key(self,key,flags): self.backend.emit_key(key,flags); self.reset_modifiers()
        window=Window(); window.backend=backend.UInputBackend()
        toolbar.send_combo(window,'C',['Ctrl','Shift'])
        names={v:k for k,v in window.backend.key_map.items()}
        events=[(names[k],value) for k,value in window.backend.device.events]
        self.assertEqual(events,[('Shift_L',1),('Ctrl_L',1),('C',1),('C',0),('Shift_L',0),('Ctrl_L',0)])
        self.assertFalse(any(window.modifiers.values()))

if __name__=='__main__': unittest.main()
