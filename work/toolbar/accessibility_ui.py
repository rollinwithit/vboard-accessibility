"""Accessible shortcut editor and copy-only command palette, in a Qt process."""
import os
from pathlib import Path
import queue
import signal
import sys
import threading
from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtWidgets import (QApplication,QCheckBox,QComboBox,QDialog,QFormLayout,
    QHBoxLayout,QLabel,QLineEdit,QListWidget,QListWidgetItem,QPlainTextEdit,
    QPushButton,QVBoxLayout,QWidget)
from accessibility_model import (ConfigError,KEYS,MODIFIERS,chord_text,command_file,
                                 discover_commands,shortcut_file,validate_commands)

WAKE=False
STOP=False
STYLE='''
QWidget {font-size:17px;}
QPushButton {min-height:42px;padding:5px 10px;}
QLineEdit,QComboBox {min-height:38px;padding:3px 6px;}
QCheckBox {min-height:38px;}
QCheckBox::indicator {width:24px;height:24px;}
QScrollBar:vertical {width:26px;}
'''


def label(text):
    widget=QLabel(text); widget.setWordWrap(True); widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def button(text,action):
    widget=QPushButton(text); widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    widget.clicked.connect(action); return widget


class ShortcutEditor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Vboard — custom shortcuts')
        self.resize(520,650); self.setMinimumWidth(430)
        self.file=shortcut_file(); self.value=self.file.read()
        layout=QVBoxLayout(self)
        layout.addWidget(label('Choose a name, modifiers and one key for each button. No physical keyboard shortcut is needed.'))
        self.controls=[]
        for i,slot in enumerate(self.value['slots']):
            layout.addWidget(label(f'Custom button {i+1}'))
            name=QLineEdit(slot['label']); name.setMaxLength(16); name.setAccessibleName(f'Button {i+1} name')
            layout.addWidget(name)
            row=QHBoxLayout(); layout.addLayout(row)
            checks={}
            for modifier in MODIFIERS:
                check=QCheckBox(modifier); check.setChecked(modifier in slot['modifiers'])
                checks[modifier]=check; row.addWidget(check)
            keys=QComboBox(); keys.addItem('Not configured','')
            for key in KEYS: keys.addItem(key,key)
            keys.setCurrentIndex(keys.findData(slot['key'])); keys.setAccessibleName(f'Button {i+1} key')
            layout.addWidget(keys)
            self.controls.append((name,checks,keys))
        self.terminal=QCheckBox('Terminal Copy/Paste (Ctrl+Shift+C / V)')
        self.terminal.setChecked(self.value['terminal_mode']); layout.addWidget(self.terminal)
        self.status=label(''); layout.addWidget(self.status)
        row=QHBoxLayout(); layout.addLayout(row)
        row.addWidget(button('Save',self.save)); row.addWidget(button('Cancel',self.close))
        layout.addStretch()

    def save(self):
        value={'version':1,'terminal_mode':self.terminal.isChecked(),'slots':[]}
        for name,checks,keys in self.controls:
            value['slots'].append({'label':name.text().strip(),'key':keys.currentData(),
                                  'modifiers':[m for m in MODIFIERS if checks[m].isChecked()]})
        try:
            self.file.save(value)
        except (ConfigError,OSError) as exc:
            self.status.setText(str(exc)); return
        print('SAVED',flush=True)
        self.close()


class CommandEditor(QDialog):
    def __init__(self,parent,entry=None):
        super().__init__(parent)
        self.setWindowTitle('Edit command' if entry else 'Add command')
        self.resize(470,430)
        self.result_entry=None
        value=entry or {'category':'My commands','label':'','command':'','note':''}
        layout=QVBoxLayout(self)
        layout.addWidget(label('Saved as plain text. Keep passwords in PW. Commands must fit on one line.'))
        self.fields={}
        for name,caption,length in [('label','Name',80),('category','Category',40),('command','Command to copy',8192),('note','Note / placeholders',500)]:
            layout.addWidget(label(caption)); field=QLineEdit(value[name]); field.setMaxLength(length)
            field.setAccessibleName(caption); self.fields[name]=field; layout.addWidget(field)
        self.status=label(''); layout.addWidget(self.status)
        row=QHBoxLayout(); layout.addLayout(row)
        row.addWidget(button('Save',self.save)); row.addWidget(button('Cancel',self.reject))
        self.fields['label'].setFocus()

    def save(self):
        result={name:field.text() for name,field in self.fields.items()}
        result['label']=result['label'].strip(); result['category']=result['category'].strip()
        try: validate_commands({'version':1,'entries':[result]})
        except ConfigError as exc: self.status.setText(str(exc)); return
        self.result_entry=result; self.accept()


