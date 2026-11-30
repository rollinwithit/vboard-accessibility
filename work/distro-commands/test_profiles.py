import copy,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import accessibility_model as model
import command_profiles as profiles

class ProfileTests(unittest.TestCase):
    def test_default_migration_preserves_every_legacy_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            file=model.command_file(directory); original=file.read()
            original['entries'].pop(2); original['entries'][0]['label']='My kernel command'
            original['entries'].append({'category':'Mine','label':'My VM','command':'ssh USER@HOST','note':'My custom entry'})
            file.save(original); before=file.path.read_bytes()
            value=profiles.profile_file(directory).read()
            self.assertEqual(value['profiles']['arch'],original['entries'])
            self.assertEqual(file.path.read_bytes(),before)
            self.assertFalse((Path(directory)/'command-profiles.json').exists())
            profiles.validate_profiles(value)
    def test_families_dont_leak_package_manager_or_service_commands(self):
        for name,_ in profiles.PROFILES:
            entries=profiles.starter_entries(name)
            model.validate_commands({'version':1,'entries':entries})
            commands=[e['command'] for e in entries]
            text='\n'.join(commands)
            if name!='arch': self.assertNotIn('pacman',text)
            if name not in ('ubuntu','debian'): self.assertNotIn('sudo apt ',text)
            if name=='alpine':
                self.assertNotIn('systemctl',text); self.assertNotIn('journalctl',text);self.assertNotIn('hostnamectl',text)
                self.assertIn('rc-status',commands)
            if name=='leap': self.assertIn('sudo zypper update',commands);self.assertNotIn('sudo zypper dup',commands)
            if name=='tumbleweed': self.assertIn('sudo zypper dup',commands);self.assertNotIn('sudo zypper update',commands)
    def test_existing_profile_file_does_not_reread_legacy_file(self):
        with tempfile.TemporaryDirectory() as directory:
            file=profiles.profile_file(directory);value=file.read();value['selected_profile']='ubuntu';file.save(value)
            (Path(directory)/'commands.json').write_text('invalid legacy JSON after upgrade')
            self.assertEqual(profiles.profile_file(directory).read(),value)
    def test_concurrent_change_is_never_overwritten_on_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            a=profiles.profile_file(directory);b=profiles.profile_file(directory)
            first=a.read();second=b.read();first['selected_profile']='debian';a.save(first)
            for _ in range(2):
                with self.assertRaises(model.ConfigError):b.save(second)
            self.assertEqual(a.read()['selected_profile'],'debian')
    def test_invalid_profile_or_multiline_command_rejected(self):
        value=profiles.defaults([]);value['selected_profile']='bad'
        with self.assertRaises(model.ConfigError):profiles.validate_profiles(value)
        value=profiles.defaults([]);value['profiles']['ubuntu'][0]['command']='pwd\n'
        with self.assertRaises(model.ConfigError):profiles.validate_profiles(value)

if __name__=='__main__': unittest.main()
