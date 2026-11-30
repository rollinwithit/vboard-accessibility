"""Encrypted local storage. No GUI, networking, or plaintext disk writes."""
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

FORMAT = 'vboard-local-vault-1'
AAD = FORMAT.encode('ascii')
MAX_FILE = 262144
MAX_ENTRIES = 12


class VaultError(Exception):
    pass


def private_directory(path):
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise VaultError('The vault directory must be a real directory owned by you.')
    os.chmod(path, 0o700)


def read_private(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise VaultError('The vault must be a regular file owned by you.')
        if st.st_mode & 0o077:
            raise VaultError('Vault permissions are too open; it must have mode 600.')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            content = stream.read(MAX_FILE + 1)
        if len(content) > MAX_FILE:
            raise VaultError('The vault file is unexpectedly large.')
        return content
    finally:
        os.close(fd)


def atomic_write(path, content):
    if Path(path).is_symlink():
        raise VaultError('Refusing to replace a symbolic link.')
    fd, temporary = tempfile.mkstemp(prefix='.encrypted-', dir=path.parent)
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


def derive(password, salt):
    # Fixed parameters: 128 MiB memory, no attacker-controlled KDF cost.
    return bytearray(Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode('utf-8')))


def wipe(key):
    if key is not None:
        key[:] = b'\0' * len(key)


def validate_entries(entries):
    if not isinstance(entries, list) or len(entries) > MAX_ENTRIES:
        raise VaultError('Invalid vault entries.')
    names = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {'name', 'password'}:
            raise VaultError('Invalid vault entry.')
        name, password = entry['name'], entry['password']
        if not isinstance(name, str) or not 1 <= len(name) <= 64 or any(ord(c) < 32 for c in name):
            raise VaultError('Use a name of 1 to 64 characters.')
        if name.casefold() in names:
            raise VaultError('Each password needs a different name.')
        names.add(name.casefold())
        if not isinstance(password, str) or not 1 <= len(password) <= 4096:
            raise VaultError('The password must contain 1 to 4096 characters.')


def encode(key, salt, entries):
    validate_entries(entries)
    nonce = os.urandom(12)
    plain = json.dumps({'entries': entries}, ensure_ascii=False).encode('utf-8')
    cipher = AESGCM(bytes(key)).encrypt(nonce, plain, AAD)
    b64 = lambda value: base64.b64encode(value).decode('ascii')
    blob = json.dumps({'format': FORMAT, 'salt': b64(salt), 'nonce': b64(nonce),
                       'ciphertext': b64(cipher)}, sort_keys=True).encode('ascii') + b'\n'
    if len(blob) > MAX_FILE:
        raise VaultError('These entries exceed the vault size limit.')
    return blob


def decode(password, blob):
    key = None
    try:
        envelope = json.loads(blob)
        if set(envelope) != {'format', 'salt', 'nonce', 'ciphertext'} or envelope['format'] != FORMAT:
            raise ValueError()
        salt, nonce, cipher = (base64.b64decode(envelope[k], validate=True)
                               for k in ('salt', 'nonce', 'ciphertext'))
        if len(salt) != 16 or len(nonce) != 12 or len(cipher) < 16:
            raise ValueError()
        key = derive(password, salt)
        plain = AESGCM(bytes(key)).decrypt(nonce, cipher, AAD)
        payload = json.loads(plain)
        if set(payload) != {'entries'}:
            raise ValueError()
        validate_entries(payload['entries'])
        return key, salt, payload['entries']
    except (ValueError, KeyError, TypeError, InvalidTag, VaultError):
        wipe(key)
        raise VaultError('Could not unlock. Check the passphrase; the file may also be damaged.') from None


class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        private_directory(self.directory)
        self.path = self.directory / 'vault.json'
        self.backup = self.directory / 'vault.previous.json'
        self.lock_fd = os.open(self.directory / 'vault.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(self.lock_fd)
            raise VaultError('The vault is already open. Use its existing window.') from None
        self.key = None
        self.salt = None
        self.entries = []
        self.revision = None

    def exists(self):
        return self.path.exists() or self.path.is_symlink()

    def create(self, password):
        if self.exists():
            raise VaultError('A vault already exists. Unlock it instead.')
        if len(password) < 12:
            raise VaultError('Use at least 12 characters; several memorable words work well.')
        self.salt = os.urandom(16)
        self.key = derive(password, self.salt)
        try:
            self.save([])
        except Exception:
            self.lock()
            raise

    def unlock(self, password):
        self.lock()
        blob = read_private(self.path)
        self.key, self.salt, self.entries = decode(password, blob)
        self.revision = hashlib.sha256(blob).digest()

    def save(self, entries):
        if self.key is None:
            raise VaultError('Unlock the vault first.')
        blob = encode(self.key, self.salt, entries)
        previous = read_private(self.path) if self.exists() else None
        actual = hashlib.sha256(previous).digest() if previous is not None else None
        if actual != self.revision:
            raise VaultError('The vault changed outside this window. Lock and unlock it before saving.')
        if previous is not None:
            atomic_write(self.backup, previous)
        atomic_write(self.path, blob)
        self.revision = hashlib.sha256(blob).digest()
        self.entries = [dict(entry) for entry in entries]

    def change_passphrase(self, password):
        if len(password) < 12:
            raise VaultError('Use at least 12 characters; several memorable words work well.')
        old_key, old_salt = self.key, self.salt
        self.salt = os.urandom(16)
        self.key = derive(password, self.salt)
        try:
            self.save(self.entries)
        except Exception:
            wipe(self.key)
            self.key, self.salt = old_key, old_salt
            raise
        wipe(old_key)

    def restore_previous(self, password):
        # Authenticate the backup BEFORE replacing anything; preserve current ciphertext.
        blob = read_private(self.backup)
        key, salt, entries = decode(password, blob)
        try:
            if self.exists():
                atomic_write(self.directory / 'vault.before-restore.json', read_private(self.path))
            atomic_write(self.path, blob)
        finally:
            wipe(key)
        self.unlock(password)

    def lock(self):
        wipe(self.key)
        self.key = None
        self.salt = None
        self.entries = []
        self.revision = None

    def close(self):
        self.lock()
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None
