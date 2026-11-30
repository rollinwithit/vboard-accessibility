"""Distribution-specific copy recipes. No selected command is ever executed."""
import copy
from accessibility_model import ConfigFile,ConfigError,DEFAULT_COMMANDS,command_file,validate_commands

PROFILES=(
    ('arch','Arch / CachyOS'),
    ('ubuntu','Ubuntu / Linux Mint'),
    ('debian','Debian'),
    ('fedora','Fedora'),
    ('rhel','RHEL / Rocky / AlmaLinux'),
    ('leap','openSUSE Leap'),
    ('tumbleweed','openSUSE Tumbleweed'),
    ('alpine','Alpine Linux'),
)
PROFILE_NAMES=dict(PROFILES)
CHANGE='Changes packages on the target machine. Review before running.'


def recipe(category,label,command,note=''):
    return {'category':category,'label':label,'command':command,'note':note}


APT=[
    ('Installed packages','apt list --installed',''),
    ('Manually installed packages','apt-mark showmanual',''),
    ('Package information','apt show PACKAGE','Replace PACKAGE.'),
    ('Files in an installed package','dpkg-query -L PACKAGE','Replace PACKAGE.'),
    ('Package owning a file','dpkg-query -S /PATH/TO/FILE','Replace /PATH/TO/FILE.'),
    ('Search package repositories','apt search SEARCH','Replace SEARCH. Uses the local package indexes.'),
    ('Available package updates','apt list --upgradable','Uses the local package indexes.'),
    ('Refresh package indexes','sudo apt update','Refreshes package indexes; does not install package updates.'),
    ('Upgrade installed packages','sudo apt upgrade','Run the refresh command first. '+CHANGE+' This is not a release upgrade.'),
    ('Install a package','sudo apt install PACKAGE','Replace PACKAGE. Refresh indexes first. '+CHANGE),
    ('Remove a package','sudo apt remove PACKAGE','Replace PACKAGE. Review dependent packages before accepting removal.'),
]
RPM=[
    ('Installed packages','rpm -qa',''),
    ('Installed package information','rpm -qi PACKAGE','Replace PACKAGE.'),
    ('Files in an installed package','rpm -ql PACKAGE','Replace PACKAGE.'),
    ('Package owning a file','rpm -qf /PATH/TO/FILE','Replace /PATH/TO/FILE.'),
]
DNF=RPM+[
    ('Package repository information','dnf info PACKAGE','Replace PACKAGE. May refresh repository metadata.'),
    ('Search package repositories','dnf search SEARCH','Replace SEARCH. May refresh repository metadata.'),
    ('Find a package providing a file',"dnf provides '*/FILENAME'",'Replace FILENAME. May refresh repository metadata.'),
    ('Refresh package metadata','sudo dnf makecache','Refreshes package metadata; does not install updates.'),
    ('Upgrade installed packages','sudo dnf upgrade --refresh',CHANGE+' This is not a release upgrade.'),
    ('Install a package','sudo dnf install PACKAGE','Replace PACKAGE. '+CHANGE),
    ('Remove a package','sudo dnf remove PACKAGE','Replace PACKAGE. Review dependent packages before accepting removal.'),
]
ZYPPER=RPM+[
    ('Package repository information','zypper info PACKAGE','Replace PACKAGE. May refresh repository metadata.'),
    ('Search package repositories','zypper search SEARCH','Replace SEARCH.'),
    ('Enabled and disabled repositories','zypper repos',''),
    ('Refresh repository metadata','sudo zypper refresh','Refreshes metadata; does not install updates.'),
    ('Install a package','sudo zypper install PACKAGE','Replace PACKAGE. '+CHANGE),
    ('Remove a package','sudo zypper remove PACKAGE','Replace PACKAGE. Review dependent packages before accepting removal.'),
]
APK=[
    ('Installed packages','apk info',''),
    ('Explicitly requested packages','cat /etc/apk/world','May contain version constraints and repository tags.'),
    ('Package information','apk info PACKAGE','Replace PACKAGE.'),
    ('Files in an installed package','apk info -L PACKAGE','Replace PACKAGE.'),
    ('Package owning a file','apk info --who-owns /PATH/TO/FILE','Replace /PATH/TO/FILE.'),
    ('Search package repositories','apk search SEARCH','Replace SEARCH.'),
    ('Configured repositories','cat /etc/apk/repositories',''),
    ('Refresh package indexes','apk update','Run as root, or prefix with doas/sudo if configured. Does not install updates.'),
    ('Upgrade installed packages','apk upgrade','Run the refresh command first. Run as root or use your configured privilege tool. '+CHANGE),
    ('Install a package','apk add PACKAGE','Replace PACKAGE. Run as root or use your configured privilege tool. '+CHANGE),
    ('Remove a package','apk del PACKAGE','Replace PACKAGE. Run as root or use your configured privilege tool. Review removals.'),
]


