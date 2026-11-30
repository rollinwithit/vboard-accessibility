from pathlib import Path

root = Path(__file__).parent / 'local-vault'
head = '''#!/usr/bin/env bash
# Vboard Local Vault revision 2. Run as your desktop user; no sudo or package downloads.
# Usage: bash vboard-local-vault-r2.sh --install | --check | --run | --uninstall | --notes
# This is a readable, self-contained installer. Embedded source is below.
# New program: $HOME/.local/share/vboard-local-vault/
# New menu entry: $HOME/.local/share/applications/vboard-local-vault.desktop
# Encrypted data: $HOME/.local/share/vboard-local-vault/data/
# Undo: quit new Vboard, use Vboard - Wide Shift, run --uninstall (keeps data).
set -euo pipefail
exec python3 -B - "$0" "${1:---help}" <<'VBOARD_LOCAL_VAULT_PY'
import os
from pathlib import Path
import subprocess
import sys

SOURCE = Path(sys.argv[1]).resolve()
MODE = sys.argv[2]
TARGET = Path.home() / '.local/share/vboard-local-vault'
DESKTOP = Path.home() / '.local/share/applications/vboard-local-vault.desktop'
FILES = {
'''
for name in ('compatibility.py', 'launcher.py', 'integration.py', 'vault_store.py', 'vault_ui.py', 'README.txt'):
    content = (root / name).read_text()
    assert "'''" not in content, name
    head += repr(name) + ": r'''" + content + "''',\n"
tail = '''
}

def desktop_content():
    argument = str(TARGET / 'installer.sh').replace('%', '%%')
    for char in ('\\\\', '"', '`', '$'):
        argument = argument.replace(char, '\\\\' + char)
    command = '/usr/bin/bash "' + argument + '" --run'
    command = command.replace('\\\\', '\\\\\\\\')
    return ('[Desktop Entry]\\nType=Application\\nName=Vboard - Local Vault\\n'
            'Comment=Wide Shift keyboard with a local encrypted password button\\n'
            'Exec=' + command + '\\nIcon=io.github.archisman-panigrahi.vboard\\n'
            'Terminal=false\\nCategories=Utility;Accessibility;\\n').encode()

def main():
    if MODE == '--notes':
        print(FILES['README.txt'])
        return 0
    if MODE == '--help':
        print('Vboard Local Vault r2. No sudo.\\n'
              '--check: read-only compatibility check\\n'
              '--install: install separate personal launcher\\n'
              '--run: start the installed keyboard\\n'
              '--uninstall: remove this launcher/program; KEEP encrypted data\\n'
              '--notes: full instructions, paths, backup and security details')
        return 0
    if MODE not in ('--install', '--check', '--run', '--uninstall'):
        raise ValueError('Unknown option. Use --help.')
    if os.geteuid() == 0:
        raise ValueError('Run as your desktop user, without sudo.')
    if MODE in ('--install', '--check'):
        namespace = {'__name__': 'vault_compatibility_check'}
        exec(compile(FILES['compatibility.py'], 'compatibility.py', 'exec'), namespace)
        namespace['check_source']()
    if MODE == '--check':
        print('Read-only check passed. No files changed.')
        return 0
    if MODE == '--run':
        launcher = TARGET / 'launcher.py'
        if not launcher.is_file():
            raise ValueError('Install first with --install.')
        os.execv(sys.executable, [sys.executable, '-B', str(launcher)])
    expected = {TARGET / name: value.encode('utf-8') for name, value in FILES.items()}
    expected[TARGET / 'installer.sh'] = SOURCE.read_bytes()
    expected[DESKTOP] = desktop_content()
    if TARGET.is_symlink():
        raise ValueError('The target directory is a symbolic link; refusing to change it.')
    for path, content in expected.items():
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_bytes() != content)):
            raise ValueError(f'Refusing to change a different existing file: {path}')
    if MODE == '--uninstall':
        for path in expected:
            if path.exists():
                path.unlink()
                print(f'Removed: {path}')
        try:
            TARGET.rmdir()
        except OSError:
            pass
        print('Program removed. Encrypted data kept. Reopen Vboard - Wide Shift.')
        return 0
    created = []
    try:
        TARGET.mkdir(parents=True, exist_ok=True, mode=0o700)
        DESKTOP.parent.mkdir(parents=True, exist_ok=True)
        for path, content in expected.items():
            if not path.exists():
                with path.open('xb') as stream:
                    created.append(path)
                    stream.write(content)
                path.chmod(0o644 if path == DESKTOP else 0o600)
            print(f'Personal file: {path}')
    except Exception:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    print('\\nInstalled Vboard - Local Vault. No sudo; Wide Shift remains available.\\n'
          'Quit the old Vboard using Options > Quit, then launch Vboard - Local Vault.\\n'
          'Click PW and test a dummy password first. Native desktop behaviour UNCONFIRMED.\\n'
          f'Encrypted data will be kept in: {TARGET / "data"}\\n'
          f'Full instructions: {TARGET / "README.txt"}')
    return 0

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, SyntaxError, KeyError, StopIteration) as exc:
        print(f'Vboard Local Vault: {exc}', file=sys.stderr)
        raise SystemExit(1)
VBOARD_LOCAL_VAULT_PY
'''
Path(__file__).parent.parent.joinpath('deliverables/vboard-local-vault-r2.sh').write_text(head + tail)
