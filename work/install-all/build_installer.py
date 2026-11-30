"""Build deliverables/vboard-install-all.sh: the one-command installer (bash wrapper + Python body)."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
session60_integration = hashlib.sha256((ROOT / 'work/session-60/integration.py').read_bytes()).hexdigest()
header = '''#!/usr/bin/env bash
# Vboard accessibility: one-command installer for the reviewed sequence. Run as your desktop user; no sudo.
# --check (dry run) | --apply | --status | --undo-all | --no-optional. Runs the installers in this folder in order.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -B - "$here" "$@" <<'VBOARD_INSTALL_ALL_PY'
'''
text = (header + 'SESSION60_INTEGRATION_SHA = ' + repr(session60_integration) + '\n'
        + (HERE / 'installer_body.py').read_text(encoding='utf-8') + 'VBOARD_INSTALL_ALL_PY\n')
path = ROOT / 'deliverables/vboard-install-all.sh'
path.write_text(text, encoding='utf-8')
path.chmod(0o755)
print(path, path.stat().st_size)
