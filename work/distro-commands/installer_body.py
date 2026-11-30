import fcntl
import hashlib
import importlib.util
import os
from pathlib import Path
import stat
import sys
import tempfile
import types

TARGET=Path.home()/'.local/share/vboard-local-vault'
BACKUP=TARGET/'distro-commands-backup-r1'
MODE=sys.argv[1]


def read_owned(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid():
            raise ValueError(f'Expected a regular file owned by you: {path}')
        with os.fdopen(fd,'rb',closefd=False) as stream: data=stream.read(1_000_001)
        if len(data)>1_000_000: raise ValueError(f'Unexpectedly large program file: {path}')
        return data
    finally: os.close(fd)


def owned_directory(path):
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid():
        raise ValueError(f'Expected a real directory owned by you: {path}')


def write_atomic(path,content):
    if path.is_symlink(): raise ValueError(f'Refusing to replace a symbolic link: {path}')
    fd,temporary=tempfile.mkstemp(prefix='.distros-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
        directory_fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(directory_fd)
        finally: os.close(directory_fd)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def check_source():
    for name,digest in REQUIRED_HASHES.items():
        if hashlib.sha256(read_owned(TARGET/name)).hexdigest()!=digest:
            raise ValueError(f'Your installed toolbar differs from the reviewed version: {TARGET/name}. No files changed.')
    if importlib.util.find_spec('PySide6') is None:
        raise ValueError('The existing PySide6 dependency is missing. No files changed.')
    for name,source in UPDATED.items():
        if name.endswith('.py'): compile(source,name,'exec')
    model=types.ModuleType('accessibility_model');sys.modules['accessibility_model']=model
    exec(compile(read_owned(TARGET/'accessibility_model.py'),'accessibility_model.py','exec'),model.__dict__)
    profiles=types.ModuleType('command_profiles')
    exec(compile(UPDATED['command_profiles.py'],'command_profiles.py','exec'),profiles.__dict__)
    try:
        profiles.validate_profiles(profiles.profile_file().read())
    except model.ConfigError as exc:
        raise ValueError(str(exc)) from None
    print('Checked: installed toolbar; command settings; eight distribution profiles; Python compatibility.')


def main():
    if MODE=='--help':
        print('Vboard command distributions r1. No sudo.\n'
              '--check: read-only compatibility check\n'
              '--apply: add distro selector to the installed Commands window\n'
              '--undo: restore the previous Commands window; keep all saved lists\n'
              '--notes: show full instructions and affected paths\n'
              'Restart Vboard - Local Vault after applying or undoing.')
        return 0
    if MODE=='--notes': print(UPDATED['README-distros.txt']);return 0
    if MODE not in ('--check','--apply','--undo'): raise ValueError('Use --check, --apply or --undo.')
    if os.geteuid()==0: raise ValueError('Run as your normal desktop user, without sudo.')
    owned_directory(TARGET)
    lock=os.open(TARGET,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('Another toolbar update is running; try again after it finishes.') from None
        current={}
        for name,source in UPDATED.items():
            path=TARGET/name
            value=read_owned(path) if path.exists() or path.is_symlink() else None
            original=ORIGINAL_UI.encode() if name=='accessibility_ui.py' else None
            if value not in (original,source.encode()) and (value is None or hashlib.sha256(value).hexdigest() not in PREVIOUS_HASHES.get(name,())):
                raise ValueError(f'This file differs from the reviewed versions. No files changed: {path}')
            current[name]=value
        if BACKUP.exists() or BACKUP.is_symlink():
            owned_directory(BACKUP)
            path=BACKUP/'accessibility_ui.py'
            if (path.exists() or path.is_symlink()) and read_owned(path)!=ORIGINAL_UI.encode():
                raise ValueError('A different Commands UI backup exists. No files changed.')
        if MODE!='--undo': check_source()
        if MODE=='--check':
            applied=all(current[n]==s.encode() for n,s in UPDATED.items() if n.endswith('.py')) and current['README-distros.txt'] is not None
            print('Distribution selector: '+('already applied' if applied else 'compatible')+'. No files changed.');return 0
        print('No sudo. Program paths for this change:')
        for name in UPDATED: print('  '+str(TARGET/name))
        print('Original UI backup: '+str(BACKUP/'accessibility_ui.py'))
        print('New settings on first selection change or edit: '+str(Path.home()/'.config/vboard/accessibility/command-profiles.json'))
        print('If the Commands helper fails to open, --undo restores its previous UI. Keyboard and PW files are not changed.',flush=True)
        if MODE=='--apply':
            BACKUP.mkdir(mode=0o700,exist_ok=True)
            if not (BACKUP/'accessibility_ui.py').exists(): write_atomic(BACKUP/'accessibility_ui.py',ORIGINAL_UI.encode())
        for name,previous in current.items():
            path=TARGET/name
            actual=read_owned(path) if path.exists() or path.is_symlink() else None
            if actual!=previous: raise ValueError('A program file changed during the update; retry.')
        # Add the imported module before its UI; restore the old UI before removing the module.
        desired=({name:source.encode() for name,source in UPDATED.items()} if MODE=='--apply' else
                 {'accessibility_ui.py':ORIGINAL_UI.encode(),'command_profiles.py':None,'README-distros.txt':None})
        changed=[]
        try:
            for name,content in desired.items():
                if content==current[name]: continue
                changed.append(name)
                if content is None: (TARGET/name).unlink()
                else: write_atomic(TARGET/name,content)
        except Exception:
            failed=[]
            for name in reversed(changed):
                try:
                    if current[name] is None: (TARGET/name).unlink(missing_ok=True)
                    else: write_atomic(TARGET/name,current[name])
                except Exception: failed.append(name)
            if failed:
                raise ValueError('Update failed and rollback could not finish. Keep this installer and send the error. UI backup: '+str(BACKUP/'accessibility_ui.py')) from None
            raise
        for name in changed: print(('Removed: ' if desired[name] is None else 'Updated: ')+str(TARGET/name))
        if MODE=='--apply':
            print('Existing command lists, shortcut settings and vault data were not changed by the installer.\nStatus: unconfirmed until you verify it on your desktop.')
            print('Distribution selector installed. Quit and reopen Vboard - Local Vault.')
        else:
            print('Previous Commands window restored. Saved per-distro lists are retained for reapplying.\nQuit and reopen Vboard - Local Vault.')
        return 0
    finally: os.close(lock)


if __name__=='__main__':
    try: raise SystemExit(main())
    except (OSError,ValueError,SyntaxError) as exc:
        print(f'Vboard command distributions: {exc}',file=sys.stderr);raise SystemExit(1)