def starter_entries(profile):
    if profile=='arch': return copy.deepcopy(DEFAULT_COMMANDS['entries'])
    entries=[copy.deepcopy(entry) for entry in DEFAULT_COMMANDS['entries'] if entry['category'] not in ('Packages','Vboard')]
    for entry in entries:
        if entry['category']=='Fish': entry['note']=(entry['note']+' Requires Fish on the target machine.').strip()
    if profile in ('ubuntu','debian'): packages=APT
    elif profile in ('fedora','rhel'): packages=DNF
    elif profile in ('leap','tumbleweed'):
        packages=ZYPPER+[
            ('Update installed packages','sudo zypper update',CHANGE+' For Leap within its current release.')
            if profile=='leap' else
            ('Upgrade Tumbleweed snapshot','sudo zypper dup',CHANGE+' Tumbleweed uses dist-upgrade for snapshot updates.')
        ]
    elif profile=='alpine':
        packages=APK
        entries=[entry for entry in entries if entry['category'] not in ('Services','Logs') and
                 entry['command'] not in ('hostnamectl','resolvectl status')]
        replacements={
            'ps aux':('ps','BusyBox process listing.'),
            "find . -iname '*NAME*'":("find . -name '*NAME*'",'Replace NAME. Case-sensitive name match.'),
            'lsblk -f':('lsblk -f','Requires lsblk from util-linux.'),
            'findmnt':('findmnt','Requires findmnt from util-linux.'),
            'lscpu':('lscpu','Requires lscpu from util-linux.'),
            'pgrep -af PROCESS':('pgrep -af PROCESS','Replace PROCESS. Requires a compatible pgrep, such as procps-ng.'),
            'ip -br address':('ip address','Requires an ip implementation; iproute2 provides the full tool.'),
            'ss -tuln':('ss -tuln','Requires ss from iproute2.'),
        }
        for entry in entries:
            if entry['command'] in replacements:
                entry['command'],entry['note']=replacements[entry['command']]
        entries += [
            recipe('System','Hostname','hostname'),
            recipe('Services','Service status summary','rc-status','OpenRC.'),
            recipe('Services','All runlevel status','rc-status --all','OpenRC.'),
            recipe('Services','Service status','rc-service SERVICE status','Replace SERVICE. OpenRC.'),
            recipe('Services','Services enabled at boot','rc-update show','OpenRC.'),
            recipe('Logs','Read system log','tail -n 100 /var/log/messages','Requires syslog configured to write this file; permissions may be needed.'),
        ]
    else: raise ConfigError('Unknown distribution profile.')
    entries += [recipe('Packages',*values) for values in packages]
    return entries


def defaults(legacy_entries):
    profiles={key:starter_entries(key) for key,_label in PROFILES}
    # Preserve every previous edit/deletion/addition under the original distro.
    profiles['arch']=copy.deepcopy(legacy_entries)
    return {'version':1,'selected_profile':'arch','profiles':profiles}


def validate_profiles(value):
    if not isinstance(value,dict) or value.get('version')!=1:
        raise ConfigError('Invalid distribution command settings.')
    selected=value.get('selected_profile')
    if not isinstance(selected,str) or selected not in PROFILE_NAMES:
        raise ConfigError('Choose a supported distribution.')
    profiles=value.get('profiles')
    if not isinstance(profiles,dict) or set(profiles)!=set(PROFILE_NAMES):
        raise ConfigError('The saved distribution profiles are incomplete.')
    for entries in profiles.values(): validate_commands({'version':1,'entries':entries})


class ProfileConfigFile(ConfigFile):
    def save(self,value):
        previous=self.revision
        try: super().save(value)
        except Exception:
            self.revision=previous
            raise


def profile_file(directory=None):
    file=ProfileConfigFile('command-profiles.json',None,validate_profiles,directory)
    if not file.path.exists() and not file.path.is_symlink():
        file.default=defaults(command_file(directory).read()['entries'])
    return file
