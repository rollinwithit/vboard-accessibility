#!/usr/bin/env bash
# Vboard startup repair r2. Run as your desktop user on KDE Plasma; no sudo.
# --check: read-only preflight. --apply: install. --status: verify. --undo: restore.
# --record-geometry: save the Vboard window rule's position/size for the next login.
set -euo pipefail
python3 - "$@" <<'PY_VBOARD_REPAIR'
import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RUNTIME = '#!/usr/bin/env python3\n"""Local Vault desktop-session launcher. No password data is read here."""\nimport json\nimport os\nimport runpy\nimport subprocess\nimport sys\nimport time\nfrom pathlib import Path\n\nBASE = Path(__file__).resolve().parent\nCONFIG = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))\nLOG = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "vboard-local-vault/startup.log"\nGEOMETRY_FILE = BASE / "startup-geometry.json"\nGEOMETRY_KEYS = ("position", "positionrule", "size", "sizerule")\n\ndef note(message):\n    line = time.strftime("%Y-%m-%d %H:%M:%S ") + message\n    print("Vboard session launcher: " + line, flush=True)\n    try:\n        LOG.parent.mkdir(parents=True, exist_ok=True, mode=0o700)\n        fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)\n        with os.fdopen(fd, "a", encoding="utf-8") as out:\n            out.write(line + "\\n")\n    except OSError:\n        pass\n\ndef command(args, check=True):\n    return subprocess.run(args, capture_output=True, text=True, timeout=8, check=check)\n\ndef read_rule(key):\n    return command(["kreadconfig6", "--file", str(CONFIG / "kwinrulesrc"), "--group", "vboard", "--key", key]).stdout.strip()\n\ndef saved_geometry():\n    # Written by the startup repair installer from the KWin rule present at install\n    # time, or by its --record-geometry mode. Missing or empty means: let KWin decide.\n    try:\n        data = json.loads(GEOMETRY_FILE.read_text(encoding="utf-8"))\n    except (OSError, ValueError):\n        return None\n    geometry = data.get("geometry") if isinstance(data, dict) else None\n    if not isinstance(geometry, dict) or set(geometry) != set(GEOMETRY_KEYS):\n        return None\n    if not all(isinstance(value, str) and value for value in geometry.values()):\n        return None\n    return geometry\n\ndef input_available():\n    try:\n        fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)\n        os.close(fd)\n        return True\n    except OSError:\n        return False\n\ndef desktop_available():\n    try:\n        result = command(["busctl", "--user", "--timeout=2", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", "s", "org.kde.plasmashell"], check=False)\n        return result.returncode == 0 and result.stdout.strip() == "b true"\n    except (OSError, subprocess.TimeoutExpired):\n        return False\n\ndef prepare_position():\n    geometry = saved_geometry()\n    if geometry is None:\n        note("No saved starting geometry; the compositor decides the position")\n        return\n    # Use the existing registered rule, avoiding a second rule/order migration.\n    if read_rule("wmclass") != "io.github.archisman-panigrahi.vboard":\n        raise RuntimeError("The Vboard window rule has changed; position was not edited")\n    for key, value in geometry.items():\n        command(["kwriteconfig6", "--file", str(CONFIG / "kwinrulesrc"), "--group", "vboard", "--key", key, value])\n    command(["busctl", "--user", "--timeout=5", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure"])\n    # Allow KWin to finish its queued reload before the new window is created.\n    time.sleep(1.2)\n    if any(read_rule(key) != value for key, value in geometry.items()):\n        raise RuntimeError("KWin did not retain the requested starting geometry")\n    note("Starting geometry prepared: " + geometry["position"] + "; " + geometry["size"].replace(",", "x") + " (Apply Initially)")\n\ndef main():\n    note("Waiting for Plasma and writable /dev/uinput")\n    deadline = time.monotonic() + 60\n    while not (desktop_available() and input_available()):\n        if time.monotonic() >= deadline:\n            raise RuntimeError("Desktop/input access was not ready within 60 seconds; open Local Vault again after login")\n        time.sleep(0.5)\n    note("Plasma and input access are ready")\n    # This is a normal desktop application, not a compositor input-method client.\n    os.environ.pop("WAYLAND_SOCKET", None)\n    sys.path.insert(0, str(BASE))\n    from compatibility import check_source, ROOT\n    check_source()\n    sys.path.insert(0, str(ROOT))\n    from vboard import app\n    # The package normally rewrites position=0,0 on every launch.\n    # Replace only that call in this process; installed package files stay intact.\n    app.install_kwin_rule_if_needed = lambda: None\n    try:\n        prepare_position()\n    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:\n        # A positioning failure must not take away the usable keyboard.\n        note("POSITION WARNING: " + str(exc))\n    note("Launching the existing Local Vault launcher.py")\n    runpy.run_path(str(BASE / "launcher.py"), run_name="__main__")\n\nif __name__ == "__main__":\n    try:\n        main()\n    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:\n        note("ERROR: " + str(exc))\n        raise SystemExit(1)\n'
REVISION = "r2"
HOME_DIR = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", str(HOME_DIR / ".config")))
DATA = Path(os.environ.get("XDG_DATA_HOME", str(HOME_DIR / ".local/share")))
BASE = DATA / "vboard-local-vault"
BACKUP = BASE / "startup-repair-backup-r2"
R1_BACKUP = BASE / "startup-repair-backup-r1"
LAUNCHER = BASE / "session_start.py"
GEOMETRY_FILE = BASE / "startup-geometry.json"
LOCAL_DESKTOP = DATA / "applications/vboard-local-vault.desktop"
ALIAS_DESKTOP = DATA / "applications/io.github.archisman-panigrahi.vboard.desktop"
AUTOSTART = CONFIG / "autostart/vboard-local-vault.desktop"
KWINRC = CONFIG / "kwinrc"
RULES = CONFIG / "kwinrulesrc"
PACKAGE_APP = Path("/usr/share/vboard/vboard/app.py")
RULE_KEYS = ("position", "positionrule", "size", "sizerule")
MISSING = "__VBOARD_REPAIR_MISSING_KEY__"

