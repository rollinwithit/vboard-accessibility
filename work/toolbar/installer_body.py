import ast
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
BACKUP=TARGET/'toolbar-backup-r1'
MODE=sys.argv[1]


def read_owned(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid():
            raise ValueError(f'Expected a regular file owned by you: {path}')
        with os.fdopen(fd,'rb',closefd=False) as stream: content=stream.read(1_000_001)
        if len(content)>1_000_000: raise ValueError(f'Unexpectedly large program file: {path}')
        return content
    finally: os.close(fd)


def owned_directory(path):
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid():
        raise ValueError(f'Expected a real directory owned by you: {path}')


def write_atomic(path,content):
    if path.is_symlink(): raise ValueError(f'Refusing to replace a symbolic link: {path}')
    fd,temporary=tempfile.mkstemp(prefix='.toolbar-',dir=path.parent)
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
    compat=read_owned(TARGET/'compatibility.py')
    if hashlib.sha256(compat).hexdigest()!=COMPAT_HASH:
        raise ValueError('Your Local Vault compatibility checker differs from the reviewed version. No files changed.')
    namespace={'__name__':'toolbar_compatibility'}
    exec(compile(compat,str(TARGET/'compatibility.py'),'exec'),namespace)
    namespace['check_source']()
    # Validate embedded code in memory; no imports from new files before installation.
    model=types.ModuleType('accessibility_model');sys.modules['accessibility_model']=model
    exec(compile(FILES['accessibility_model.py'],'accessibility_model.py','exec'),model.__dict__)
    toolbar=types.ModuleType('accessibility_toolbar');sys.modules['accessibility_toolbar']=toolbar
    exec(compile(FILES['accessibility_toolbar.py'],'accessibility_toolbar.py','exec'),toolbar.__dict__)
    source=Path('/usr/share/vboard/vboard/input_backends.py').read_text(encoding='utf-8')
    toolbar.backend_init_node(source)
    toolbar.check_header_source(Path('/usr/share/vboard/vboard/window.py').read_text(encoding='utf-8'))
    try: import uinput
    except ImportError: raise ValueError('python-uinput is missing. No files changed.') from None
    missing=[name for name in toolbar.EXTRA_NAMES.values() if not hasattr(uinput,name)]
    if missing: raise ValueError('python-uinput lacks required key constants: '+', '.join(missing))
    for name,source in FILES.items():
        if name.endswith('.py'): compile(source,name,'exec')
    print('Checked: header controls; PrintScreen/navigation/function keys; custom shortcuts; command window.')


def main():
    if MODE=='--help':
        print('Vboard accessibility toolbar r1. Run as your desktop user, without sudo.\n'
              '--check: read-only compatibility check\n'
              '--apply: add toolbar to Vboard - Local Vault\n'
              '--undo: restore its original header; keep saved shortcut/command preferences\n'
              'Restart Vboard - Local Vault after applying or undoing. PW and vault data are unchanged.')
        return 0
    if MODE not in ('--check','--apply','--undo'): raise ValueError('Use --check, --apply or --undo.')
    if os.geteuid()==0: raise ValueError('Run as your normal desktop user, without sudo.')
    owned_directory(TARGET)
    lock=os.open(TARGET,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('Another toolbar update is running; try again when it finishes.') from None
        launcher=read_owned(TARGET/'launcher.py')
        if launcher not in (ORIGINAL_LAUNCHER.encode(),UPDATED_LAUNCHER.encode()):
            raise ValueError('Your launcher.py differs from the reviewed version. No files changed; send that program file for review.')
        current={}
        for name,source in FILES.items():
            path=TARGET/name
            content=read_owned(path) if path.exists() or path.is_symlink() else None
            if content is not None and content!=source.encode() and hashlib.sha256(content).hexdigest() not in PREVIOUS_HASHES.get(name,()):
                raise ValueError(f'A different add-on file already exists; no files changed: {path}')
            current[name]=content
        if BACKUP.exists() or BACKUP.is_symlink():
            owned_directory(BACKUP)
            path=BACKUP/'launcher.py'
            if (path.exists() or path.is_symlink()) and read_owned(path)!=ORIGINAL_LAUNCHER.encode():
                raise ValueError('A different launcher backup exists. No files changed.')
        if MODE!='--undo': check_source()
        if MODE=='--check':
            applied=launcher==UPDATED_LAUNCHER.encode() and all(c is not None for c in current.values())
            print('Toolbar: '+('already applied' if applied else 'compatible')+'. No files changed.');return 0
        print('This update needs no sudo. A package incompatibility could prevent the custom launcher starting; --undo restores it.')
        print('Program paths for this change:')
        for name in ['launcher.py',*FILES]: print('  '+str(TARGET/name))
        print('Original launcher backup: '+str(BACKUP/'launcher.py'),flush=True)
        if MODE=='--apply':
            BACKUP.mkdir(mode=0o700,exist_ok=True)
            if not (BACKUP/'launcher.py').exists(): write_atomic(BACKUP/'launcher.py',ORIGINAL_LAUNCHER.encode())
        if read_owned(TARGET/'launcher.py')!=launcher: raise ValueError('Launcher changed during the update; retry.')
        for name,content in current.items():
            path=TARGET/name
            actual=read_owned(path) if path.exists() or path.is_symlink() else None
            if content!=actual: raise ValueError('An add-on file changed during the update; retry.')
        # Install helpers before activating the launcher. Restore the launcher before removing helpers.
        desired=({**{n:s.encode() for n,s in FILES.items()},'launcher.py':UPDATED_LAUNCHER.encode()}
                 if MODE=='--apply' else {'launcher.py':ORIGINAL_LAUNCHER.encode(),**{n:None for n in FILES}})
        previous={**current,'launcher.py':launcher};changed=[]
        try:
            for name,content in desired.items():
                if content==previous[name]: continue
                changed.append(name)
                if content is None: (TARGET/name).unlink()
                else: write_atomic(TARGET/name,content)
        except Exception:
            failed=[]
            for name in reversed(changed):
                try:
                    if previous[name] is None: (TARGET/name).unlink(missing_ok=True)
                    else: write_atomic(TARGET/name,previous[name])
                except Exception: failed.append(name)
            if failed:
                raise ValueError('Update failed and rollback could not finish. Keep this installer and send the error for help. Launcher backup: '+str(BACKUP/'launcher.py')) from None
            raise
        for name in changed: print(('Removed: ' if desired[name] is None else 'Updated: ')+str(TARGET/name))
        if MODE=='--apply':
            print('Program backup: '+str(BACKUP/'launcher.py'))
            print('Settings on first save: '+str(Path.home()/'.config/vboard/accessibility'))
            print('Status: unconfirmed until you verify it on your desktop. PW, passwords and vault session settings were not changed.')
            print('Toolbar installed. Quit and reopen Vboard - Local Vault.')
        else:
            print('Original launcher restored. Saved custom buttons and commands were kept.\nQuit and reopen Vboard - Local Vault.')
        return 0
    finally: os.close(lock)


if __name__=='__main__':
    try: raise SystemExit(main())
    except (OSError,ValueError,SyntaxError) as exc:
        print(f'Vboard toolbar: {exc}',file=sys.stderr);raise SystemExit(1)
