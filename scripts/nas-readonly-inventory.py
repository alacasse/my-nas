#!/usr/bin/python3 -I
"""Fixed, filtered inventory. Installed by root; accepts no arguments or input."""

import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

INSTALL_DIR = Path('/usr/local/libexec/nas-readonly-inventory')
SAFE_ENV = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C',
            'HOME': '/nonexistent', 'DOCKER_CONFIG': '/nonexistent'}
DOCKER = ['/usr/bin/docker', '--host=unix:///var/run/docker.sock']
# Deliberately exclude Env, Args, Cmd, labels, healthcheck commands and errors.
INSPECT_FORMAT = '{' + ','.join(
    json.dumps(key) + ':{{json ' + field + '}}'
    for key, field in [
        ('name', '.Name'), ('image_ref', '.Config.Image'), ('image_id', '.Image'),
        ('state', '.State.Status'), ('restart', '.HostConfig.RestartPolicy'),
        ('network_mode', '.HostConfig.NetworkMode'),
        ('ports', '.HostConfig.PortBindings'), ('mounts', '.Mounts'),
        ('privileged', '.HostConfig.Privileged'), ('user', '.Config.User'),
        ('readonly_rootfs', '.HostConfig.ReadonlyRootfs'),
    ]) + '}'


def command(argv):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, timeout=20,
                            cwd='/', env=SAFE_ENV, check=True)
    return result.stdout


def fields(node, names):
    return {name: node.findtext(name, default='') for name in names}


def omv_inventory(root):
    mounts = {n.findtext('uuid'): n.findtext('dir')
              for n in root.findall('system/fstab/mntent')}
    shares = {}
    for node in root.findall('system/shares/sharedfolder'):
        row = fields(node, ['name', 'reldirpath'])
        row['mountpoint'] = mounts.get(node.findtext('mntentref'))
        shares[node.findtext('uuid')] = row
    result = {'shared_folders': list(shares.values()), 'services': {}}
    service_fields = {'smb': ['enable', 'workgroup', 'minprotocol'],
                      'nfs': ['enable', 'versions'], 'ssh': ['enable', 'port']}
    share_fields = {'smb': ['enable', 'guest', 'readonly', 'browseable',
                            'inheritacls', 'inheritpermissions'],
                    'nfs': ['client', 'options']}
    for service, names in service_fields.items():
        node = root.find('services/' + service)
        if node is None:
            continue
        item = fields(node, names)
        item['shares'] = []
        for share in node.findall('shares/share'):
            row = fields(share, share_fields.get(service, []))
            row['shared_folder'] = shares.get(share.findtext('sharedfolderref'))
            item['shares'].append(row)
        result['services'][service] = item
    # Schedule metadata only: no commands, descriptions, mail or credentials.
    jobs = root.findall('.//crontab/job')
    result['cron_jobs'] = [fields(n, ['enable', 'username', 'minute', 'hour',
                                      'dayofmonth', 'month', 'dayofweek']) for n in jobs]
    return result


def docker_inventory():
    ids = command(DOCKER + ['ps', '-aq', '--no-trunc']).splitlines()
    rows = []
    for container_id in ids[:100]:
        if not re.fullmatch(r'[a-f0-9]{64}', container_id):
            raise ValueError('Unexpected container ID')
        row = json.loads(command(DOCKER + ['container', 'inspect', '--format',
                                         INSPECT_FORMAT, container_id]))
        row['mounts'] = [{key: mount.get(key) for key in
                          ['Type', 'Source', 'Destination', 'RW']}
                         for mount in row.get('mounts', [])]
        rows.append(row)
    return {'containers': rows, 'truncated': len(ids) > 100}


def main():
    if len(sys.argv) != 1 or os.geteuid() != 0:
        raise SystemExit('Run the installed collector as root, without arguments.')
    expiry = int((INSTALL_DIR / 'expires').read_text().strip())
    if time.time() >= expiry:
        raise SystemExit('Inventory access expired; root must reinstall or remove it.')
    result = {'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    for name, collect in [
        ('omv', lambda: omv_inventory(ET.parse('/etc/openmediavault/config.xml').getroot())),
        ('docker', docker_inventory),
    ]:
        try:
            result[name] = collect()
        except Exception as error:
            # Exception strings may contain source data; emit type only.
            result[name] = {'error_type': type(error).__name__}
    result['backup_verification_marker_exists'] = Path(
        '/mnt/backup-inspection/nas-files-2026-10-07/VERIFIED.txt').is_file()
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
