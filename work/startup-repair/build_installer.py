"""Write the self-contained startup repair r2 installer to deliverables/."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parent
TARGET = ROOT / "deliverables/vboard-startup-repair-r2.sh"
HEADER = """#!/usr/bin/env bash
# Vboard startup repair r2. Run as your desktop user on KDE Plasma; no sudo.
# --check: read-only preflight. --apply: install. --status: verify. --undo: restore.
# --record-geometry: save the Vboard window rule's position/size for the next login.
set -euo pipefail
python3 - "$@" <<'PY_VBOARD_REPAIR'
"""
RUNTIME_LINE = 'RUNTIME = Path(__file__).with_name("session_start.py").read_text(encoding="utf-8")\n'


def build():
    body = (SOURCE / "installer_body.py").read_text(encoding="utf-8")
    runtime = (SOURCE / "session_start.py").read_text(encoding="utf-8")
    if body.count(RUNTIME_LINE) != 1:
        raise SystemExit("Expected one session_start.py assignment in installer_body.py")
    body = body.replace(RUNTIME_LINE, f"RUNTIME = {runtime!r}\n")
    return (HEADER + body + "PY_VBOARD_REPAIR\n").encode("utf-8")


def main():
    data = build()
    if "--stdout" in sys.argv[1:]:
        sys.stdout.buffer.write(data)
        return
    TARGET.write_bytes(data)
    TARGET.chmod(0o755)
    print(TARGET, TARGET.stat().st_size)


if __name__ == "__main__":
    main()
