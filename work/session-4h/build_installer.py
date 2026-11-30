import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
original = (ROOT/'work/session-60/vault_ui.py').read_text()
files = {name:(HERE/name).read_text() for name in ('README-session-4h.txt','vault_ui.py')}
previous = json.loads((HERE/'superseded.json').read_text()) if (HERE/'superseded.json').is_file() else {}
required = {
    'integration.py':hashlib.sha256((ROOT/'work/session-60/integration.py').read_bytes()).hexdigest(),
    'vault_store.py':hashlib.sha256((ROOT/'work/local-vault/vault_store.py').read_bytes()).hexdigest(),
}
header = '''#!/usr/bin/env bash
# Run with Bash as your desktop user, without sudo
# --apply: four-hour vault sessions, Keep unlocked ticked by default
# --check: read-only; --undo: restore the one-hour UI and unchecked default
# Close the password helper with its Close/Lock button first; then reopen PW.
# No launcher, encryption, passphrase or saved-password changes.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_SESSION_4H_PY'
'''
text = (header+'ORIGINAL_UI = '+repr(original)+'\nFILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+
        '\nREQUIRED_HASHES = '+repr(required)+'\n'+(HERE/'installer_body.py').read_text()+
        '\nVBOARD_SESSION_4H_PY\n')
path = ROOT/'deliverables/vboard-session-4h.sh'
path.write_text(text);path.chmod(0o700)
print(path, path.stat().st_size)
