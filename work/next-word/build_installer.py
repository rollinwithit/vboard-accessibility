import ast
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
work = Path(__file__).parent
raw = (root/'deliverables/vboard-prediction-upgrade.sh').read_text()
source = raw.split("<<'VBOARD_PREDICTION_PY'\n",1)[1].rsplit('\nVBOARD_PREDICTION_PY',1)[0]
values = {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body
          if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
          and n.targets[0].id in ('FILES','UPDATED_LAUNCHER','REQUIRED_HASHES')}
original = values['UPDATED_LAUNCHER']
needle = '            install_prediction(window)\n'
assert original.count(needle) == 1
updated = original.replace(needle, needle +
        '            from next_word_prediction import install_next_word\n'
        '            install_next_word(window)\n')
required = values['REQUIRED_HASHES']
for name in ('prediction_upgrade.py','prediction-english.json'):
    required[name] = [hashlib.sha256(values['FILES'][name].encode()).hexdigest()]
files = {name:(work/name).read_text() for name in (
    'next_word_prediction.py', 'next-word-english.json', 'NEXT-WORD-DATA-NOTICE.txt',
    'NEXT-WORD-AUTHORS.txt', 'README-next-word.txt')}
previous=json.loads((work/'superseded.json').read_text()) if (work/'superseded.json').is_file() else {}
header = '''#!/usr/bin/env bash
# Run as your desktop user, no sudo: bash vboard-next-word.sh --apply
# Read-only: --check. Undo: --undo. Full instructions and paths: --notes.
# Requires the previous Vboard prediction upgrade. No new packages or network.
# Local next-word suggestions; each selection adds exactly one space.
# No /usr, vault-data, command-menu or keyboard-settings changes.
# Quit and reopen Vboard - Local Vault after applying or undoing.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_NEXT_WORD_PY'
'''
text = (header + 'FILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nORIGINAL_LAUNCHER = '+repr(original)+
        '\nUPDATED_LAUNCHER = '+repr(updated)+'\nREQUIRED_HASHES = '+repr(required)+
        '\n'+(work/'installer_body.py').read_text()+'\nVBOARD_NEXT_WORD_PY\n')
target = root/'deliverables/vboard-next-word.sh'
target.write_text(text)
target.chmod(0o700)
print(target, target.stat().st_size)
