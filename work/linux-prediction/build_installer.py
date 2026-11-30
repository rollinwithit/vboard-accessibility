import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(__file__).parent
def read_payload(name, marker):
    source = (ROOT/'deliverables'/name).read_text().split("<<'"+marker+"'\n",1)[1].rsplit('\n'+marker,1)[0]
    return {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body
            if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
            and n.targets[0].id in ('FILES','UPDATED_LAUNCHER','REQUIRED_HASHES')}

next_word = read_payload('vboard-next-word.sh','VBOARD_NEXT_WORD_PY')
locks = read_payload('vboard-modifier-lock.sh','VBOARD_MODIFIER_LOCK_PY')
pairs = {}
for name, payload in [('next-word',next_word),('modifier-lock',locks)]:
    original = payload['UPDATED_LAUNCHER']
    # Install after optional modifier-lock case/click wrappers; retain cleanup.
    needle = ('                ' if name=='modifier-lock' else '            ')+'return vboard_main()'
    indent = needle[:len(needle)-len(needle.lstrip())]
    assert original.count(needle)==1
    updated = original.replace(needle, indent+'from linux_prediction import install_linux_prediction\n'+
                               indent+'install_linux_prediction(window)\n'+needle)
    pairs[name] = {'original':original,'updated':updated}
files = {n:(WORK/n).read_text() for n in ('linux_prediction.py','linux-command-prediction.json','README-linux-prediction.txt')}
previous=json.loads((WORK/'superseded.json').read_text()) if (WORK/'superseded.json').is_file() else {}
header = '''#!/usr/bin/env bash
# Run as your desktop user, no sudo: bash vboard-linux-prediction.sh --apply
# Read-only: --check. Undo: --undo. Full paths and notes: --notes.
# Adds literal Linux command tokens alongside the existing English predictor.
# Supports the previous next-word update, with or without modifier locks.
# Quit and reopen Vboard - Local Vault after applying or undoing.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_LINUX_PREDICTION_PY'
'''
text = (header+'FILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nLAUNCHERS = '+repr(pairs)+
        '\nREQUIRED_HASHES = '+repr(locks['REQUIRED_HASHES'])+
        '\nLOCK_HASH = '+repr(hashlib.sha256(locks['FILES']['modifier_lock.py'].encode()).hexdigest())+
        '\n'+(WORK/'installer_body.py').read_text()+'\nVBOARD_LINUX_PREDICTION_PY\n')
path = ROOT/'deliverables/vboard-linux-prediction.sh'
path.write_text(text);path.chmod(0o700)
print(path,path.stat().st_size)