class CommandsWindow(QWidget):
    def __init__(self,app):
        super().__init__()
        self.app=app; self.final_close=False
        self.setWindowTitle('Vboard — Linux commands')
        self.resize(450,800); self.setMinimumSize(360,560)
        self.file=command_file(); self.value=self.file.read(); self.installed=[]
        self.scan_results=queue.Queue(); self.visible_entries=[]
        self.dialog=None
        layout=QVBoxLayout(self)
        layout.addWidget(label('Click once to copy. Paste into your console, then press Enter there when ready.'))
        self.source=QComboBox(); self.source.addItems(['Saved command recipes','Installed commands'])
        self.source.currentIndexChanged.connect(self.source_changed); layout.addWidget(self.source)
        self.search=QLineEdit(); self.search.setPlaceholderText('Search names or commands…')
        self.search.setAccessibleName('Search commands'); layout.addWidget(self.search)
        self.search.textChanged.connect(self.rebuild)
        self.category=QComboBox(); self.category.currentIndexChanged.connect(self.rebuild); layout.addWidget(self.category)
        self.list=QListWidget(); self.list.setWordWrap(True); self.list.setSpacing(3)
        self.list.itemClicked.connect(self.copy_item); layout.addWidget(self.list,1)
        self.preview=QPlainTextEdit(); self.preview.setReadOnly(True); self.preview.setMaximumHeight(88)
        self.preview.setPlaceholderText('The copied command appears here.'); layout.addWidget(self.preview)
        self.note=label(''); layout.addWidget(self.note)
        controls=QHBoxLayout(); layout.addLayout(controls)
        self.add_button=button('Add',self.add_entry); controls.addWidget(self.add_button)
        self.edit_button=button('Edit',self.edit_entry); controls.addWidget(self.edit_button)
        self.delete_button=button('Delete',self.delete_entry); controls.addWidget(self.delete_button)
        self.status=label(''); layout.addWidget(self.status)
        layout.addWidget(button('Hide',self.hide))
        self.source_changed()
        def scan():
            try: self.scan_results.put(discover_commands())
            except Exception: self.scan_results.put([])
        threading.Thread(target=scan,daemon=True).start()
        self.scan_timer=QTimer(self); self.scan_timer.timeout.connect(self.collect_scan); self.scan_timer.start(150)

    def collect_scan(self):
        try: self.installed=self.scan_results.get_nowait()
        except queue.Empty: return
        self.scan_timer.stop()
        if self.source.currentIndex()==1: self.rebuild()

    def source_changed(self,*args):
        saved=self.source.currentIndex()==0
        self.category.blockSignals(True); self.category.clear(); self.category.addItem('All categories','')
        if saved:
            for category in sorted({entry['category'] for entry in self.value['entries']},key=str.casefold):
                self.category.addItem(category,category)
        self.category.blockSignals(False); self.category.setVisible(saved)
        self.edit_button.setEnabled(saved); self.delete_button.setEnabled(saved)
        self.rebuild()

    def rebuild(self,*args):
        self.list.clear(); self.visible_entries=[]
        entries=self.value['entries'] if self.source.currentIndex()==0 else self.installed
        query=self.search.text().casefold().strip()
        category=self.category.currentData() if self.source.currentIndex()==0 else ''
        for index,entry in enumerate(entries):
            if category and entry['category']!=category: continue
            if query and query not in ' '.join(entry.values()).casefold(): continue
            item=QListWidgetItem(entry['label']+'\n'+entry['command'])
            item.setData(Qt.ItemDataRole.UserRole,index)
            item.setToolTip(entry['command']+'\n'+entry['note'])
            item.setSizeHint(QSize(0,64)); self.list.addItem(item)
        self.status.setText(f'{self.list.count()} commands • single click copies only')

    def copy_item(self,item):
        entries=self.value['entries'] if self.source.currentIndex()==0 else self.installed
        entry=entries[item.data(Qt.ItemDataRole.UserRole)]
        # No trailing newline, key injection, paste, execution or shell evaluation.
        self.app.clipboard().setText(entry['command'])
        self.preview.setPlainText(entry['command']); self.note.setText(entry['note'])
        self.status.setText('Copied — ready to paste into your console.')

    def selected(self):
        item=self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None and self.source.currentIndex()==0 else None

    def save_entries(self,entries):
        value={'version':1,'entries':entries}
        try: self.file.save(value)
        except (ConfigError,OSError) as exc:
            self.status.setText(str(exc)); return False
        self.value=value; self.source.setCurrentIndex(0); self.source_changed(); return True

    def open_editor(self,index=None):
        if self.dialog is not None: self.dialog.raise_(); self.dialog.activateWindow(); return
        dialog=CommandEditor(self,None if index is None else self.value['entries'][index]); self.dialog=dialog
        def finished(result):
            if result==QDialog.DialogCode.Accepted:
                entries=[dict(entry) for entry in self.value['entries']]
                if index is None: entries.append(dialog.result_entry)
                else: entries[index]=dialog.result_entry
                self.save_entries(entries)
            self.dialog=None; dialog.deleteLater()
        dialog.finished.connect(finished)
        dialog.setModal(True); dialog.show()

    def add_entry(self): self.open_editor()

    def edit_entry(self):
        index=self.selected()
        if index is None: self.status.setText('Choose a saved entry first.'); return
        self.open_editor(index)

    def delete_entry(self):
        index=self.selected()
        if index is None: self.status.setText('Choose a saved entry first.'); return
        dialog=QDialog(self); dialog.setWindowTitle('Delete saved command?')
        layout=QVBoxLayout(dialog); layout.addWidget(label('Remove '+self.value['entries'][index]['label']+' from your saved list?'))
        layout.addWidget(button('Delete entry',dialog.accept)); layout.addWidget(button('Keep entry',dialog.reject))
        def finished(result):
            if result==QDialog.DialogCode.Accepted:
                self.save_entries([e for i,e in enumerate(self.value['entries']) if i!=index])
            dialog.deleteLater()
        dialog.finished.connect(finished); dialog.setModal(True); dialog.show()

    def closeEvent(self,event):
        if self.final_close: event.accept()
        else: event.ignore(); self.hide()  # Keep owning copied text on Wayland.