def run(args, check=True):
    return subprocess.run(args, capture_output=True, text=True, timeout=20, check=check)

def read_key(path, group, key):
    return run(["kreadconfig6", "--file", str(path), "--group", group, "--key", key, "--default", MISSING]).stdout.rstrip("\n")

def write_key(path, group, key, value):
    args = ["kwriteconfig6", "--file", str(path), "--group", group, "--key", key]
    if value == MISSING:
        args.append("--delete")
    else:
        args.append(value)
    run(args)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write_atomic(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".vboard-repair-", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)

def desktop(hidden=False, startup=False):
    # Refuse unusual paths in preflight instead of guessing Desktop Entry escaping.
    lines = ["[Desktop Entry]", "Type=Application", "Name=Vboard - Local Vault",
             "Comment=Local Vault keyboard with desktop-session startup",
             "Exec=/usr/bin/python3 -u -B \"" + str(LAUNCHER) + "\"",
             "Icon=io.github.archisman-panigrahi.vboard", "Terminal=false",
             "Categories=Utility;Accessibility;", "DBusActivatable=false"]
    if hidden:
        lines.append("NoDisplay=true")
    if startup:
        lines.extend(["OnlyShowIn=KDE;", "X-GNOME-Autostart-enabled=true"])
    return ("\n".join(lines) + "\n").encode()

def geometry_bytes(geometry):
    return (json.dumps({"revision": REVISION, "geometry": geometry}, indent=2) + "\n").encode()

def outputs(geometry):
    return [(LAUNCHER, RUNTIME.encode(), 0o600),
            (GEOMETRY_FILE, geometry_bytes(geometry), 0o600),
            (LOCAL_DESKTOP, desktop(), 0o644),
            (ALIAS_DESKTOP, desktop(hidden=True), 0o644),
            (AUTOSTART, desktop(startup=True), 0o644)]

def validate_launch_hook(app_source):
    tree = ast.parse(app_source)
    main = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    if main is None or not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                               and n.func.id == "install_kwin_rule_if_needed" for n in ast.walk(main)):
        raise ValueError("Installed Vboard startup code has changed; nothing installed")

