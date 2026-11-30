import ast
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
work=Path(__file__).parent
raw=(root/'deliverables/vboard-next-word.sh').read_text()
source=raw.split("<<'VBOARD_NEXT_WORD_PY'\n",1)[1].rsplit('\nVBOARD_NEXT_WORD_PY',1)[0]
values={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body
        if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
        and n.targets[0].id in ('FILES','UPDATED_LAUNCHER','REQUIRED_HASHES')}
original=values['UPDATED_LAUNCHER']
needle='            install_next_word(window)\n            return vboard_main()'
assert original.count(needle)==1
updated=original.replace(needle,
    '            install_next_word(window)\n'
    '            from modifier_lock import install_modifier_lock\n'
    '            lock_cleanup = install_modifier_lock(window)\n'
    '            try:\n'
    '                return vboard_main()\n'
    '            finally:\n'
    '                lock_cleanup()')
required=values['REQUIRED_HASHES']
for name in ('next_word_prediction.py','next-word-english.json'):
    required[name]=[hashlib.sha256(values['FILES'][name].encode()).hexdigest()]
files={name:(work/name).read_text() for name in ('modifier_lock.py','README-modifier-lock.txt')}
previous=json.loads((work/'superseded.json').read_text()) if (work/'superseded.json').is_file() else {}
header='''#!/usr/bin/env bash
# Run as your desktop user, no sudo: bash vboard-modifier-lock.sh --apply
# Read-only: --check. Undo: --undo. Full paths and notes: --notes.
# Double-click Shift/Ctrl/Alt to hold them; click once to release.
# Requires the previous working next-word prediction update.
# No /usr, settings, word-model, password-data or command-menu changes.
# Quit and reopen Vboard - Local Vault after applying or undoing.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_MODIFIER_LOCK_PY'
'''
text=(header+'FILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nORIGINAL_LAUNCHER = '+repr(original)+
      '\nUPDATED_LAUNCHER = '+repr(updated)+'\nREQUIRED_HASHES = '+repr(required)+
      '\n'+(work/'installer_body.py').read_text()+'\nVBOARD_MODIFIER_LOCK_PY\n')
path=root/'deliverables/vboard-modifier-lock.sh'
path.write_text(text);path.chmod(0o700)
print(path,path.stat().st_size)
