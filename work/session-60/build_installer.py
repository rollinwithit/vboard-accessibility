"""Build deliverables/vboard-session-60.sh from the hour-session sources.

ORIGINALS are the Local Vault files the update replaces (r2 notes; r1 notes are
still recognised through ACCEPTED_HASHES). UPDATED are the hour-session files.
LEGACY_HASHES are earlier reviewed variants (the short-unlock experiment and the
revision-1 notes) that existing installations may still carry; they stay
accepted so those installations keep verifying and can still be undone.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
VAULT = ROOT / 'work/local-vault'
NAMES = ('vault_store.py', 'vault_ui.py', 'integration.py', 'README.txt')


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


originals = {name: (VAULT / name).read_text(encoding='utf-8') for name in NAMES}
updated = {
    'vault_store.py': originals['vault_store.py'],
    'vault_ui.py': (HERE / 'vault_ui.py').read_text(encoding='utf-8'),
    'integration.py': (HERE / 'integration.py').read_text(encoding='utf-8'),
    'README.txt': (HERE / 'README.txt').read_text(encoding='utf-8'),
}
LEGACY_HASHES = {
    'vault_store.py': ['81a315a9587ecc7986454802c529a8b33e3a3537d056ff1e0ff34127b3138e9e'],
    'vault_ui.py': ['ace994066b659e0bff4e039aed9ae9c1b4ed37df14b33c23c6e639290174b678'],
    'README.txt': ['4bac8cbd63b2928d60db2335a9fadce3a8e7b8eb45f9717c021ffe469c9fef8b'],
}
superseded_hashes = {}
for d in (HERE, VAULT):
    if (d / 'superseded.json').is_file():
        for name, hashes in json.loads((d / 'superseded.json').read_text()).items():
            superseded_hashes.setdefault(name, []).extend(hashes)
accepted = {}
for name in NAMES:
    hashes = {sha(originals[name]), sha(updated[name]), *LEGACY_HASHES.get(name, [])}
    hashes.update(superseded_hashes.get(name, []))
    accepted[name] = sorted(hashes)

header = '''#!/usr/bin/env bash
# Optional 60-minute sessions for the delivered Vboard Local Vault r1.
# Run as your desktop user, no sudo: bash vboard-session-60.sh --apply
# Read-only check: --check    Undo to original r1 behaviour: --undo
# Close the vault window before applying/undoing; restart Vboard afterwards.
# Updates only vault_store.py, vault_ui.py, integration.py and README.txt in:
#   $HOME/.local/share/vboard-local-vault/
# Program backups: $HOME/.local/share/vboard-local-vault/hour-session-backup-r1/
# Keeps/restores the 12-character minimum. Never changes your vault data,
# existing passphrase, encrypted passwords, or autostart settings.
# During a session, anyone using your logged-in desktop can access entries.
# The 60-minute choice is opt-in per unlock; clipboard expiry stays 2 minutes.
set -euo pipefail
exec python3 -B - "${1:---help}" <<'VBOARD_SESSION_60_PY'
'''
text = (header + 'ORIGINALS = ' + repr(originals) + '\nUPDATED = ' + repr(updated) +
        '\nACCEPTED_HASHES = ' + repr(accepted) + '\n' +
        (HERE / 'installer_body.py').read_text(encoding='utf-8') + 'VBOARD_SESSION_60_PY\n')
path = ROOT / 'deliverables/vboard-session-60.sh'
path.write_text(text, encoding='utf-8')
path.chmod(0o755)
print(path, path.stat().st_size)
