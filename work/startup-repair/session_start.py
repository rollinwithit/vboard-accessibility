#!/usr/bin/env python3
"""Local Vault desktop-session launcher. No password data is read here."""
import json
import os
import runpy
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
LOG = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "vboard-local-vault/startup.log"
GEOMETRY_FILE = BASE / "startup-geometry.json"
GEOMETRY_KEYS = ("position", "positionrule", "size", "sizerule")

def note(message):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + message
    print("Vboard session launcher: " + line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as out:
            out.write(line + "\n")
    except OSError:
        pass

def command(args, check=True):
    return subprocess.run(args, capture_output=True, text=True, timeout=8, check=check)

def read_rule(key):
    return command(["kreadconfig6", "--file", str(CONFIG / "kwinrulesrc"), "--group", "vboard", "--key", key]).stdout.strip()

def saved_geometry():
    # Written by the startup repair installer from the KWin rule present at install
    # time, or by its --record-geometry mode. Missing or empty means: let KWin decide.
    try:
        data = json.loads(GEOMETRY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    geometry = data.get("geometry") if isinstance(data, dict) else None
    if not isinstance(geometry, dict) or set(geometry) != set(GEOMETRY_KEYS):
        return None
    if not all(isinstance(value, str) and value for value in geometry.values()):
        return None
    return geometry

def input_available():
    try:
        fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        os.close(fd)
        return True
    except OSError:
        return False

def desktop_available():
    try:
        result = command(["busctl", "--user", "--timeout=2", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", "s", "org.kde.plasmashell"], check=False)
        return result.returncode == 0 and result.stdout.strip() == "b true"
    except (OSError, subprocess.TimeoutExpired):
        return False

def prepare_position():
    geometry = saved_geometry()
    if geometry is None:
        note("No saved starting geometry; the compositor decides the position")
        return
    # Use the existing registered rule, avoiding a second rule/order migration.
    if read_rule("wmclass") != "io.github.archisman-panigrahi.vboard":
        raise RuntimeError("The Vboard window rule has changed; position was not edited")
    for key, value in geometry.items():
        command(["kwriteconfig6", "--file", str(CONFIG / "kwinrulesrc"), "--group", "vboard", "--key", key, value])
    command(["busctl", "--user", "--timeout=5", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure"])
    # Allow KWin to finish its queued reload before the new window is created.
    time.sleep(1.2)
    if any(read_rule(key) != value for key, value in geometry.items()):
        raise RuntimeError("KWin did not retain the requested starting geometry")
    note("Starting geometry prepared: " + geometry["position"] + "; " + geometry["size"].replace(",", "x") + " (Apply Initially)")

def main():
    note("Waiting for Plasma and writable /dev/uinput")
    deadline = time.monotonic() + 60
    while not (desktop_available() and input_available()):
        if time.monotonic() >= deadline:
            raise RuntimeError("Desktop/input access was not ready within 60 seconds; open Local Vault again after login")
        time.sleep(0.5)
    note("Plasma and input access are ready")
    # This is a normal desktop application, not a compositor input-method client.
    os.environ.pop("WAYLAND_SOCKET", None)
    sys.path.insert(0, str(BASE))
    from compatibility import check_source, ROOT
    check_source()
    sys.path.insert(0, str(ROOT))
    from vboard import app
    # The package normally rewrites position=0,0 on every launch.
    # Replace only that call in this process; installed package files stay intact.
    app.install_kwin_rule_if_needed = lambda: None
    try:
        prepare_position()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        # A positioning failure must not take away the usable keyboard.
        note("POSITION WARNING: " + str(exc))
    note("Launching the existing Local Vault launcher.py")
    runpy.run_path(str(BASE / "launcher.py"), run_name="__main__")

if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        note("ERROR: " + str(exc))
        raise SystemExit(1)
