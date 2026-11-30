import ast,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[2];work=Path(__file__).parent
raw=(root/'deliverables/vboard-accessibility-toolbar.sh').read_text()
tree=ast.parse(raw.split("<<'VBOARD_TOOLBAR_PY'\n",1)[1].rsplit('\nVBOARD_TOOLBAR_PY',1)[0])
values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FILES','UPDATED_LAUNCHER')}
original=values['UPDATED_LAUNCHER']
updated=original.replace('        try:\n            return vboard_main()', '        try:\n            from prediction_upgrade import install_prediction\n            install_prediction(window)\n            return vboard_main()')
assert updated!=original
required={n:[hashlib.sha256((root/'work/local-vault'/n).read_bytes()).hexdigest()] for n in ('compatibility.py','integration.py')}
required['integration.py'].append(hashlib.sha256((root/'work/session-60/integration.py').read_bytes()).hexdigest())
required['accessibility_toolbar.py']=[hashlib.sha256(values['FILES']['accessibility_toolbar.py'].encode()).hexdigest()]
files={name:(work/name).read_text() for name in ('prediction_upgrade.py','prediction-english.json','PREDICTION-DATA-NOTICE.txt','README-prediction.txt')}
previous=json.loads((work/'superseded.json').read_text()) if (work/'superseded.json').is_file() else {}
header='''#!/usr/bin/env bash
# Run as your desktop user, no sudo: bash vboard-prediction-upgrade.sh --apply
# Read-only: --check. Undo: --undo. Instructions and full paths: --notes.
# English frequency-ranked completions; one space after a suggestion click.
# No /usr changes, typing history, network access or password-data changes.
# Quit and reopen Vboard - Local Vault after applying or undoing.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_PREDICTION_PY'
'''
text=header+'FILES = '+repr(files)+'\nPREVIOUS_HASHES = '+repr(previous)+'\nORIGINAL_LAUNCHER = '+repr(original)+'\nUPDATED_LAUNCHER = '+repr(updated)+'\nREQUIRED_HASHES = '+repr(required)+'\n'+(work/'installer_body.py').read_text()+'\nVBOARD_PREDICTION_PY\n'
p=root/'deliverables/vboard-prediction-upgrade.sh';p.write_text(text);p.chmod(0o700)
print(p,p.stat().st_size)