def check_vboard():
    # The same source check every other installer runs, from the installed Local Vault copy.
    source = (BASE / "compatibility.py").read_text(encoding="utf-8")
    namespace = {"__name__": "startup_repair_compatibility"}
    exec(compile(source, str(BASE / "compatibility.py"), "exec"), namespace)
    namespace["check_source"]()

def rule_present():
    return RULES.is_file() and not RULES.is_symlink() and read_key(RULES, "vboard", "wmclass") == "io.github.archisman-panigrahi.vboard"

def rule_geometry():
    """The starting position and size from the existing Vboard window rule, or None."""
    if not rule_present():
        return None
    values = {key: read_key(RULES, "vboard", key) for key in RULE_KEYS}
    if values["position"] in ("", MISSING) or values["size"] in ("", MISSING):
        return None
    for key in ("positionrule", "sizerule"):
        if values[key] in ("", MISSING):
            values[key] = "3"  # Apply Initially
    return values

def manifest_state(folder):
    try:
        return json.loads((folder / "manifest.json").read_text()).get("state")
    except (OSError, ValueError, AttributeError):
        return None

def backup_state():
    return manifest_state(BACKUP)

def set_aside_undone_backup():
    if BACKUP.exists() and backup_state() == "undone":
        BACKUP.rename(BACKUP.with_name(BACKUP.name + time.strftime(".undone-%Y%m%d-%H%M%S")))

def preflight():
    if os.geteuid() == 0:
        raise ValueError("Run as your desktop user, without sudo")
    if CONFIG != HOME_DIR / ".config" or DATA != HOME_DIR / ".local/share":
        raise ValueError("Non-default XDG paths need review")
    if any(c in str(HOME_DIR) for c in "\n\r\"\\`$%"):
        raise ValueError("Home path requires additional desktop-file escaping")
    for name in ("python3", "kwriteconfig6", "kreadconfig6", "busctl", "systemctl"):
        if not shutil.which(name):
            raise ValueError("Required command is missing: " + name + " (this repair targets a KDE Plasma 6 session)")
    if manifest_state(R1_BACKUP) in ("applied", "prepared"):
        raise ValueError("Startup repair r1 is installed (" + str(R1_BACKUP) + "). Undo it with the r1 installer first")
    for path in (BASE / "launcher.py", BASE / "compatibility.py", BASE / "installer.sh", LOCAL_DESKTOP, KWINRC):
        if not path.is_file() or path.is_symlink():
            raise ValueError("Expected regular file is missing or a symlink: " + str(path))
    if BACKUP.exists() or BACKUP.is_symlink():
        if backup_state() != "undone":
            raise ValueError("Repair backup already exists, so the repair is installed. Use --status or --undo")
        print("Note: the backup of an earlier, undone installation will be set aside as " + BACKUP.name + ".undone-<time>")
    for path in (LAUNCHER, GEOMETRY_FILE, ALIAS_DESKTOP, AUTOSTART):
        if path.exists() or path.is_symlink():
            raise ValueError("New destination already exists; needs review: " + str(path))
    if not PACKAGE_APP.is_file():
        raise ValueError("Vboard package file not found: " + str(PACKAGE_APP) + " (this release targets the Arch/CachyOS package layout)")
    check_vboard()
    ast.parse((BASE / "launcher.py").read_text())
    compile(RUNTIME, str(LAUNCHER), "exec")
    validate_launch_hook(PACKAGE_APP.read_text())
    if "installer.sh" not in LOCAL_DESKTOP.read_text() or "--run" not in LOCAL_DESKTOP.read_text():
        raise ValueError("Local Vault menu launcher differs from the reviewed version")
    allowed = {str(LOCAL_DESKTOP), "/usr/share/applications/io.github.archisman-panigrahi.vboard.desktop", "", MISSING}
    if read_key(KWINRC, "Wayland", "InputMethod") not in allowed:
        raise ValueError("A different input method is selected; needs review")
    geometry = rule_geometry()
    print("Checked: Vboard package, launcher, dependencies and destinations; window rule: "
          + (("position " + geometry["position"] + ", size " + geometry["size"]) if geometry else "none (the compositor will place the keyboard)") + ".")
    return geometry

