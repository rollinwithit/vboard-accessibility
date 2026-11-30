from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[2]; work=Path(__file__).parent
original=(root/'work/local-vault/launcher.py').read_text()
updated=original.replace('    try:\n        return vboard_main()\n    finally:\n        cleanup()', '''    try:
        from vboard import input_backends
        from accessibility_toolbar import install_toolbar
        toolbar_cleanup = install_toolbar(window, input_backends)
        try:
            return vboard_main()
        finally:
            toolbar_cleanup()
    finally:
        cleanup()''')
assert updated!=original
files={name:(work/name).read_text() for name in ('accessibility_model.py','accessibility_ui.py','accessibility_toolbar.py','README-toolbar.txt')}
previous=json.loads((work/'superseded.json').read_text()) if (work/'superseded.json').is_file() else {}
header='''#!/usr/bin/env bash
# Run as your desktop user, without sudo: bash vboard-accessibility-toolbar.sh --apply
# Read-only check: --check. Undo: --undo. Restart Vboard - Local Vault afterwards.
# Updates only its personal launcher and adds toolbar helper files.
# Backup: $HOME/.local/share/vboard-local-vault/toolbar-backup-r1/launcher.py
# User preferences: $HOME/.config/vboard/accessibility/
# No /usr changes, new packages, autostart changes or vault data changes.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_TOOLBAR_PY'
'''
text=header+'FILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nORIGINAL_LAUNCHER = '+repr(original)+'\nUPDATED_LAUNCHER = '+repr(updated)+'\nCOMPAT_HASH = '+repr(hashlib.sha256((root/'work/local-vault/compatibility.py').read_bytes()).hexdigest())+'\n'+(work/'installer_body.py').read_text()+'\nVBOARD_TOOLBAR_PY\n'
p=root/'deliverables/vboard-accessibility-toolbar.sh';p.write_text(text);p.chmod(0o700)
print(p,p.stat().st_size)
