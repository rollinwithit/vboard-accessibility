#!/usr/bin/env bash
# On a development machine — Bash, read-only source validation
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$project_root"
exec python3 -B - <<'PY'
import hashlib
from pathlib import Path
import subprocess
root = Path.cwd()
count = 0
for row in (root/'SHA256SUMS').read_text().splitlines():
    expected, name = row.split('  ', 1)
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise SystemExit('Invalid manifest path.')
    data = (root/relative).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit('Snapshot differs: '+name)
    if relative.suffix == '.py':
        compile(data, name, 'exec')
    elif relative.suffix == '.sh':
        subprocess.run(['bash', '-n', str(relative)], check=True)
    count += 1
print(f'Checked {count} snapshot files, Python syntax and Bash syntax. No application or system files changed.')
PY
