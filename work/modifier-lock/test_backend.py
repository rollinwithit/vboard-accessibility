import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'work/prediction'),str(ROOT/'work/toolbar')]
from test_toolbar import load_backend
import modifier_lock as locks


class BackendTests(unittest.TestCase):
    def setUp(self):
        module,_=load_backend()
        self.backend=locks.HeldBackend(module.UInputBackend())
        self.names={v:k for k,v in self.backend.key_map.items()}
    def events(self):
        return [(self.names[k],v) for k,v in self.backend.device.events]
    def test_real_control_down_persists_between_mouse_actions_and_keys(self):
        b=self.backend;b.hold('Ctrl_L')
        self.assertEqual(self.events(),[('Ctrl_L',1)])
        # Pointer events are produced by the user's separate mouse, so no
        # keyboard event occurs between external clicks.
        for _click in range(10):self.assertEqual(b.down,{'Ctrl_L'})
        b.emit_key('A',{'Ctrl_L':True})
        self.assertEqual(self.events(),[('Ctrl_L',1),('A',1),('A',0)])
        self.assertEqual(b.down,{'Ctrl_L'})
        b.unlock('Ctrl_L')
        self.assertEqual(self.events()[-1],('Ctrl_L',0));self.assertFalse(b.down)
    def test_exact_copy_suspends_unwanted_alt_and_shift_then_restores(self):
        b=self.backend
        for key in ('Ctrl_L','Alt_L','Shift_L'):b.hold(key)
        b.device.events.clear();b.emit_key('C',{'Ctrl_L':True})
        events=self.events();key_index=events.index(('C',1))
        before=events[:key_index]
        self.assertIn(('Alt_L',0),before);self.assertIn(('Shift_L',0),before)
        self.assertNotIn(('Ctrl_L',0),events)
        self.assertEqual(b.down,{'Ctrl_L','Alt_L','Shift_L'})
        self.assertIn(('Alt_L',1),events[key_index:]);self.assertIn(('Shift_L',1),events[key_index:])
    def test_temporary_modifier_is_released_but_lock_remains(self):
        b=self.backend;b.hold('Ctrl_R');b.device.events.clear()
        b.emit_key('C',{'Ctrl_R':True,'Shift_L':True})
        self.assertEqual(self.events(),[('Shift_L',1),('C',1),('C',0),('Shift_L',0)])
        self.assertEqual(b.down,{'Ctrl_R'})
    def test_key_emission_failure_releases_all_possible_presses(self):
        b=self.backend;b.hold('Ctrl_L');original=b.device.emit
        def fail_once(key,value):
            original(key,value)
            if self.names[key]=='C' and value==1:raise OSError('simulated sync failure')
        b.device.emit=fail_once
        with self.assertRaises(OSError):b.emit_key('C',{'Ctrl_L':True,'Shift_L':True})
        self.assertFalse(b.down);self.assertFalse(b.locked)
        self.assertIn(('C',0),self.events());self.assertIn(('Ctrl_L',0),self.events())
    def test_failed_release_remains_visible_and_can_be_retried(self):
        b=self.backend;b.hold('Alt_L');original=b.device.emit
        def fail_release(key,value):
            if value==0:raise OSError('simulated device failure')
            original(key,value)
        b.device.emit=fail_release
        self.assertFalse(b.release_all());self.assertEqual(b.locked,{'Alt_L'})
        b.device.emit=original
        self.assertTrue(b.release_all());self.assertFalse(b.locked)
    def test_source_guards_accept_reviewed_source_and_reject_changed_emitter(self):
        source=(ROOT/'work/input-backends-upstream.py').read_text()
        locks.check_methods(source,'UInputBackend',locks.REFERENCE_BACKEND)
        with self.assertRaises(ValueError):
            locks.check_methods(source.replace('self.device.emit(key_event, 0)','self.device.emit(key_event, 1)'),
                                'UInputBackend',locks.REFERENCE_BACKEND)


if __name__=='__main__':unittest.main()
