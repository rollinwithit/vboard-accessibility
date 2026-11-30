import json
from pathlib import Path

paths = {}
def add(path, words):
    paths[path] = words.split()

for root in ('pacman', 'paru', 'yay'):
    add(root, '-Syu -Ss -Si -S -Qi -Qs -Q -Ql -Qo -Qm -Qe -Qdt -Qu -Sl -F -Fy -R -Rs -U --help --version')
add('apt', 'install update upgrade search show list remove full-upgrade autoremove policy edit-sources --help --version')
add('apt list', '--installed --upgradable --all-versions')
add('apt-get', 'install update upgrade remove dist-upgrade autoremove download source build-dep check clean autoclean --help --version')
add('apt-cache', 'search show policy depends rdepends pkgnames showpkg stats --help')
add('apt-mark', 'showmanual showauto showhold manual auto hold unhold --help')
add('apt-file', 'search list update show --help')
add('dpkg', '-l -s -L -S -i -r --configure --audit --help --version')
add('dpkg-query', '-W -L -S -s --help --version')
for root in ('dnf', 'yum', 'dnf5'):
    add(root, 'install search info upgrade remove list makecache repolist repoquery provides reinstall check clean history --help --version')
    add(root+' list', 'installed available upgrades')
    add(root+' clean', 'metadata packages all')
    add(root+' history', 'list info')
    add(root+' upgrade', '--refresh')
    add(root+' repoquery', '--installed --available --whatrequires --whatprovides')
# YUM's global refresh spelling differs; do not offer a DNF-only flag there.
paths.pop('yum upgrade')
add('dnf repolist', '--all --enabled --disabled')
add('dnf5', 'install search info upgrade remove list makecache repo repoquery provides reinstall check clean history --help --version')
add('dnf5 repo', 'list info')
add('dnf5 repo list', '--all --enabled --disabled')
add('rpm', '-qa -qi -ql -qf -q -V --help --version')
add('zypper', 'install search info refresh update dup remove repos addrepo modifyrepo removerepo list-updates patches packages verify --help --version')
add('zypper repos', '--uri --priority --details')
add('zypper search', '--installed-only --uninstalled-only --details --match-exact')
add('zypper addrepo', '--refresh')
add('zypper modifyrepo', '--enable --disable --refresh')
add('apk', 'add search info update upgrade del list policy cache fix fetch stats --help --version')
add('apk info', '-L --who-owns -a -e')
add('apk search', '-x -v')
add('apk list', '--installed --available --upgradable')
add('flatpak', 'install search update list info uninstall remotes remote-add remote-ls remote-info remote-modify remote-delete run history repair --help --version')
add('flatpak list', '--app --runtime --user --system')
add('flatpak remotes', '--show-details --user --system')
add('flatpak remote-add', '--if-not-exists --user --system')
add('flatpak update', '--app --runtime --user --system')
add('snap', 'find info list install refresh remove changes connections services version help')
add('snap refresh', '--list --time')
add('git', 'status pull push clone add commit diff log fetch branch switch checkout remote restore show tag init --help --version')
add('git remote', '-v add show get-url set-url rename remove')
add('git branch', '--all --show-current')
add('git log', '--oneline --graph --all')
add('git diff', '--stat --staged')
add('git status', '--short --branch')
add('systemctl', 'status start stop restart reload enable disable list-units list-unit-files is-active is-enabled --failed --user daemon-reload --help --version')
add('systemctl --user', 'status start stop restart enable disable list-units list-unit-files --failed daemon-reload')
add('systemctl enable', '--now')
add('journalctl', '-b -u -f -e -p --user --list-boots --disk-usage --help --version')
add('journalctl -b', '-u -e -p --no-pager')
add('ip', 'address link route neigh rule -brief -4 -6 help')
for sub in ('address', 'link', 'route', 'neigh', 'rule'):
    add('ip '+sub, 'show')
add('ip -brief', 'address link')
add('nmcli', 'device connection general networking radio --help --version')
add('nmcli device', 'status show wifi')
add('nmcli device wifi', 'list connect rescan')
add('nmcli connection', 'show up down modify add delete')
add('nmcli general', 'status hostname permissions')
for root in ('docker', 'podman'):
    add(root, 'ps images logs exec inspect pull run stop start restart info version container image network volume compose --help')
    add(root+' ps', '--all --size')
    add(root+' logs', '--follow --tail --timestamps')
    add(root+' container', 'ls inspect logs start stop restart')
    add(root+' image', 'ls inspect pull history')
    add(root+' network', 'ls inspect create')
    add(root+' volume', 'ls inspect create')
    add(root+' compose', 'ps logs up down pull restart config')
    add(root+' compose up', '-d --build')
    add(root+' compose logs', '--follow --tail')

names = ['sudo', 'doas'] + list(dict.fromkeys(p.split()[0] for p in paths))
# These names complete as vocabulary but do not override English next-word
# prediction: many are ordinary English words (e.g. find, cat, sort, head).
names += '''ls cd pwd cat less more head tail find locate grep rg sed awk sort uniq cut tr wc tee xargs
cp mv rm mkdir rmdir touch ln readlink realpath stat file du df lsblk blkid mount umount
lsusb lspci lscpu uname hostname hostnamectl timedatectl date uptime free top htop btop ps pgrep pidof kill killall
ss ping traceroute tracepath mtr dig nslookup resolvectl curl wget ssh scp sftp rsync ssh-keygen ssh-add
tar gzip gunzip zip unzip xz unxz zstd unzstd sha256sum sha512sum md5sum
bash fish zsh sh python python3 pip pip3 pipx node npm npx make cmake meson ninja gcc clang cc c++ rustc cargo go
man tldr which whereis whoami id groups passwd chmod chown chgrp getent env printenv export set echo printf test
history jobs fg bg type command builtin source alias functions help true false sleep watch timeout
nano vim nvim vi emacs code micro crontab at loginctl dmesg lsmod modinfo modprobe sysctl
snapper timeshift btrfs zpool zfs virsh virt-manager qemu-img qm pct pvesm pveversion lxc incus kubectl helm
checkupdates pactree paccache pacman-conf makepkg reflector rankmirrors aurutils
cachyos-kernel-manager cachyos-rate-mirrors chwd vboard wl-copy wl-paste xclip xsel
nix nix-env nix-channel nixos-rebuild emerge eselect equery eix eopkg xbps-install xbps-query xbps-remove
rpm-ostree ostree distrobox toolbox'''.split()
catalog = {'format':'vboard-linux-prediction-1', 'commands':list(dict.fromkeys(names)), 'continuations':paths}
target = Path(__file__).with_name('linux-command-prediction.json')
target.write_text(json.dumps(catalog, indent=2)+'\n')
print(len(catalog['commands']), 'command names;', len(paths), 'contexts;', sum(map(len, paths.values())), 'next-token choices')
