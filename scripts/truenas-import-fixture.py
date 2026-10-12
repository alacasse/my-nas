#!/usr/bin/env python3
"""Create/export the synthetic import pool INSIDE the isolated TrueNAS VM only.

Default is read-only preflight. --create writes only the four guarded blank
import-trial disks; never use this script as a production migration procedure.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

POOL = "nas"
ROOT = Path("/mnt/import-fixture/nas")
REPORT = Path("/mnt/trial/import-fixture-source.json")
PROPERTIES = "mountpoint,acltype,aclmode,aclinherit,xattr,primarycache,secondarycache,recordsize,compression,atime,sharenfs,sharesmb"


def run(args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE, timeout=120).strip()


def call(method, *args):
    value = run(["midclt", "call", method, *map(json.dumps, args)])
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def metadata(root):
    result = {}
    for path in [root, *sorted(root.rglob("*"))]:
        info = path.lstat()
        require(not path.is_symlink(), "Unexpected symlink in fixture")
        record = {"uid": info.st_uid, "gid": info.st_gid,
                  "mode": oct(stat.S_IMODE(info.st_mode)),
                  "acl": run(["getfacl", "-cpn", str(path)])}
        if path.is_file():
            record["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        record["xattrs"] = {name: hashlib.sha256(os.getxattr(path, name)).hexdigest()
                            for name in os.listxattr(path)}
        result[str(path.relative_to(root))] = record
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args()
    require(call("system.version") == "TrueNAS-25.10.7", "Wrong guest version")
    pools = call("pool.query", [], {"select": ["name", "status"]})
    require(pools == [{"name": "trial", "status": "ONLINE"}], "Unexpected managed pools")
    require(set(run(["zpool", "list", "-H", "-o", "name"]).splitlines()) == {"boot-pool", "trial"},
            "Unexpected imported pools")
    require(not REPORT.exists() and not REPORT.is_symlink(), "Fixture report already exists")
    require(not ROOT.exists() and not ROOT.is_symlink(), "Fixture mount path already exists")
    for tool in ["zpool", "zfs", "wipefs", "getfacl"]:
        require(shutil.which(tool), f"Missing guest tool: {tool}")
    profile = Path("/usr/share/zfs/compatibility.d/openzfs-2.0-linux")
    require(profile.is_file(), "Missing compatibility profile")
    disks = call("disk.query", [], {"select": ["name", "serial", "size"]})
    expected = {"trial-disk-0": 32 * 1024**3,
                **{f"trial-disk-{n}": 16 * 1024**3 for n in range(1, 5)},
                **{f"import-trial-{n}": 4 * 1024**3 for n in range(1, 5)}}
    require(len(disks) == 9 and {d["serial"]: int(d["size"]) for d in disks} == expected,
            "Disk identities/sizes do not match the isolated fixture")
    devices = []
    for number in range(1, 5):
        serial = f"import-trial-{number}"
        disk = next(d for d in disks if d["serial"] == serial)
        device = Path(f"/dev/disk/by-id/virtio-{serial}")
        require(device.resolve() == Path("/dev") / disk["name"], "Wrong device mapping")
        require(stat.S_ISBLK(device.stat().st_mode), "Expected guest block device")
        require(not list(Path("/sys/class/block").glob(disk["name"] + "[0-9]*")), "Disk has partitions")
        require(run(["wipefs", "--no-act", "--noheadings", "--output", "TYPE", str(device)]) == "",
                "Disk is not blank")
        devices.append(str(device))
    create = ["zpool", "create", "-R", "/mnt/import-fixture", "-o", "cachefile=none",
              "-o", "compatibility=openzfs-2.0-linux", "-o", "ashift=12",
              "-O", "acltype=posixacl", "-O", "xattr=sa", "-O", "primarycache=metadata",
              "-O", "secondarycache=all", "-O", "recordsize=1M", "-O", "compression=off",
              "-O", "atime=off", POOL, "raidz1", *devices]
    print(json.dumps({"preflight": "passed", "create_argv": create}), flush=True)
    if not args.create:
        return
    run(create)  # No -f: signatures or another pool must never be overridden.
    require(ROOT.is_dir(), "Unexpected fixture mountpoint")
    directories = {".": (0, 0, 0o755), "media": (0, 100, 0o2777),
                   "media/movies": (0, 100, 0o2777), "media/tv": (1001, 100, 0o2775),
                   "media/music": (1002, 100, 0o2775), "config": (100, 100, 0o2777)}
    for name, (uid, gid, mode) in directories.items():
        path = ROOT / name
        if name != ".":
            path.mkdir()
        os.chown(path, uid, gid)
        path.chmod(mode)
    files = {"media/movies/film-fictif.txt": (1001, 0o664),
             "media/tv/episode-fictif.txt": (1001, 0o664),
             "media/music/piste-fictive.txt": (1002, 0o644),
             "media/prive-drew-fictif.txt": (1001, 0o600),
             "config/README-fictif.txt": (100, 0o664)}
    for name, (uid, mode) in files.items():
        path = ROOT / name
        with path.open("x") as output:
            output.write(f"FICTIF - essai import ZFS 2026-10-12 - {name}\n")
        os.chown(path, uid, 100)
        path.chmod(mode)
    os.setxattr(ROOT / "media/movies/film-fictif.txt", "user.import-trial", b"synthetic-only")
    report = {"fixture_only": True, "creation_argv": create,
              "compatibility_profile": profile.read_text(), "zfs_version": run(["zfs", "version"]),
              "guid": run(["zpool", "get", "-H", "-o", "value", "guid", POOL]),
              "properties": run(["zfs", "get", "-Hp", "-o", "property,value,source", PROPERTIES, POOL]),
              "features": run(["zpool", "get", "-H", "-o", "property,value", "all", POOL]),
              "files": metadata(ROOT)}
    with REPORT.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    run(["zpool", "export", POOL])
    require(not call("pool.query", [["name", "=", POOL]]), "Fixture unexpectedly registered")
    print(json.dumps({"exported": POOL, "guid": report["guid"], "entries": len(report["files"])}))


if __name__ == "__main__":
    main()
