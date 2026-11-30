#!/usr/bin/env bash
# Revision 2: compare both source trees using the same Python interpreter.
# Run on the CachyOS computer that has /usr/bin/vboard. No sudo.
# Install: bash vboard-wide-shift-r2.sh --install
# Check:   bash vboard-wide-shift-r2.sh --check
# Undo:    bash vboard-wide-shift-r2.sh --uninstall
#
# Creates only these personal files (resolved absolute paths are printed):
#   $HOME/.local/share/vboard-wide-shift/vboard-wide-shift.sh
#   $HOME/.local/share/applications/vboard-wide-shift.desktop
# Existing files with different contents are never overwritten.
#
# After installation, use Vboard's Options > Quit (X may only hide it),
# then open "Vboard - Wide Shift" from the application menu.
# To return to normal, quit it and open the original "Vboard" entry.
# No startup/login settings or package files are edited.
# Vboard still uses and saves its usual ~/.config/vboard/settings.conf.
#
# Change: KEY_WIDTHS["Shift_L"] = 4, in the new process only.
# On the supplied English layout, this doubles left Shift and moves Up
# from column 24 to 26, directly above Down. Overall width stays 30 units.
# Z through right Shift move one letter-key width right to make room.
# Tested against supplied Vboard 2.7.0 source; desktop test is pending.
# Compatibility checks stop if the relevant installed code/layout differs.
#
# Changelog draft (the user's CHANGELOG.md/template/next ID were not supplied):
# Status: First installation failed before any files were written.
# Revision 2 installation remains UNCONFIRMED on the user's computer.
# Change: Add personal Vboard - Wide Shift launcher; widen left Shift and
# align Up above Down. No package files or autostart entries changed.
# Verify: Launch from menu after quitting Vboard; check Shift, Z and arrows.
# Undo: Quit the custom instance; launch original Vboard; use --uninstall.

set -euo pipefail
exec python3 -B - "$0" "${1:---help}" <<'PY'
import ast
import configparser
import json
import os
from pathlib import Path
import sys

