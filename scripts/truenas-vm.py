#!/usr/bin/env python3
"""Isolated local TrueNAS trial. Never attaches physical storage."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".local" / "truenas-vm"
ISO = RUNTIME / "TrueNAS-SCALE-25.10.7.iso"
DISKS = [(RUNTIME / "boot.qcow2", 32)] + [
    (RUNTIME / f"data-{n}.qcow2", 16) for n in range(1, 5)]
IMPORT_DISKS = [(RUNTIME / f"import-{n}.qcow2", 4) for n in range(1, 5)]
QMP = RUNTIME / "qmp.sock"
SERIAL = RUNTIME / "serial.sock"
PID = RUNTIME / "qemu.pid"


def regular(path):
    metadata = path.lstat()
    if (path.is_symlink() or not stat.S_ISREG(metadata.st_mode)
            or metadata.st_uid != os.getuid() or metadata.st_nlink != 1):
        raise RuntimeError(f"Expected regular file: {path}")


def runtime():
    for path in (ROOT / ".local", RUNTIME):
        if path.is_symlink():
            raise RuntimeError(f"Symlink forbidden: {path}")
        path.mkdir(mode=0o700, exist_ok=True)
        if not path.is_dir() or path.stat().st_uid != os.getuid():
            raise RuntimeError(f"Directory must be owned by this user: {path}")
    RUNTIME.chmod(0o700)


@contextlib.contextmanager
def locked():
    runtime()
    fd = os.open(RUNTIME / "launcher.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        regular(RUNTIME / "launcher.lock")
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def run(args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=60).stdout


def binary(name):
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Missing executable: {name}")
    return found


def verify_iso():
    regular(ISO)
    checksum = ISO.with_suffix(ISO.suffix + ".sha256")
    regular(checksum)
    expected = checksum.read_text().strip().split()[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise RuntimeError("ISO sidecar must contain a SHA-256 checksum")
    digest = hashlib.sha256()
    with ISO.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected.lower():
        raise RuntimeError("ISO checksum mismatch")


def verify_disks(qemu_img, disks=None):
    for path, size in DISKS if disks is None else disks:
        regular(path)
        info = json.loads(run([qemu_img, "info", "--output=json", str(path)]))
        if (info.get("format") != "qcow2" or info.get("virtual-size") != size * 1024**3
                or info.get("backing-filename") or info.get("full-backing-filename")
                or info.get("data-file") or info.get("encrypted")):
            raise RuntimeError(f"Unexpected image format, size or external storage: {path}")
        specific = info.get("format-specific", {}).get("data", {})
        if specific.get("data-file"):
            raise RuntimeError(f"External QCOW2 data file forbidden: {path}")


def qmp(command):
    if QMP.is_symlink():
        raise RuntimeError("QMP socket symlink forbidden")
    if QMP.exists():
        metadata = QMP.lstat()
        if not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != os.getuid():
            raise RuntimeError("Unexpected QMP socket")
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(3)
        connection.connect(str(QMP))
        with connection.makefile("rwb") as stream:
            def receive():
                line = stream.readline(65537)
                if not line or len(line) > 65536:
                    raise RuntimeError("Invalid QMP response")
                return json.loads(line)
            if "QMP" not in receive():
                raise RuntimeError("Invalid QMP greeting")
            for operation in ("qmp_capabilities", command):
                stream.write((json.dumps({"execute": operation}) + "\n").encode())
                stream.flush()
                for _ in range(32):
                    response = receive()
                    if "error" in response:
                        raise RuntimeError(f"QMP rejected {operation}")
                    if "return" in response:
                        break
                else:
                    raise RuntimeError("Too many QMP events")
            return response["return"]


def running():
    try:
        return qmp("query-status")
    except (FileNotFoundError, ConnectionRefusedError):
        return None


def stale_artifacts():
    if PID.exists() or PID.is_symlink():
        regular(PID)
        pid = int(PID.read_text().strip())
        if pid <= 1:
            raise RuntimeError("Invalid stored PID")
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            PID.unlink()
        else:
            raise RuntimeError("Stored PID is still alive; refusing launch")
    for path in (QMP, SERIAL):
        if path.is_symlink():
            raise RuntimeError(f"Socket symlink forbidden: {path}")
        if path.exists():
            metadata = path.lstat()
            if not stat.S_ISSOCK(metadata.st_mode) or metadata.st_uid != os.getuid():
                raise RuntimeError(f"Unexpected stale socket: {path}")
            path.unlink()


def prepare(import_trial=False):
    if running() is not None:
        raise RuntimeError("Stop VM before preparing images")
    if not import_trial:
        verify_iso()
    qemu_img = binary("qemu-img")
    disks = IMPORT_DISKS if import_trial else DISKS
    # Validate existing files before creating any additional images.
    verify_disks(qemu_img, [(path, size) for path, size in disks
                            if path.exists() or path.is_symlink()])
    for path, size in disks:
        if path.exists() or path.is_symlink():
            regular(path)
            continue
        # Reserve each name exclusively; qemu-img initializes our empty file.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        reserved = os.fstat(fd)
        os.close(fd)
        try:
            run([qemu_img, "create", "-f", "qcow2", str(path), f"{size}G"])
        except (OSError, subprocess.SubprocessError):
            # subprocess.run kills and reaps a timed-out child before raising.
            # Remove only our reservation, never a preexisting or replaced file.
            try:
                current = path.lstat()
            except FileNotFoundError:
                pass
            else:
                if (current.st_dev, current.st_ino) == (reserved.st_dev, reserved.st_ino):
                    path.unlink()
            raise
    verify_disks(qemu_img, disks)
    print(f"Prepared local images in {RUNTIME}")


def command(installer, import_trial=False):
    if installer and import_trial:
        raise RuntimeError("Import trial disks cannot be attached to the installer")
    args = [binary("qemu-system-x86_64"), "-name", "truenas-local-trial",
            "-enable-kvm", "-machine", "q35", "-cpu", "host", "-smp", "2", "-m", "8192",
            "-display", "none", "-vnc", "127.0.0.1:59", "-daemonize",
            "-pidfile", str(PID), "-qmp", f"unix:{QMP},server=on,wait=off",
            "-serial", f"unix:{SERIAL},server=on,wait=off",
            "-netdev", "user,id=net0,restrict=on,ipv6=off,hostfwd=tcp:127.0.0.1:18080-:80,hostfwd=tcp:127.0.0.1:18443-:443,hostfwd=tcp:127.0.0.1:18445-:445,hostfwd=tcp:127.0.0.1:16379-:16379",
            "-device", "virtio-net-pci,netdev=net0", "-boot", "order=d" if installer else "order=c"]
    disks = DISKS[:1] if installer else DISKS + (IMPORT_DISKS if import_trial else [])
    for index, (path, _) in enumerate(disks):
        serial = (f"trial-disk-{index}" if index < len(DISKS)
                  else f"import-trial-{index - len(DISKS) + 1}")
        args.extend(["-drive", f"file={path},format=qcow2,if=none,id=disk{index}",
                     "-device", f"virtio-blk-pci,drive=disk{index},serial={serial}"])
    if installer:
        args.extend(["-drive", f"file={ISO},media=cdrom,readonly=on,format=raw"])
    return args


def start(installer, dry_run, import_trial=False):
    if installer and import_trial:
        raise RuntimeError("Import trial disks cannot be attached to the installer")
    if running() is not None:
        raise RuntimeError("VM already running")
    verify_disks(binary("qemu-img"), DISKS + (IMPORT_DISKS if import_trial else []))
    if installer:
        verify_iso()
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise RuntimeError("KVM unavailable to this user")
    available = next(int(line.split()[1]) * 1024 for line in Path("/proc/meminfo").read_text().splitlines()
                     if line.startswith("MemAvailable:"))
    if available < 10 * 1024**3:
        raise RuntimeError("At least 10 GiB available RAM required")
    for path in (PID, SERIAL):
        if path.is_symlink():
            raise RuntimeError(f"Symlink forbidden: {path}")
    args = command(installer, import_trial)
    if dry_run:
        print(json.dumps(args, indent=2))
        return
    stale_artifacts()
    run(args)
    print(json.dumps(qmp("query-status")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("prepare")
    sub.add_parser("prepare-import")
    launch = sub.add_parser("start")
    launch.add_argument("--installer", action="store_true")
    launch.add_argument("--import-trial", action="store_true")
    launch.add_argument("--dry-run", action="store_true")
    sub.add_parser("status")
    sub.add_parser("stop")
    args = parser.parse_args()
    try:
        with locked():
            if args.action == "prepare":
                prepare()
            elif args.action == "prepare-import":
                prepare(import_trial=True)
            elif args.action == "start":
                start(args.installer, args.dry_run, args.import_trial)
            elif args.action == "status":
                print(json.dumps(running() or {"status": "stopped"}))
            else:
                qmp("system_powerdown")
                print("Graceful shutdown requested; use status to check completion.")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
