import sys
from compatibility import check_source, ROOT

def main():
    check_source()
    sys.path.insert(0, str(ROOT))
    sys.argv = ['/usr/bin/vboard']
    from vboard import main as vboard_main
    from vboard import window
    from vboard.constants import KEY_WIDTHS
    if window.KEY_WIDTHS is not KEY_WIDTHS:
        raise ValueError('Vboard uses a different width table; no adjustment made.')
    KEY_WIDTHS['Shift_L'] = 4
    from integration import install_patches
    cleanup = install_patches(window)
    try:
        return vboard_main()
    finally:
        cleanup()

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f'Vboard Local Vault: {exc}', file=sys.stderr)
        raise SystemExit(1)
