#!/usr/bin/env bash
# On a development machine — Bash, simulated tests in temporary folders
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$project_root"
export PYTHONPATH="$project_root/work/toolbar:$project_root/work/distro-commands:$project_root/work/prediction:$project_root/work/next-word:$project_root/work/modifier-lock:$project_root/work/linux-prediction"
export PYTHONDONTWRITEBYTECODE=1
for test_file in \
    work/toolbar/test_toolbar.py \
    work/distro-commands/test_profiles.py \
    work/prediction/test_prediction.py \
    work/next-word/test_next_word.py \
    work/modifier-lock/test_backend.py \
    work/linux-prediction/test_linux_prediction.py \
    work/linux-prediction/test_installer.py \
    work/session-4h/test_installer.py \
    work/startup-repair/test_installer.py \
    work/install-all/test_install_all.py
do
    python3 -B "$test_file"
done
