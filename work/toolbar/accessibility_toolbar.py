"""Personal Vboard header extension; package files and vault code stay untouched."""
import ast
import copy
import os
from pathlib import Path
import signal
import subprocess
import sys
from accessibility_model import ConfigError,chord_text,shortcut_file

BACKEND_PATH=Path('/usr/share/vboard/vboard/input_backends.py')
EXTRA_NAMES={'PrintScreen':'KEY_SYSRQ','PageUp':'KEY_PAGEUP','PageDown':'KEY_PAGEDOWN',
             'Delete':'KEY_DELETE','Insert':'KEY_INSERT','Home':'KEY_HOME','End':'KEY_END',
             **{f'F{i}':f'KEY_F{i}' for i in range(1,13)}}
MODIFIER_NAMES={'Ctrl':'Ctrl_L','Alt':'Alt_L','Shift':'Shift_L','Super':'Super_L'}
FIXED=[('Copy','C',['Ctrl']),('Paste','V',['Ctrl']),('PrtSc','PrintScreen',[]),
       ('PgUp','PageUp',[]),('PgDn','PageDown',[]),('Delete','Delete',[])]


REFERENCE_HEADER = {'create_settings': "def create_settings(self):\n    self.esc_button = Gtk.Button(label='ESC')\n    self.esc_button.connect('clicked', lambda widget: self.emit_key('Esc'))\n    self.esc_button.set_name('esc-button')\n    self.header.pack_start(self.esc_button)\n    self.create_button('☰', self.change_visibility, callbacks=1)\n    self.create_button('Options', self.open_settings_dialog, callbacks=1, hide_with_menu=False)\n    self.create_button('+', self.change_opacity, True, 2)\n    self.create_button('-', self.change_opacity, False, 2)\n    self.create_button(f'{self.opacity}')\n    self.color_combobox.append_text('Change Background')\n    self.color_combobox.connect('changed', self.change_color)\n    self.color_combobox.set_name('combobox')\n    self.header.pack_end(self.color_combobox)\n    for label, _color in COLOR_CHOICES:\n        self.color_combobox.append_text(label)\n    if self.style_variant == 'onboard':\n        active_label = 'Onboard Droid Theme'\n    else:\n        active_label = None\n    if self.style_variant == 'enhanced':\n        for label, color in COLOR_CHOICES:\n            if isinstance(color, tuple) and len(color) == 2 and (color[0] == ENHANCED_BACKGROUND_PRESET) and (color[1] == self.bg_color):\n                active_label = label\n                break\n    elif active_label is None:\n        for label, color in COLOR_CHOICES:\n            if color == self.bg_color:\n                active_label = label\n                break\n    active_index = 0\n    if active_label is not None:\n        for index, (label, _color) in enumerate(COLOR_CHOICES, start=1):\n            if label == active_label:\n                active_index = index\n                break\n    self.color_combobox.set_active(active_index)", 'create_button': "def create_button(self, label_='', callback=None, callback2=None, callbacks=0, hide_with_menu=True):\n    button = Gtk.Button(label=label_)\n    button.set_name('headbar-button')\n    if callbacks == 1:\n        button.connect('clicked', callback)\n    elif callbacks == 2:\n        button.connect('clicked', callback, callback2)\n    if label_ == self.opacity:\n        self.opacity_btn = button\n        self.opacity_btn.set_tooltip_text('opacity')\n    button.get_style_context().add_class('header-button')\n    self.header.pack_end(button)\n    if hide_with_menu:\n        self.buttons.append(button)\n    return button"}

def check_header_source(source):
    tree=ast.parse(source)
    cls=next((n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='VirtualKeyboard'),None)
    if cls is None: raise ValueError('The Vboard keyboard class has changed.')
    methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
    for name,expected in REFERENCE_HEADER.items():
        actual=methods.get(name)
        if actual is None or ast.dump(actual,include_attributes=False)!=ast.dump(ast.parse(expected).body[0],include_attributes=False):
            raise ValueError('The Vboard header has changed; send window.py for review.')


def backend_init_node(source):
    tree=ast.parse(source)
    cls=next((n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='UInputBackend'),None)
    if cls is None: raise ValueError('Vboard UInputBackend has changed; no files were changed.')
    init=next((n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='__init__'),None)
    if init is None: raise ValueError('Vboard input initialisation has changed.')
    anchor=ast.parse('self.device = uinput.Device(list(self.key_map.values()))').body[0]
    matches=[i for i,n in enumerate(init.body) if ast.dump(n,include_attributes=False)==ast.dump(anchor,include_attributes=False)]
    if len(matches)!=1: raise ValueError('Vboard device creation differs from the reviewed form; send input_backends.py for review.')
    index=matches[0]
    assigned_map=any(isinstance(n,ast.Assign) and isinstance(n.value,ast.Dict) and
                     any(isinstance(t,ast.Attribute) and isinstance(t.value,ast.Name) and t.value.id=='self' and t.attr=='key_map' for t in n.targets)
                     for n in init.body[:index])
    if not assigned_map: raise ValueError('Vboard no longer uses the reviewed key map.')
    return init,index


