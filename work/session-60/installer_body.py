import fcntl
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

TARGET = Path.home() / '.local/share/vboard-local-vault'
BACKUP = TARGET / 'hour-session-backup-r1'
MODE = sys.argv[1]


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_owned(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise ValueError(f'Expected a regular file owned by you: {path}')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            content = stream.read(262145)
        if len(content) > 262144:
            raise ValueError(f'Unexpectedly large program file: {path}')
        return content
    finally:
        os.close(fd)


def owned_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise ValueError(f'Expected a real directory owned by you: {path}')


def write_atomic(path, content):
    if path.is_symlink():
        raise ValueError(f'Refusing to replace a symbolic link: {path}')
    fd, temporary = tempfile.mkstemp(prefix='.hour-session-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def lock_existing_vault():
    path = TARGET / 'data/vault.lock'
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
        raise ValueError('Close the vault window using its Close or Lock button, then retry. The keyboard can stay open during the update.') from None
    except Exception:
        os.close(fd)
        raise


def main():
    if MODE == '--help':
        print('Optional 60-minute sessions for Vboard Local Vault r1. No sudo.\n'
              '--check: read-only compatibility check\n'
              '--apply: add optional one-hour sessions; retain/restore the 12-character minimum\n'
              '--undo: return to original r1 behaviour with the 12-character minimum\n'
              'Close the vault before updating. Restart Vboard - Local Vault after either change.\n'
              'Vault data and your existing passphrase are never changed by this updater.')
        return 0
    if MODE not in ('--check', '--apply', '--undo'):
        raise ValueError('Use --check, --apply or --undo.')
    if os.geteuid() == 0:
        raise ValueError('Run as your normal desktop user, without sudo.')
    owned_directory(TARGET)
    current = {name: read_owned(TARGET / name) for name in ORIGINALS}
    for name, content in current.items():
        if digest(content) not in ACCEPTED_HASHES[name]:
            raise ValueError(f'This file differs from the reviewed versions. No files changed: {TARGET / name}')
    if MODE == '--check':
        applied = all(current[n] == UPDATED[n].encode('utf-8') for n in current if n.endswith('.py'))
        print('Checked: ' + ('already applied' if applied else 'compatible') + '. No files changed.')
        return 0
    lock_fd = lock_existing_vault()
    try:
        if MODE == '--apply':
            desired = {name: content.encode('utf-8') for name, content in UPDATED.items()}
        else:
            # Undo restores the files this updater backed up; the reviewed originals are the fallback.
            desired = {name: (read_owned(BACKUP / name) if (BACKUP / name).is_file() and not (BACKUP / name).is_symlink()
                              else ORIGINALS[name].encode('utf-8')) for name in ORIGINALS}
        # Backups contain reviewed program source only, never vault data.
        if BACKUP.exists() or BACKUP.is_symlink():
            owned_directory(BACKUP)
            for name in ORIGINALS:
                path = BACKUP / name
                if (path.exists() or path.is_symlink()) and digest(read_owned(path)) not in ACCEPTED_HASHES[name]:
                    raise ValueError(f'A different program backup exists: {path}')
        if MODE == '--apply' and any(current[name] != desired[name] for name in current):
            BACKUP.mkdir(mode=0o700, exist_ok=True)
            for name, content in current.items():
                path = BACKUP / name
                if not path.exists():
                    write_atomic(path, content)
        for name, content in current.items():
            if read_owned(TARGET / name) != content:
                raise ValueError('A program file changed during the update. Retry after closing the vault.')
        changed = []
        try:
            for name, content in desired.items():
                if content != current[name]:
                    changed.append(name)
                    write_atomic(TARGET / name, content)
        except Exception:
            failures = []
            for name in reversed(changed):
                try:
                    write_atomic(TARGET / name, current[name])
                except Exception:
                    failures.append(name)
            if failures:
                raise ValueError('The update failed and automatic rollback could not finish. '
                                 'Keep this updater and send this error for help. Program backups: ' + str(BACKUP)) from None
            raise
        for name in changed:
            print(f'Updated: {TARGET / name}')
        if MODE == '--apply':
            print('Optional 60-minute sessions installed. The 12-character minimum is enforced.\n'
                  'Your current passphrase and saved passwords are unchanged.\n'
                  'Now use Vboard Options > Quit and reopen Vboard - Local Vault.\n'
                  'On the unlock screen, select Keep unlocked for 60 minutes before unlocking.\n'
                  'Status: unconfirmed until you test it on your desktop.\n'
                  f'Original program backup directory: {BACKUP}')
        else:
            print('Original r1 behaviour restored, including the 12-character minimum.\n'
                  'Your passphrase and saved passwords are unchanged.\n'
                  'Use Vboard Options > Quit and reopen Vboard - Local Vault.')
        return 0
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f'Vboard 60-minute Session: {exc}', file=sys.stderr)
        raise SystemExit(1)

