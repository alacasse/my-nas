#!/usr/bin/python3 -I
"""User-run root installer for a temporary, fixed inventory permission."""

import hashlib
import os
from pathlib import Path
import pwd
import stat
import subprocess
import sys
import time

COLLECTOR_SHA256 = 'f3e32797bcb091e7d207d26de0587e4714c8ce79a54b4329d35c662998193fe8'
INSTALL_DIR = Path('/usr/local/libexec/nas-readonly-inventory')
RULE = Path('/etc/sudoers.d/99-nas-readonly-inventory')
SAFE_ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C', 'HOME': '/root'}


def trusted_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise RuntimeError('Directory must be root-owned and not writable by others: ' + str(path))


def write_new(path, content, mode):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fchown(stream.fileno(), 0, 0)
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def check_sudoers(*args):
    subprocess.run(['/usr/sbin/visudo', *args], stdin=subprocess.DEVNULL,
                   check=True, env=SAFE_ENV, cwd='/', timeout=20)


def main():
    if len(sys.argv) != 1 or os.geteuid() != 0:
        raise SystemExit('Run this installer as root, without arguments.')
    if pwd.getpwnam('drew').pw_uid == 0:
        raise SystemExit('Unexpected account configuration.')
    source = Path(__file__).resolve().with_name('nas-readonly-inventory.py').read_bytes()
    if hashlib.sha256(source).hexdigest() != COLLECTOR_SHA256:
        raise SystemExit('Collector checksum mismatch; nothing installed.')
    compile(source, '<collector>', 'exec')
    for path in ['/', '/usr', '/usr/local', '/etc', '/etc/sudoers.d']:
        trusted_directory(Path(path))
    libexec = INSTALL_DIR.parent
    if not libexec.exists():
        libexec.mkdir(mode=0o755)
        os.chown(str(libexec), 0, 0)
    trusted_directory(libexec)
    if os.path.lexists(INSTALL_DIR) or os.path.lexists(RULE):
        raise SystemExit('Inventory access already exists; inspect/remove it before reinstalling.')
    check_sudoers('-c')
    os.umask(0o077)
    INSTALL_DIR.mkdir(mode=0o755)
    os.chown(str(INSTALL_DIR), 0, 0)
    owned = []
    try:
        for path, content, mode in [
            (INSTALL_DIR / 'collect', source, 0o755),
            (INSTALL_DIR / 'expires', str(int(time.time()) + 48 * 3600).encode() + b'\n', 0o644),
            (INSTALL_DIR / 'sudoers.candidate',
             b'drew ALL=(root) NOPASSWD: /usr/local/libexec/nas-readonly-inventory/collect ""\n', 0o440),
        ]:
            write_new(path, content, mode)
            owned.append(path)
        check_sudoers('-cf', str(INSTALL_DIR / 'sudoers.candidate'))
        # Stage beside the final rule (same filesystem), then publish a complete
        # validated file atomically without replacing any existing destination.
        staged_rule = RULE.with_name('.99-nas-readonly-inventory.staging')
        write_new(staged_rule, (INSTALL_DIR / 'sudoers.candidate').read_bytes(), 0o440)
        owned.append(staged_rule)
        os.link(str(staged_rule), str(RULE))
        owned.append(RULE)
        staged_rule.unlink()
        owned.remove(staged_rule)
        check_sudoers('-c')
        # Check effective permission noninteractively; never run the collector here.
        subprocess.run(['/usr/bin/sudo', '-n', '-l', '-U', 'drew', '-u', 'root',
                        str(INSTALL_DIR / 'collect')], check=True, env=SAFE_ENV,
                       cwd='/', stdin=subprocess.DEVNULL, timeout=20)
    except BaseException:
        for path in reversed(owned):
            path.unlink(missing_ok=True)
        INSTALL_DIR.rmdir()
        raise
    print('Installed: fixed read-only inventory for drew, valid for 48 hours.')
    print('No SSH settings, groups, services, Docker containers or ZFS properties changed.')
    print('Revoke as root: rm -- /etc/sudoers.d/99-nas-readonly-inventory')


if __name__ == '__main__':
    main()
