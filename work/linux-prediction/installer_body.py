import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import types

TARGET=Path.home()/'.local/share/vboard-local-vault'
BACKUP=TARGET/'linux-prediction-backup-r1'
MODE=sys.argv[1]


def read_owned(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid():raise ValueError(f'Expected a regular file owned by you: {path}')
        with os.fdopen(fd,'rb',closefd=False) as stream:data=stream.read(8_000_001)
        if len(data)>8_000_000:raise ValueError(f'Unexpectedly large program file: {path}')
        return data
    finally:os.close(fd)


def owned_directory(path):
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid():raise ValueError(f'Expected a real directory owned by you: {path}')


def write_atomic(path,content):
    if path.is_symlink():raise ValueError(f'Refusing to replace a symbolic link: {path}')
    fd,temporary=tempfile.mkstemp(prefix='.linux-prediction-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
        directory_fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory_fd)
        finally:os.close(directory_fd)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)


def check_source(variant):
    for name,accepted in REQUIRED_HASHES.items():
        if hashlib.sha256(read_owned(TARGET/name)).hexdigest() not in accepted:
            raise ValueError(f'This program file differs from the reviewed versions: {TARGET/name}. No files changed.')
    if variant=='modifier-lock' and hashlib.sha256(read_owned(TARGET/'modifier_lock.py')).hexdigest()!=LOCK_HASH:
        raise ValueError('Your modifier-lock add-on differs from the reviewed version. No files changed.')
    compat={'__name__':'prediction_compatibility'}
    exec(compile(read_owned(TARGET/'compatibility.py'),'compatibility.py','exec'),compat)
    compat['check_source']()
    prediction=types.ModuleType('prediction_upgrade');prediction.__file__=str(TARGET/'prediction_upgrade.py')
    exec(compile(read_owned(TARGET/'prediction_upgrade.py'),prediction.__file__,'exec'),prediction.__dict__)
    prediction.check_source()
    prediction.validate_frequencies(json.loads(read_owned(TARGET/'prediction-english.json')))
    old_modules={name:sys.modules.get(name) for name in ('prediction_upgrade','next_word_prediction')}
    sys.modules['prediction_upgrade']=prediction
    try:
        module=types.ModuleType('next_word_prediction');module.__file__=str(TARGET/'next_word_prediction.py')
        exec(compile(read_owned(TARGET/'next_word_prediction.py'),module.__file__,'exec'),module.__dict__)
        module.check_source()
        module.validate_model(json.loads(read_owned(TARGET/'next-word-english.json')))
        if variant=='modifier-lock':
            locks=types.ModuleType('modifier_lock');locks.__file__=str(TARGET/'modifier_lock.py')
            exec(compile(read_owned(TARGET/'modifier_lock.py'),locks.__file__,'exec'),locks.__dict__)
            locks.check_source()
        sys.modules['next_word_prediction']=module
        linux=types.ModuleType('linux_prediction');linux.__file__=str(TARGET/'linux_prediction.py')
        exec(compile(FILES['linux_prediction.py'],linux.__file__,'exec'),linux.__dict__)
        linux.check_source()
        linux.validate_catalog(json.loads(FILES['linux-command-prediction.json']))
    finally:
        for name,old in old_modules.items():
            if old is None:sys.modules.pop(name,None)
            else:sys.modules[name]=old
    compile(LAUNCHERS[variant]['updated'],'launcher.py','exec')
    print('Checked: Vboard input and prediction code, English models, privacy integration, Linux command catalog; launcher variant: '+variant+'.')