def main():
    os.umask(0o077)
    mode=sys.argv[1]; parent=int(sys.argv[2])
    app=QApplication(['vboard-accessibility']); app.setStyleSheet(STYLE)
    app.setApplicationName('Vboard accessibility'); app.setDesktopFileName('vboard-local-vault')
    app.setQuitOnLastWindowClosed(mode!='commands')
    window=CommandsWindow(app) if mode=='commands' else ShortcutEditor()
    def wake(signum,frame):
        global WAKE
        WAKE=True
    def stop(signum,frame):
        global STOP
        STOP=True
    signal.signal(signal.SIGUSR1,wake); signal.signal(signal.SIGTERM,stop)
    def tick():
        global WAKE
        if STOP or os.getppid()!=parent:
            if isinstance(window,CommandsWindow): window.final_close=True
            app.quit(); return
        if WAKE:
            WAKE=False; window.showNormal(); window.raise_(); window.activateWindow()
    timer=QTimer(); timer.timeout.connect(tick); timer.start(200)
    window.show(); print('READY',flush=True)
    return app.exec()


if __name__=='__main__':
    try: raise SystemExit(main())
    except (OSError,ValueError,ConfigError):
        print('Accessibility window could not start. Check its settings files.',file=sys.stderr)
        raise SystemExit(1)
