import ast,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[2];work=Path(__file__).parent
raw=(root/'deliverables/vboard-accessibility-toolbar.sh').read_text()
tree=ast.parse(raw.split("<<'VBOARD_TOOLBAR_PY'\n",1)[1].rsplit('\nVBOARD_TOOLBAR_PY',1)[0])
values={node.targets[0].id:ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('FILES','UPDATED_LAUNCHER')}
original=values['FILES']['accessibility_ui.py']
required={n:hashlib.sha256(values['FILES'][n].encode()).hexdigest() for n in ('accessibility_model.py','accessibility_toolbar.py')}
required['launcher.py']=hashlib.sha256(values['UPDATED_LAUNCHER'].encode()).hexdigest()
updated={name:(work/name).read_text() for name in ('command_profiles.py','README-distros.txt','accessibility_ui.py')}
previous=json.loads((work/'superseded.json').read_text()) if (work/'superseded.json').is_file() else {}
header='''#!/usr/bin/env bash
# Run as your desktop user, no sudo: bash vboard-command-distros.sh --apply
# Read-only: --check. Undo: --undo. Full paths/instructions: --notes.
# Update the Commands helper; preserve launcher, keyboard, PW and saved commands.
# Restart Vboard - Local Vault after applying or undoing.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_DISTROS_PY'
'''
text=header+'ORIGINAL_UI = '+repr(original)+'\nUPDATED = '+repr(updated)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nREQUIRED_HASHES = '+repr(required)+'\n'+(work/'installer_body.py').read_text()+'\nVBOARD_DISTROS_PY\n'
p=root/'deliverables/vboard-command-distros.sh';p.write_text(text);p.chmod(0o700)
print(p,p.stat().st_size)
