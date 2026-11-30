"""Plain preferences and copy-only command recipes; never a shell runner."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile

CONFIG_DIR = Path.home() / '.config/vboard/accessibility'
KEYS = (['Esc','Tab','Enter','Space','Backspace','Delete','Insert','Home','End',
         'PageUp','PageDown','PrintScreen','←','→','↑','↓'] +
        [f'F{i}' for i in range(1,13)] + list('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') +
        ['`','-','=','[',']','\\',';',"'",',','.','/'])
MODIFIERS = ('Ctrl','Alt','Shift','Super')
DEFAULT_SHORTCUTS = {'version':1,'terminal_mode':False,'slots':[
    {'label':'Custom 1','key':'','modifiers':[]},
    {'label':'Custom 2','key':'','modifiers':[]},
]}

# Commands are displayed and copied literally. A click never runs them.
RECIPES = [
    ('System','System and kernel','uname -a',''),
    ('System','OS version','cat /etc/os-release',''),
    ('System','Host details','hostnamectl',''),
    ('System','Uptime and load','uptime',''),
    ('System','Memory use','free -h',''),
    ('System','CPU details','lscpu',''),
    ('System','Running processes','ps aux',''),
    ('System','Find a process','pgrep -af PROCESS','Replace PROCESS.'),
    ('System','USB devices','lsusb','Requires usbutils.'),
    ('System','PCI devices and drivers','lspci -k','Requires pciutils.'),
    ('Files','Current folder','pwd',''),
    ('Files','List files','ls -lah',''),
    ('Files','Find a filename',"find . -iname '*NAME*'",'Replace NAME. Searches below the current folder.'),
    ('Files','Search file contents',"rg -n 'TEXT' .",'Replace TEXT. Requires ripgrep.'),
    ('Files','Read a file','less FILE','Replace FILE.'),
    ('Files','Last 100 lines','tail -n 100 FILE','Replace FILE.'),
    ('Files','Follow a log','tail -f FILE','Replace FILE. Ctrl+C stops following.'),
    ('Files','Compare two files','diff -u FILE1 FILE2','Replace FILE1 and FILE2.'),
    ('Files','SHA-256 checksum','sha256sum FILE','Replace FILE.'),
    ('Disks','Filesystem free space','df -hT',''),
    ('Disks','Block devices and filesystems','lsblk -f',''),
    ('Disks','Mounted filesystems','findmnt',''),
    ('Disks','Size of a folder','du -sh FOLDER','Replace FOLDER.'),
    ('Network','IP addresses','ip -br address',''),
    ('Network','Routing table','ip route',''),
    ('Network','Listening ports','ss -tuln',''),
    ('Network','DNS status','resolvectl status','Requires systemd-resolved.'),
    ('Network','Ping a host','ping -c 4 HOST','Replace HOST.'),
    ('Network','NetworkManager connections','nmcli connection show','Requires NetworkManager.'),
    ('Network','NetworkManager devices','nmcli device status','Requires NetworkManager.'),
    ('Packages','Installed packages','pacman -Q',''),
    ('Packages','Explicitly installed packages','pacman -Qe',''),
    ('Packages','Foreign or AUR packages','pacman -Qm',''),
    ('Packages','Package information','pacman -Qi PACKAGE','Replace PACKAGE.'),
    ('Packages','Files in a package','pacman -Ql PACKAGE','Replace PACKAGE.'),
    ('Packages','Package owning a file','pacman -Qo /PATH/TO/FILE','Replace /PATH/TO/FILE.'),
    ('Packages','Search configured repositories','pacman -Ss SEARCH','Replace SEARCH. Uses the existing sync databases.'),
    ('Packages','List orphaned dependencies','pacman -Qdt','Lists only; does not remove packages.'),
    ('Packages','Full system upgrade','sudo pacman -Syu','Changes system packages; requires sudo. Review before running.'),
    ('Services','Failed system services','systemctl --failed',''),
    ('Services','Running services','systemctl list-units --type=service --state=running',''),
    ('Services','Service status','systemctl status SERVICE','Replace SERVICE.'),
    ('Services','Failed user services','systemctl --user --failed',''),
    ('Services','Scheduled timers','systemctl list-timers --all',''),
    ('Logs','Warnings from this boot','journalctl -b -p warning --no-pager','Some entries may require extra privileges.'),
    ('Logs','Service logs this boot','journalctl -b -u SERVICE --no-pager','Replace SERVICE.'),
    ('Logs','Previous boot logs','journalctl -b -1 --no-pager','Requires retained logs.'),
    ('SSH','Connect over SSH','ssh USER@HOST','Replace USER and HOST.'),
    ('SSH','Copy a file to a server','scp LOCAL_FILE USER@HOST:DESTINATION','Replace all uppercase placeholders. Writes to the destination.'),
    ('SSH','Copy a file from a server','scp USER@HOST:REMOTE_FILE LOCAL_DESTINATION','Replace all uppercase placeholders. Writes to the destination.'),
    ('Git','Working tree status','git status','Run inside a repository.'),
    ('Git','Uncommitted changes','git diff','Run inside a repository.'),
    ('Git','Recent commits','git log --oneline -20','Run inside a repository.'),
    ('Vboard','Find Vboard processes',"pgrep -af '[vV][bB]oard'",''),
    ('Vboard','Installed Vboard package','pacman -Qi vboard',''),
    ('Vboard','Vboard package files','pacman -Ql vboard',''),
    ('Fish','Fish version','fish --version',''),
    ('Fish','Find a command','type -a COMMAND','Replace COMMAND.'),
    ('Fish','List functions','functions --names','Fish shell.'),
    ('Fish','Show search path','printf "%s\\n" $PATH','Fish shell.'),
]
DEFAULT_COMMANDS = {'version':1,'entries':[
    {'category':c,'label':label,'command':command,'note':note} for c,label,command,note in RECIPES
]}


class ConfigError(Exception):
    pass


def single_line(value, limit, allow_empty=False):
    return (isinstance(value,str) and len(value)<=limit and (allow_empty or bool(value.strip()))
            and not any(ord(c)<32 or ord(c)==127 for c in value))


def validate_shortcuts(value):
    if not isinstance(value,dict) or value.get('version')!=1 or not isinstance(value.get('terminal_mode'),bool):
        raise ConfigError('Invalid shortcut settings.')
    slots=value.get('slots')
    if not isinstance(slots,list) or len(slots)!=2:
        raise ConfigError('There must be exactly two custom buttons.')
    for slot in slots:
        if not isinstance(slot,dict) or not single_line(slot.get('label'),16):
            raise ConfigError('Use a button name of 1 to 16 characters.')
        if slot.get('key') not in ['']+KEYS:
            raise ConfigError('Choose a supported key.')
        mods=slot.get('modifiers')
        if not isinstance(mods,list) or any(m not in MODIFIERS for m in mods) or len(set(mods))!=len(mods):
            raise ConfigError('Invalid modifier selection.')


def validate_commands(value):
    if not isinstance(value,dict) or value.get('version')!=1 or not isinstance(value.get('entries'),list) or len(value['entries'])>1000:
        raise ConfigError('Invalid command collection (maximum 1000 saved entries).')
    for entry in value['entries']:
        if not isinstance(entry,dict): raise ConfigError('Invalid command entry.')
        for field,limit,empty in [('category',40,False),('label',80,False),('command',8192,False),('note',500,True)]:
            if not single_line(entry.get(field),limit,empty):
                raise ConfigError('Use single-line names and commands. Newlines and control characters are not accepted.')


class ConfigFile:
    def __init__(self,name,default,validate,directory=None):
        self.directory=Path(directory) if directory is not None else CONFIG_DIR
        self.path=self.directory/name
        self.default=default; self.validate=validate; self.revision=None

    def read(self):
        try:
            fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError:
            self.revision=None
            return json.loads(json.dumps(self.default))
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid():
                raise ConfigError('Settings must be regular files owned by you.')
            with os.fdopen(fd,'rb',closefd=False) as stream: raw=stream.read(2_000_001)
            if len(raw)>2_000_000: raise ConfigError('Settings file is too large.')
        finally: os.close(fd)
        try: value=json.loads(raw)
        except (ValueError,UnicodeError): raise ConfigError('Settings are not valid JSON; the existing file was left alone.') from None
        self.validate(value); self.revision=hashlib.sha256(raw).digest()
        return value

    def save(self,value):
        self.validate(value)
        revision=self.revision
        self.read()
        if self.revision!=revision:
            raise ConfigError('Settings changed in another window. Close and reopen this editor before saving.')
        self.directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        st=self.directory.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid():
            raise ConfigError('Settings directory must be a real directory owned by you.')
        raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
        if len(raw)>2_000_000: raise ConfigError('Settings file is too large.')
        fd,temp=tempfile.mkstemp(prefix='.settings-',dir=self.directory)
        try:
            with os.fdopen(fd,'wb') as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            os.replace(temp,self.path)
            self.revision=hashlib.sha256(raw).digest()
        finally:
            if os.path.exists(temp): os.unlink(temp)


def shortcut_file(directory=None):
    return ConfigFile('shortcuts.json',DEFAULT_SHORTCUTS,validate_shortcuts,directory)


def command_file(directory=None):
    return ConfigFile('commands.json',DEFAULT_COMMANDS,validate_commands,directory)


def chord_text(slot):
    return '+'.join(slot['modifiers']+[slot['key']]) if slot['key'] else 'Not configured — click to set'


def discover_commands(path_value=None, include_fish=True):
    found={}
    for directory in (path_value if path_value is not None else os.environ.get('PATH','')).split(os.pathsep):
        if not directory: continue
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if single_line(entry.name,255) and entry.is_file() and os.access(entry.path,os.X_OK):
                        found.setdefault(entry.name,entry.path)
        except OSError: continue
    if include_fish:
        fish=shutil.which('fish')
        if fish:
            try:
                result=subprocess.run([fish,'--no-config','-c','builtin --names'],capture_output=True,text=True,timeout=4,check=False)
                if result.returncode==0:
                    for name in result.stdout.splitlines():
                        if single_line(name,255): found.setdefault(name,'Fish builtin')
            except (OSError,subprocess.TimeoutExpired): pass
    return [{'category':'Installed','label':name,'command':shlex.quote(name),'note':found[name]}
            for name in sorted(found,key=str.casefold)]
