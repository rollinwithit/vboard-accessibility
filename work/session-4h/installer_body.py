import fcntl
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

TARGET = Path.home()/'.local/share/vboard-local-vault'
BACKUP = TARGET/'four-hour-session-backup-r1'
MODE = sys.argv[1]


def owned_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError(f'Expected a real directory owned by you: {path}')


def read_owned(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise ValueError(f'Expected a regular program file owned by you: {path}')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            content = stream.read(262145)
        if len(content) > 262144:
            raise ValueError(f'Unexpectedly large program file: {path}')
        return content
    finally:
        os.close(fd)


def write_atomic(path, content):
    if path.is_symlink():
        raise ValueError(f'Refusing to replace a symbolic link: {path}')
    fd, temporary = tempfile.mkstemp(prefix='.four-hour-session-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(directory_fd)
        finally: os.close(directory_fd)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def lock_existing_vault():
    path = TARGET/'data/vault.lock'
    if not path.exists() and not path.is_symlink():
        return None
    owned_directory(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise ValueError('Unexpected vault lock file.')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        os.close(fd)
        raise ValueError('Close the vault using Close and clear copied password or Lock now, then retry. Hiding it is not enough; the keyboard can stay open.') from None
    except Exception:
        os.close(fd)
        raise


def main():
    if MODE == '--help':
        print('Vboard four-hour vault sessions. No sudo.\n'
              '--apply: four hours, Keep unlocked ticked by default\n'
              '--check: read-only compatibility check\n'
              '--undo: restore the one-hour UI and unchecked default\n'
              '--notes: full paths, instructions, behaviour and changelog draft\n'
              'Close the password helper before applying or undoing. Then press PW again.')
        return 0
    if MODE == '--notes':
        print(FILES['README-session-4h.txt']); return 0
    if MODE not in ('--apply','--check','--undo'):
        raise ValueError('Use --apply, --check, --undo or --notes.')
    if os.geteuid() == 0:
        raise ValueError('Run as your normal desktop user, without sudo.')
    owned_directory(TARGET)
    directory_lock = os.open(TARGET, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    vault_lock = None
    try:
        try: fcntl.flock(directory_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another Vboard update is running. Try again when it finishes.') from None
        current = {}
        for name, source in FILES.items():
            path = TARGET/name
            data = read_owned(path) if path.exists() or path.is_symlink() else None
            accepted = (ORIGINAL_UI.encode(), source.encode()) if name == 'vault_ui.py' else (None, source.encode())
            if data not in accepted and not (name != 'vault_ui.py' and data is not None and hashlib.sha256(data).hexdigest() in PREVIOUS_HASHES.get(name, ())):
                raise ValueError(f'This program file differs from the reviewed one-hour/four-hour versions. No files changed: {path}')
            current[name] = data
        if BACKUP.exists() or BACKUP.is_symlink():
            owned_directory(BACKUP)
            path = BACKUP/'vault_ui.py'
            if (path.exists() or path.is_symlink()) and read_owned(path) != ORIGINAL_UI.encode():
                raise ValueError('A different four-hour program backup exists. No files changed.')
        if MODE != '--undo':
            for name, expected in REQUIRED_HASHES.items():
                if hashlib.sha256(read_owned(TARGET/name)).hexdigest() != expected:
                    raise ValueError(f'The session integration or storage code differs from the reviewed version. No files changed: {TARGET/name}')
            compile(FILES['vault_ui.py'], 'vault_ui.py', 'exec')
        if MODE == '--check':
            applied = current['vault_ui.py'] == FILES['vault_ui.py'].encode() and current['README-session-4h.txt'] is not None
            print('Checked: '+('already applied' if applied else 'compatible')+'. No files changed.')
            return 0
        vault_lock = lock_existing_vault()
        print('No sudo. Program file changed: '+str(TARGET/'vault_ui.py'))
        print('Notes file: '+str(TARGET/'README-session-4h.txt'))
        print('One-hour UI backup: '+str(BACKUP/'vault_ui.py'))
        print('If the password helper fails to open, --undo restores the one-hour UI. Saved passwords and the 12-character minimum are unchanged.', flush=True)
        if MODE == '--apply':
            BACKUP.mkdir(mode=0o700, exist_ok=True)
            if not (BACKUP/'vault_ui.py').exists():
                write_atomic(BACKUP/'vault_ui.py', ORIGINAL_UI.encode())
        for name, expected in current.items():
            path = TARGET/name
            actual = read_owned(path) if path.exists() or path.is_symlink() else None
            if actual != expected:
                raise ValueError('A program file changed during the update; retry after closing the helper.')
        desired = ({n:s.encode() for n,s in FILES.items()} if MODE == '--apply' else
                   {'vault_ui.py':ORIGINAL_UI.encode(), 'README-session-4h.txt':None})
        changed = []
        try:
            for name, content in desired.items():
                if content == current[name]: continue
                changed.append(name)
                if content is None: (TARGET/name).unlink()
                else: write_atomic(TARGET/name, content)
        except Exception:
            failures = []
            for name in reversed(changed):
                try:
                    if current[name] is None: (TARGET/name).unlink(missing_ok=True)
                    else: write_atomic(TARGET/name, current[name])
                except Exception: failures.append(name)
            if failures:
                raise ValueError('Update failed and rollback could not finish. Keep this updater; program backup: '+str(BACKUP/'vault_ui.py')) from None
            raise
        for name in changed:
            print(('Removed: ' if desired[name] is None else 'Updated: ')+str(TARGET/name))
        if MODE == '--apply':
            print('Four-hour sessions installed; Keep unlocked is ticked by default.\n'
                  'Press PW again. After unlocking, expect a 4:00:00 countdown.\n'
                  'Status: unconfirmed until you verify it on your desktop.')
        else:
            print('One-hour sessions and the unchecked default restored. Press PW again.')
        return 0
    finally:
        if vault_lock is not None: os.close(vault_lock)
        os.close(directory_lock)


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (OSError, ValueError, SyntaxError) as exc:
        print(f'Vboard four-hour session: {exc}', file=sys.stderr)
        raise SystemExit(1)