SOURCE = Path(sys.argv[1]).resolve()
MODE = sys.argv[2]
ROOT = Path('/usr/share/vboard')
PACKAGE = ROOT / 'vboard'
TARGET = Path.home() / '.local/share/vboard-wide-shift/vboard-wide-shift.sh'
DESKTOP = Path.home() / '.local/share/applications/vboard-wide-shift.desktop'
EXPECTED_CREATE_ROW = 'def create_row(self, grid, row_index, keys):\n    col = 0\n\n    for key_event in keys:\n        button = Gtk.Button(label=self.get_button_label(key_event))\n        button.add_events(\n            Gdk.EventMask.BUTTON_PRESS_MASK\n            | Gdk.EventMask.BUTTON_RELEASE_MASK\n            | Gdk.EventMask.POINTER_MOTION_MASK\n        )\n        button.connect("button-press-event", self.on_key_button_press_event, key_event)\n        button.connect("motion-notify-event", self.on_key_button_motion_event, key_event)\n        button.connect("button-release-event", self.on_key_button_release_event, key_event)\n        self.key_buttons[key_event] = button\n        if key_event in self.modifiers:\n            self.modifier_buttons[key_event] = button\n\n        width = KEY_WIDTHS.get(key_event, 2)\n\n        grid.attach(button, col, row_index, width, 1)\n        col += width'
EXPECTED_ROWS = [
    ['`', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', 'Backspace'],
    ['Tab', 'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '[', ']', '\\'],
    ['CapsLock', 'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ';', "'", 'Enter'],
    ['Shift_L', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'Shift_R', '↑'],
    ['Ctrl_L', 'Super_L', 'Alt_L', 'Space', 'Alt_R', 'Super_R', 'Ctrl_R', '←', '↓', '→'],
]

def check_source():
    tree = ast.parse((PACKAGE / 'constants.py').read_text(encoding='utf-8'))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('VERSION', 'KEY_WIDTHS'):
                    values[target.id] = ast.literal_eval(node.value)
    if values.get('VERSION') != '2.7.0':
        raise ValueError('This revision was checked against Vboard 2.7.0. Send the new version for review.')
    widths = values['KEY_WIDTHS']
    if widths.get('Shift_L') != 2:
        raise ValueError('The installed left Shift width has changed; no adjustment was made.')
    tree = ast.parse((PACKAGE / 'window.py').read_text(encoding='utf-8'))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'VirtualKeyboard')
    method = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == 'create_row')
    # Parse both trees here: ast.dump formatting changes between Python versions.
    # Keep the source compatibility check without a cross-version fingerprint.
    expected_method = ast.parse(EXPECTED_CREATE_ROW).body[0]
    if ast.dump(method, include_attributes=False) != ast.dump(expected_method, include_attributes=False):
        raise ValueError(
            'The installed create_row function differs from the supplied reference '
            f'(Python {sys.version.split()[0]}). No files were changed; send window.py for review.'
        )
    config = configparser.ConfigParser()
    config.read(Path.home() / '.config/vboard/settings.conf')
    if config.get('DEFAULT', 'keyboard_layout', fallback='en') != 'en':
        raise ValueError('Select English (US) in Vboard first; this revision matches your English screenshot.')
    effective = None
    for directory in (PACKAGE / 'layouts', Path.home() / '.config/vboard/layouts'):
        if directory.is_dir():
            for filename in sorted(directory.glob('*.json')):
                try:
                    layout = json.loads(filename.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if isinstance(layout, dict) and layout.get('id') == 'en':
                    effective = layout
    if effective is None or effective.get('rows') != EXPECTED_ROWS:
        raise ValueError('The English key arrangement differs from the one reviewed; no adjustment was made.')
    def positions(width_map):
        result = {}
        row_ends = []
        for row_index, row in enumerate(EXPECTED_ROWS):
            column = 0
            for key in row:
                width = width_map.get(key, 2)
                result[key] = (column, row_index, width)
                column += width
            row_ends.append(column)
        return result, max(row_ends)
    before, old_width = positions(widths)
    after, new_width = positions({**widths, 'Shift_L': 4})
    if (before['↑'][0], after['↑'][0], after['↓'][0], old_width, new_width) != (24, 26, 26, 30, 30):
        raise ValueError('The installed key widths differ from the reviewed geometry.')
    print('Checked: Vboard 2.7.0; left Shift 2 -> 4; Up and Down at column 26; overall width 30.', flush=True)

def desktop_content():
    # Desktop Entry Exec escaping, including literal percent field codes.
    argument = str(TARGET).replace('%', '%%')
    for char in ('\\', '"', '`', '$'):
        argument = argument.replace(char, '\\' + char)
    exec_value = '/usr/bin/bash "' + argument + '" --run'
    exec_value = exec_value.replace('\\', '\\\\')
    return ('[Desktop Entry]\nType=Application\nName=Vboard - Wide Shift\n'
            'Comment=Vboard with wider left Shift and aligned arrow keys\n'
            'Exec=' + exec_value + '\n'
            'Icon=io.github.archisman-panigrahi.vboard\n'
            'Terminal=false\nCategories=Utility;Accessibility;\n').encode()

def main():
    if MODE not in ('--install', '--check', '--run', '--uninstall', '--help'):
        raise ValueError('Use --install, --check, --run or --uninstall.')
    if MODE == '--help':
        print('Install with: bash vboard-wide-shift-r2.sh --install\n'
              'Then quit Vboard via Options > Quit and open Vboard - Wide Shift from the menu.\n'
              'Check without changes: --check\nUndo personal installation: --uninstall')
        return 0
    if os.geteuid() == 0:
        raise ValueError('Run this as your normal desktop user, without sudo.')
    if MODE in ('--install', '--check', '--run'):
        check_source()
    if MODE == '--check':
        print('Read-only check passed. No files changed.')
        return 0
    if MODE == '--run':
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        sys.argv = ['/usr/bin/vboard']
        from vboard import main as vboard_main
        from vboard.constants import KEY_WIDTHS
        from vboard.window import KEY_WIDTHS as window_widths
        if window_widths is not KEY_WIDTHS:
            raise ValueError('Vboard uses a different width table; no adjustment was made.')
        KEY_WIDTHS['Shift_L'] = 4
        return vboard_main()
    expected = {TARGET: SOURCE.read_bytes(), DESKTOP: desktop_content()}
    for path, content in expected.items():
        if path.is_symlink() or (path.exists() and path.read_bytes() != content):
            raise ValueError(f'Refusing to change an existing different file: {path}')
    if MODE == '--install':
        created = []
        try:
            for path, content in expected.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    with path.open('xb') as stream:
                        created.append(path)
                        stream.write(content)
                    path.chmod(0o644)
                print(f'Personal file: {path}')
        except Exception:
            for path in reversed(created):
                path.unlink(missing_ok=True)
            raise
        print('\nInstalled. No sudo used. No package files changed.\n'
              'Now use Vboard Options > Quit (X may only hide it), then open\n'
              'Vboard - Wide Shift from your application menu.\n'
              'Desktop behaviour remains UNCONFIRMED until you test it.')
    else:
        for path in expected:
            if path.exists():
                path.unlink()
                print(f'Removed personal file: {path}')
        try:
            TARGET.parent.rmdir()
        except OSError:
            pass
        print('Quit the custom Vboard instance and open the original Vboard entry to return to normal.')
    return 0

try:
    raise SystemExit(main())
except (OSError, ValueError, SyntaxError, KeyError, StopIteration, configparser.Error) as exc:
    print(f'Vboard Wide Shift: {exc}', file=sys.stderr)
    raise SystemExit(1)
PY