def patch_backend(backend_module,source=None):
    cls=backend_module.UInputBackend
    if getattr(cls,'_accessibility_patched',False): return
    init,index=backend_init_node(source if source is not None else BACKEND_PATH.read_text())
    init=copy.deepcopy(init)
    init.body.insert(index,ast.parse('self.key_map.update(_vboard_accessibility_extra_keys())').body[0])
    module=ast.fix_missing_locations(ast.Module(body=[init],type_ignores=[]))
    namespace=dict(cls.__init__.__globals__)
    def extra_keys():
        return {key:getattr(backend_module.uinput,constant) for key,constant in EXTRA_NAMES.items()}
    namespace['_vboard_accessibility_extra_keys']=extra_keys
    exec(compile(module,str(BACKEND_PATH),'exec'),namespace)
    cls.__init__=namespace['__init__']; cls._accessibility_patched=True


def send_combo(window,key,modifiers):
    window.stop_key_repeat()
    window.reset_modifiers()
    flags={name:False for name in window.modifiers}
    for name in modifiers: flags[MODIFIER_NAMES[name]]=True
    # Exact chord, not whatever sticky modifiers happened to be selected earlier.
    try:
        window.emit_key(key,flags)
    except Exception:
        backend=window.backend
        if hasattr(backend,'device') and hasattr(backend,'key_map'):
            for token in [key]+[name for name,active in flags.items() if active]:
                try: backend.device.emit(backend.key_map[token],0)
                except Exception: pass
        raise


