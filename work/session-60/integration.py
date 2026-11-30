"""In-process Vboard patch; installed package files are never modified."""
import os
from pathlib import Path
import signal
import subprocess
import sys


def install_patches(window_module):
    Gtk, GLib = window_module.Gtk, window_module.GLib
    cls = window_module.VirtualKeyboard
    original_row = cls.create_row
    original_track = cls.track_current_word
    original_suggest = cls.update_suggestions
    original_enable = cls.enable_gesture_typing
    children = []

    def private(window):
        return getattr(window, '_local_vault_private', False)

    def track(window, *args, **kwargs):
        if private(window):
            window.current_word = ''
            window.suggestion_override = None
            return
        return original_track(window, *args, **kwargs)

    def suggest(window):
        if private(window):
            window.current_word = ''
            window.suggestion_override = None
            for button in window.suggestion_buttons:
                button.set_label(' ')
                button.set_sensitive(False)
                button.get_style_context().remove_class('has-suggestion')
            return
        return original_suggest(window)

    def enable(window, sync_controls=True, save=True):
        if private(window):
            # Remember the user's preference, but do not create a gesture buffer.
            window.gesture_enabled = True
            if sync_controls:
                window.sync_gesture_controls()
                window.sync_visual_feedback_controls()
            if save:
                window.save_settings()
            return
        return original_enable(window, sync_controls=sync_controls, save=save)

    def set_private(window, enabled):
        if private(window) == enabled:
            return
        window._local_vault_private = enabled
        if enabled:
            preference = window.gesture_enabled
            window.disable_gesture_typing(sync_controls=False, save=False)
            window.gesture_enabled = preference
        window.current_word = ''
        window.suggestion_override = None
        if not enabled and window.gesture_enabled:
            original_enable(window, sync_controls=False, save=False)
        window.update_suggestions()

    def finish(window):
        window._local_vault_process = None
        window._local_vault_open_pending = False
        set_private(window, False)

    def error(window):
        dialog = Gtk.MessageDialog(transient_for=window, modal=False,
                                   message_type=Gtk.MessageType.ERROR,
                                   buttons=Gtk.ButtonsType.CLOSE,
                                   text='The local password window could not start.')
        dialog.format_secondary_text('Your keyboard is still available. Try closing any existing vault window, then press PW again.')
        dialog.connect('response', lambda widget, response: widget.destroy())
        dialog.show_all()

    def open_vault(button, window):
        window.stop_key_repeat()
        window.reset_modifiers()
        # Protect the input path BEFORE asking the helper to display a field.
        set_private(window, True)
        window._local_vault_open_pending = True
        child = getattr(window, '_local_vault_process', None)
        if child is not None and child.poll() is None:
            # Signal handler is installed before the first window appears.
            # Do not signal during startup, when SIGUSR1 would terminate Python.
            if getattr(window, '_local_vault_ready', False):
                try:
                    child.send_signal(signal.SIGUSR1)
                except ProcessLookupError:
                    pass
            return
        window._local_vault_ready = False
        try:
            child = subprocess.Popen([sys.executable, '-B', str(Path(__file__).with_name('vault_ui.py')), str(os.getpid())],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, close_fds=True)
            os.set_blocking(child.stdout.fileno(), False)
            window._local_vault_process = child
            children.append(child)
        except OSError:
            finish(window)
            error(window)
            return
        pending_output = b''
        def poll():
            nonlocal pending_output
            try:
                output = child.stdout.read(4096)
            except OSError:
                output = None
            if output:
                pending_output += output
                while b'\n' in pending_output:
                    line, pending_output = pending_output.split(b'\n', 1)
                    if getattr(window, '_local_vault_process', None) is not child:
                        continue
                    if line == b'READY':
                        window._local_vault_ready = True
                    elif line == b'PRIVATE':
                        set_private(window, True)
                        window._local_vault_open_pending = False
                    elif line == b'IDLE' and not window._local_vault_open_pending:
                        set_private(window, False)
            code = child.poll()
            if code is None:
                return True
            child.stdout.close()
            if getattr(window, '_local_vault_process', None) is child:
                finish(window)
                if code != 0:
                    error(window)
            children.remove(child)
            return False
        GLib.timeout_add(200, poll)

    def row(window, grid, row_index, keys):
        original_row(window, grid, row_index, keys)
        if row_index == 3 and list(keys) == ['Shift_L', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'Shift_R', '↑']:
            button = Gtk.Button(label='PW')
            button.set_can_focus(False)
            button.set_tooltip_text('Open your local encrypted passwords')
            button.get_accessible().set_name('Local passwords')
            button.connect('clicked', open_vault, window)
            grid.attach(button, 28, 3, 2, 1)

    cls.create_row = row
    cls.track_current_word = track
    cls.update_suggestions = suggest
    cls.enable_gesture_typing = enable

    def cleanup():
        for child in children:
            if child.poll() is None:
                child.terminate()
    return cleanup