def refresh_menu():
    for args in (["systemctl", "--user", "daemon-reload"], ["kbuildsycoca6", "--noincremental"]):
        if shutil.which(args[0]):
            try:
                result = run(args, check=False)
                if result.returncode:
                    print("Note: " + args[0] + " returned " + str(result.returncode) + "; login will refresh it.")
            except subprocess.SubprocessError:
                print("Note: menu/session refresh timed out; login will refresh it.")

def write_manifest(manifest):
    write_atomic(BACKUP / "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode(), 0o600)

def restore(manifest, strict):
    # Inspect every destination before changing any, so undo never silently
    # discards later edits to launcher files.
    if strict:
        for item in manifest["files"]:
            path = Path(item["path"])
            if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != item["installed_sha256"]:
                raise ValueError("Undo stopped because this file changed: " + str(path))
        if read_key(KWINRC, "Wayland", "InputMethod") != "":
            raise ValueError("Undo stopped: InputMethod changed after this repair")
    for item in reversed(manifest["files"]):
        path = Path(item["path"])
        if item["original"] is None:
            path.unlink(missing_ok=True)
        else:
            saved = BACKUP / item["original"]
            write_atomic(path, saved.read_bytes(), item["mode"])
    write_key(KWINRC, "Wayland", "InputMethod", manifest["input_method"])
    if manifest.get("rule_values") and rule_present():
        for key, value in manifest["rule_values"].items():
            write_key(RULES, "vboard", key, value)
    manifest["state"] = "undone"
    write_manifest(manifest)
    refresh_menu()
    print("Previous launchers and startup selection restored; backup retained at " + str(BACKUP))

def apply():
    geometry = preflight()
    manifest = {"revision": REVISION, "state": "prepared", "input_method": read_key(KWINRC, "Wayland", "InputMethod"),
                "rule_values": ({key: read_key(RULES, "vboard", key) for key in RULE_KEYS} if rule_present() else None),
                "geometry": geometry, "files": []}
    set_aside_undone_backup()
    BACKUP.mkdir(mode=0o700)
    shutil.copy2(KWINRC, BACKUP / "kwinrc.reference")
    if RULES.is_file():
        shutil.copy2(RULES, BACKUP / "kwinrulesrc.reference")
    for index, (path, data, mode) in enumerate(outputs(geometry)):
        original = None
        old_mode = mode
        if path.exists():
            original = "file-" + str(index) + ".original"
            old_mode = stat.S_IMODE(path.stat().st_mode)
            shutil.copy2(path, BACKUP / original)
        manifest["files"].append({"path": str(path), "original": original, "mode": old_mode, "installed_sha256": digest(data)})
    write_manifest(manifest)
    try:
        for path, data, mode in outputs(geometry):
            write_atomic(path, data, mode)
        # Stage for next login. Do not notify KWin or stop the working keyboard.
        write_key(KWINRC, "Wayland", "InputMethod", "")
        if read_key(KWINRC, "Wayland", "InputMethod") != "":
            raise ValueError("InputMethod setting did not save")
        for item in manifest["files"]:
            if digest(Path(item["path"]).read_bytes()) != item["installed_sha256"]:
                raise ValueError("Installed file verification failed")
        manifest["state"] = "applied"
        write_manifest(manifest)
    except Exception:
        restore(manifest, strict=False)
        raise
    refresh_menu()
    print("Installed and verified. The currently running keyboard was not restarted.")
    if geometry:
        print("Next login: wait for Plasma/uinput, apply position " + geometry["position"] + " and size " + geometry["size"] + ", then start Local Vault.")
    else:
        print("Next login: wait for Plasma/uinput, then start Local Vault. No window rule was found, so KWin places the keyboard;")
        print("set a position and size for Vboard in System Settings > Window Rules and run --record-geometry to keep them.")
    print("Backup: " + str(BACKUP))
    for path, _, _ in outputs(geometry):
        print("Program/startup file: " + str(path))
    print("Changed setting: " + str(KWINRC) + " [Wayland] InputMethod is empty (normal desktop autostart now supplies Vboard).")
    print("Status: installed; keyboard operation and the next-login position still need your test.")

def record_geometry():
    if os.geteuid() == 0:
        raise ValueError("Run as your desktop user, without sudo")
    manifest = json.loads((BACKUP / "manifest.json").read_text())
    if manifest["state"] != "applied":
        raise ValueError("The repair is not applied; nothing recorded")
    geometry = rule_geometry()
    if geometry is None:
        raise ValueError("No Vboard window rule with a position and size was found; nothing recorded")
    data = geometry_bytes(geometry)
    write_atomic(GEOMETRY_FILE, data, 0o600)
    for item in manifest["files"]:
        if item["path"] == str(GEOMETRY_FILE):
            item["installed_sha256"] = digest(data)
    manifest["geometry"] = geometry
    write_manifest(manifest)
    print("Recorded starting geometry: position " + geometry["position"] + ", size " + geometry["size"] + ". It is applied at the next login.")

def status():
    print("InputMethod:", repr(read_key(KWINRC, "Wayland", "InputMethod")))
    if (BACKUP / "manifest.json").is_file():
        manifest = json.loads((BACKUP / "manifest.json").read_text())
        print("Repair state:", manifest["state"], "(" + manifest.get("revision", "r2") + ")")
        for item in manifest["files"]:
            path = Path(item["path"])
            ok = path.is_file() and not path.is_symlink() and digest(path.read_bytes()) == item["installed_sha256"]
            print("Verified" if ok else "Missing/changed", str(path))
        print("Saved geometry:", manifest.get("geometry") or "none")
    else:
        print("Repair is not installed")
    if (R1_BACKUP / "manifest.json").is_file():
        print("Note: a startup repair r1 backup exists at " + str(R1_BACKUP) + " (state: " + str(manifest_state(R1_BACKUP)) + ")")
    if rule_present():
        print("Window rule:", {key: read_key(RULES, "vboard", key) for key in RULE_KEYS})
    else:
        print("Window rule: none")
    log = Path(os.environ.get("XDG_STATE_HOME", str(HOME_DIR / ".local/state"))) / "vboard-local-vault/startup.log"
    if log.is_file():
        print("Recent launcher messages:")
        print("\n".join(log.read_text().splitlines()[-15:]))

def main():
    mode = sys.argv[1] if len(sys.argv) == 2 else "--help"
    if mode in ("--apply", "--undo", "--record-geometry") and os.geteuid() == 0:
        raise ValueError("Run as your desktop user, without sudo")
    if mode == "--apply":
        apply()
    elif mode == "--check":
        preflight()
        print("Read-only preflight passed")
    elif mode == "--undo":
        manifest = json.loads((BACKUP / "manifest.json").read_text())
        if manifest["state"] != "applied":
            raise ValueError("Backup is not marked applied; no changes made")
        restore(manifest, strict=True)
        print("Quit and reopen Local Vault if testing now; startup rollback takes effect on next login.")
    elif mode == "--status":
        status()
    elif mode == "--record-geometry":
        record_geometry()
    else:
        print("Vboard desktop-session startup repair " + REVISION + " (no sudo).")
        print("Usage: bash vboard-startup-repair-r2.sh --check | --apply | --status | --record-geometry | --undo")
        print("Uses the installed Local Vault modules; no downloads or package changes.")
        print("Adds desktop autostart and menu launchers for Local Vault, stages an empty KWin InputMethod.")
        print("On launch: waits up to 60 seconds for Plasma and /dev/uinput, prevents the package rule reset,")
        print("then applies the saved starting position/size (from your Vboard window rule) before starting Local Vault.")
        print("--record-geometry saves the current rule's position/size after you change it in System Settings.")
        print("The app-ID menu alias redirects desktop-file-based launches to Local Vault.")
        print("No SDDM/login-monitor changes are included. Backups: " + str(BACKUP))

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("Vboard startup repair: " + str(exc), file=sys.stderr)
        raise SystemExit(1)
PY_VBOARD_REPAIR