def install_toolbar(window_module,backend_module):
    check_header_source(BACKEND_PATH.with_name('window.py').read_text())
    patch_backend(backend_module)
    Gtk,Gdk,GLib=window_module.Gtk,window_module.Gdk,window_module.GLib
    from gi.repository import Pango
    original=window_module.VirtualKeyboard.create_settings
    helpers={}; processes=[]

    def message(window,text):
        dialog=Gtk.MessageDialog(transient_for=window,modal=False,
            message_type=Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.CLOSE,text=text)
        dialog.connect('response',lambda widget,response:widget.destroy()); dialog.show_all()

    def reload_settings(window):
        try: value=shortcut_file().read()
        except (OSError,ConfigError): return True
        window._accessibility_settings=value
        for i,button in enumerate(window._custom_buttons):
            button.set_label(value['slots'][i]['label'])
            button.get_accessible().set_name(value['slots'][i]['label'])
            button.get_child().set_ellipsize(Pango.EllipsizeMode.END)
            button.get_child().set_max_width_chars(8)
            button.set_tooltip_text(chord_text(value['slots'][i]))
        for caption in ('Copy','Paste'):
            window._fixed_buttons[caption].set_label(caption+' T' if value['terminal_mode'] else caption)
            window._fixed_buttons[caption].set_tooltip_text(('Ctrl+Shift+' if value['terminal_mode'] else 'Ctrl+')+('C' if caption=='Copy' else 'V'))
        toggle=window._terminal_toggle
        if toggle.get_active()!=value['terminal_mode']:
            window._sync_terminal_toggle=True; toggle.set_active(value['terminal_mode']); window._sync_terminal_toggle=False
        return True

    def launch_helper(window,mode):
        current=helpers.get(mode)
        if current and current['child'].poll() is None:
            if current['ready']:
                try: current['child'].send_signal(signal.SIGUSR1)
                except ProcessLookupError: pass
            return
        try:
            child=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('accessibility_ui.py')),mode,str(os.getpid())],
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,close_fds=True)
            os.set_blocking(child.stdout.fileno(),False)
        except OSError:
            message(window,'The accessibility window could not start.'); return
        state={'child':child,'ready':False,'buffer':b''}; helpers[mode]=state; processes.append(child)
        def poll():
            data=child.stdout.read(4096)
            if data:
                state['buffer']+=data
                while b'\n' in state['buffer']:
                    line,state['buffer']=state['buffer'].split(b'\n',1)
                    if line==b'READY': state['ready']=True
                    elif line==b'SAVED': reload_settings(window)
            code=child.poll()
            if code is None: return True
            child.stdout.close(); processes.remove(child)
            if helpers.get(mode) is state: helpers.pop(mode,None)
            reload_settings(window)
            if code!=0: message(window,'The accessibility window could not start. Check ~/.config/vboard/accessibility/ for invalid settings.')
            return False
        GLib.timeout_add(200,poll)

    def create_settings(window):
        original(window)
        header=window.header
        old_buttons=list(window.buttons)
        options=next(child for child in header.get_children() if isinstance(child,Gtk.Button) and child.get_label()=='Options')
        # Reuse existing appearance controls, callbacks, and saved preferences.
        for child in list(header.get_children()):
            if child is not window.esc_button: header.remove(child)
        header.set_title(''); header.set_subtitle(None); header.set_show_close_button(False)
        header.set_decoration_layout('')
        bar=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=3)
        bar.set_name('shortcut-bar'); bar.set_homogeneous(True); bar.set_hexpand(True)
        header.set_custom_title(bar)
        menu=Gtk.MenuButton(label='Menu'); menu.set_can_focus(False); header.pack_end(menu)
        popover=Gtk.Popover.new(menu); popover.set_position(Gtk.PositionType.BOTTOM); menu.set_popover(popover)
        contents=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); contents.set_border_width(12)
        popover.add(contents)
        def menu_action(label,callback):
            widget=Gtk.Button(label=label); widget.set_size_request(-1,44)
            def clicked(button): popover.popdown(); callback()
            widget.connect('clicked',clicked); contents.pack_start(widget,False,False,0); return widget
        menu_action('Configure custom buttons…',lambda:launch_helper(window,'shortcuts'))
        terminal=Gtk.CheckButton(label='Terminal Copy/Paste'); window._terminal_toggle=terminal
        terminal.set_tooltip_text('Ctrl+Shift+C and Ctrl+Shift+V; toolbar labels show Copy T / Paste T.')
        contents.pack_start(terminal,False,False,0)
        def toggle(widget):
            if getattr(window,'_sync_terminal_toggle',False): return
            try:
                file=shortcut_file(); value=file.read(); value['terminal_mode']=widget.get_active(); file.save(value)
                reload_settings(window)
            except (OSError,ConfigError) as exc:
                message(window,str(exc)); reload_settings(window)
        terminal.connect('toggled',toggle)
        contents.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,0)
        contents.pack_start(Gtk.Label(label='Appearance',xalign=0),False,False,0)
        contents.pack_start(window.color_combobox,False,False,0)
        opacity_row=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=6)
        opacity_row.pack_start(Gtk.Label(label='Opacity'),False,False,0)
        for wanted in ('-',window.opacity,'+'):
            found=next(b for b in old_buttons if b.get_label()==wanted)
            opacity_row.pack_start(found,True,True,0)
        contents.pack_start(opacity_row,False,False,0)
        contents.pack_start(options,False,False,0)
        options.connect('clicked',lambda widget:popover.popdown())
        def hide_keyboard():
            window.save_settings(); window.hide(); window.update_tray_menu()
        menu_action('Hide keyboard',hide_keyboard)
        menu_action('Quit Vboard',lambda:window.on_tray_quit(None))
        window.buttons=[]  # Old visibility-toggle controls are no longer in the header.
        window._custom_buttons=[]; window._fixed_buttons={}
        def add(label,action,accessible=None):
            widget=Gtk.Button(label=label); widget.set_can_focus(False); widget.set_hexpand(True)
            text=widget.get_child(); text.set_ellipsize(Pango.EllipsizeMode.END); text.set_max_width_chars(8)
            widget.get_accessible().set_name(accessible or label)
            widget.connect('clicked',action); bar.pack_start(widget,True,True,0); return widget
        def custom(index):
            reload_settings(window)
            slot=window._accessibility_settings['slots'][index]
            if not slot['key']: launch_helper(window,'shortcuts'); return
            try: send_combo(window,slot['key'],slot['modifiers'])
            except Exception: message(window,'The shortcut could not be sent. Check Vboard input access.')
        for index in range(2):
            window._custom_buttons.append(add(f'Custom {index+1}',lambda widget,i=index:custom(i)))
        def fixed(caption,key,mods):
            reload_settings(window)
            chosen=list(mods)
            if caption in ('Copy','Paste') and window._accessibility_settings['terminal_mode']: chosen.append('Shift')
            try: send_combo(window,key,chosen)
            except Exception: message(window,'The key could not be sent. Check Vboard input access.')
        for caption,key,mods in FIXED:
            b=add(caption,lambda widget,c=caption,k=key,m=mods:fixed(c,k,m),key if caption not in ('Copy','Paste') else caption)
            b.set_tooltip_text(key); window._fixed_buttons[caption]=b
        commands=add('Commands',lambda widget:launch_helper(window,'commands'),'Linux commands')
        commands.set_name('commands-button'); commands.set_tooltip_text('Linux commands — click an entry to copy')
        window._accessibility_settings={'terminal_mode':False,'slots':[{'label':'Custom 1','key':'','modifiers':[]},{'label':'Custom 2','key':'','modifiers':[]}]}
        reload_settings(window)
        css=Gtk.CssProvider(); css.load_from_data(b'''
            #vboard-main #shortcut-bar button {min-width:0; min-height:44px; padding:2px 1px;}
            #vboard-main #shortcut-bar button label {font-size:16px;}
            #vboard-main #shortcut-bar #commands-button label {font-size:14px;}
        ''')
        screen=window.get_screen()
        if screen: Gtk.StyleContext.add_provider_for_screen(screen,css,Gtk.STYLE_PROVIDER_PRIORITY_USER+1)
        window._accessibility_css=css
        contents.show_all(); bar.show_all(); menu.show()
        source=GLib.timeout_add(1000,reload_settings,window)
        window.connect('destroy',lambda widget:GLib.source_remove(source))
    window_module.VirtualKeyboard.create_settings=create_settings

    def cleanup():
        for child in processes:
            if child.poll() is None: child.terminate()
    return cleanup