def main():
    if MODE=='--help':
        print('Vboard Linux + English prediction r1. No sudo.\n'
              '--check: read-only compatibility check\n'
              '--apply: add Linux command completions and next-token predictions\n'
              '--undo: restore the previous prediction launcher\n'
              '--notes: full instructions, paths and limits\n'
              'Quit and reopen Vboard - Local Vault after applying or undoing.')
        return 0
    if MODE=='--notes':print(FILES['README-linux-prediction.txt']);return 0
    if MODE not in ('--check','--apply','--undo'):raise ValueError('Use --check, --apply or --undo.')
    if os.geteuid()==0:raise ValueError('Run as your normal desktop user, without sudo.')
    owned_directory(TARGET)
    lock=os.open(TARGET,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Another update is running. Try again after it finishes.') from None
        launcher=read_owned(TARGET/'launcher.py')
        variant=next((name for name,pair in LAUNCHERS.items() if launcher in (pair['original'].encode(),pair['updated'].encode())),None)
        if variant is None:
            raise ValueError('Your launcher differs from the reviewed next-word/optional modifier-lock versions. No files changed; send launcher.py for review.')
        ORIGINAL_LAUNCHER=LAUNCHERS[variant]['original']
        UPDATED_LAUNCHER=LAUNCHERS[variant]['updated']
        current={}
        for name,source in FILES.items():
            path=TARGET/name;data=read_owned(path) if path.exists() or path.is_symlink() else None
            if data not in (None,source.encode()) and (data is None or hashlib.sha256(data).hexdigest() not in PREVIOUS_HASHES.get(name,())):raise ValueError(f'A different Linux prediction add-on file exists. No files changed: {path}')
            current[name]=data
        if BACKUP.exists() or BACKUP.is_symlink():
            owned_directory(BACKUP);path=BACKUP/'launcher.py'
            if (path.exists() or path.is_symlink()) and read_owned(path)!=ORIGINAL_LAUNCHER.encode():raise ValueError('A different Linux prediction launcher backup exists. No files changed.')
        if MODE!='--undo':check_source(variant)
        if MODE=='--check':
            applied=launcher==UPDATED_LAUNCHER.encode() and all(c is not None for c in current.values())
            print('Linux + English prediction: '+('already applied' if applied else 'compatible')+'. No files changed.');return 0
        print('No sudo. Program paths for this change:')
        for name in ['launcher.py',*FILES]:print('  '+str(TARGET/name))
        print('Original launcher backup: '+str(BACKUP/'launcher.py'))
        print('No typing history or password data is changed. If the custom launcher fails to start, --undo restores its previous code.',flush=True)
        if MODE=='--apply':
            BACKUP.mkdir(mode=0o700,exist_ok=True)
            if not (BACKUP/'launcher.py').exists():write_atomic(BACKUP/'launcher.py',ORIGINAL_LAUNCHER.encode())
        previous={**current,'launcher.py':launcher}
        for name,data in previous.items():
            path=TARGET/name;actual=read_owned(path) if path.exists() or path.is_symlink() else None
            if actual!=data:raise ValueError('A program file changed during the update; retry.')
        desired=({**{n:s.encode() for n,s in FILES.items()},'launcher.py':UPDATED_LAUNCHER.encode()} if MODE=='--apply' else
                 {'launcher.py':ORIGINAL_LAUNCHER.encode(),**{n:None for n in FILES}})
        changed=[]
        try:
            for name,content in desired.items():
                if content==previous[name]:continue
                changed.append(name)
                if content is None:(TARGET/name).unlink()
                else:write_atomic(TARGET/name,content)
        except Exception:
            failures=[]
            for name in reversed(changed):
                try:
                    if previous[name] is None:(TARGET/name).unlink(missing_ok=True)
                    else:write_atomic(TARGET/name,previous[name])
                except Exception:failures.append(name)
            if failures:raise ValueError('Update failed and rollback could not finish. Keep this installer and send the error. Launcher backup: '+str(BACKUP/'launcher.py')) from None
            raise
        for name in changed:print(('Removed: ' if desired[name] is None else 'Updated: ')+str(TARGET/name))
        if MODE=='--apply':
            print('Keyboard settings, command lists, shortcut settings and vault files were not changed.\nStatus: unconfirmed until you verify it on your desktop.')
            print('Linux + English prediction installed. Quit and reopen Vboard - Local Vault.')
        else:print('Previous prediction launcher restored; existing features retained. Quit and reopen Vboard - Local Vault.')
        return 0
    finally:os.close(lock)


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,SyntaxError) as exc:
        print(f'Vboard Linux prediction: {exc}',file=sys.stderr);raise SystemExit(1)
