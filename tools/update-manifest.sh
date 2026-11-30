#!/usr/bin/env bash
# On a development machine — Bash. Regenerate SHA256SUMS for the public tree.
# Files marked export-ignore in .gitattributes (private to the source repository) and
# the .git folder are left out, so the manifest verifies identically here and in the export.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$project_root"
exec python3 -B - <<'PY'
import hashlib
from pathlib import Path
root = Path.cwd()
ignored = set()
for line in (root / '.gitattributes').read_text().splitlines():
    parts = line.split()
    if len(parts) >= 2 and 'export-ignore' in parts[1:]:
        ignored.add(parts[0])
rows = []
for path in sorted(p for p in root.rglob('*') if p.is_file()):
    rel = path.relative_to(root).as_posix()
    if rel == 'SHA256SUMS' or rel.startswith('.git/') or rel in ignored or '__pycache__' in rel:
        continue
    rows.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + rel)
(root / 'SHA256SUMS').write_text('\n'.join(rows) + '\n')
print(f'SHA256SUMS: {len(rows)} files')
PY
