"""Safety contracts for the isolated VM launcher; no QEMU execution."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("truenas_vm", Path(__file__).parents[1] / "truenas-vm.py")
VM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VM)


class SafetyTests(unittest.TestCase):
    def test_failed_creation_preserves_existing_disk_and_can_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = Path(directory) / "existing.qcow2"
            new = Path(directory) / "new.qcow2"
            existing.write_bytes(b"existing-image")
            with (patch.object(VM, "DISKS", [(existing, 32), (new, 16)]),
                  patch.object(VM, "running", return_value=None),
                  patch.object(VM, "verify_iso"), patch.object(VM, "binary", return_value="qemu-img"),
                  patch.object(VM, "verify_disks"), patch.object(VM, "run") as run):
                run.side_effect = subprocess.TimeoutExpired("qemu-img", 60)
                with self.assertRaises(subprocess.TimeoutExpired):
                    VM.prepare()
                self.assertFalse(new.exists())
                self.assertEqual(existing.read_bytes(), b"existing-image")
                run.side_effect = None
                VM.prepare()
                self.assertTrue(new.exists())
                self.assertEqual(existing.read_bytes(), b"existing-image")
                self.assertEqual(run.call_count, 2)

    def test_failed_creation_preserves_replaced_reservation(self):
        with tempfile.TemporaryDirectory() as directory:
            new = Path(directory) / "new.qcow2"
            replacement = Path(directory) / "replacement"
            replacement.write_bytes(b"replacement")
            def replace_and_fail(_):
                replacement.replace(new)
                raise subprocess.CalledProcessError(1, "qemu-img")
            with (patch.object(VM, "DISKS", [(new, 16)]),
                  patch.object(VM, "running", return_value=None),
                  patch.object(VM, "verify_iso"), patch.object(VM, "binary", return_value="qemu-img"),
                  patch.object(VM, "run", side_effect=replace_and_fail)):
                with self.assertRaises(subprocess.CalledProcessError):
                    VM.prepare()
            self.assertEqual(new.read_bytes(), b"replacement")

    def test_installer_only_attaches_boot_disk(self):
        with patch.object(VM, "binary", return_value="qemu"):
            args = VM.command(True)
        drives = [args[i + 1] for i, arg in enumerate(args) if arg == "-drive"]
        self.assertEqual(len(drives), 2)
        self.assertIn("boot.qcow2", drives[0])
        self.assertIn("media=cdrom,readonly=on", drives[1])
        network = args[args.index("-netdev") + 1]
        self.assertIn("restrict=on,ipv6=off", network)
        self.assertIn("127.0.0.1:18080-:80", network)
        self.assertNotIn("/dev/", " ".join(args))

    def test_normal_boot_has_five_unique_serials_no_iso(self):
        with patch.object(VM, "binary", return_value="qemu"):
            args = VM.command(False)
        self.assertEqual(args.count("-drive"), 5)
        devices = [args[i + 1] for i, arg in enumerate(args) if arg == "-device"]
        serials = [value.split("serial=")[1] for value in devices if "serial=" in value]
        self.assertEqual(len(set(serials)), 5)
        self.assertNotIn(str(VM.ISO), " ".join(args))

    def test_import_boot_has_nine_disks_and_unique_serials(self):
        with patch.object(VM, "binary", return_value="qemu"):
            args = VM.command(False, import_trial=True)
        self.assertEqual(args.count("-drive"), 9)
        devices = [args[i + 1] for i, arg in enumerate(args) if arg == "-device"]
        serials = [value.split("serial=")[1] for value in devices if "serial=" in value]
        self.assertEqual(len(set(serials)), 9)
        self.assertEqual(serials[5:], [f"import-trial-{n}" for n in range(1, 5)])
        for path, size in VM.IMPORT_DISKS:
            self.assertEqual(size, 4)
            self.assertIn(f"file={path},format=qcow2", " ".join(args))
        self.assertNotIn(str(VM.ISO), " ".join(args))

    def test_installer_rejects_import_trial_before_checks(self):
        with patch.object(VM, "running") as running:
            with self.assertRaises(RuntimeError):
                VM.start(True, True, import_trial=True)
            running.assert_not_called()
        with self.assertRaises(RuntimeError):
            VM.command(True, import_trial=True)

    def test_prepare_import_preserves_existing_and_creates_four_gib(self):
        with tempfile.TemporaryDirectory() as directory:
            disks = [(Path(directory) / f"import-{n}.qcow2", 4) for n in range(1, 5)]
            disks[0][0].write_bytes(b"existing-pool-data")
            def image_operation(args):
                if args[1] == "info":
                    return json.dumps({"format": "qcow2", "virtual-size": 4 * 1024**3})
                self.assertEqual(args[-1], "4G")
                return ""
            with (patch.object(VM, "IMPORT_DISKS", disks),
                  patch.object(VM, "running", return_value=None),
                  patch.object(VM, "binary", return_value="qemu-img"),
                  patch.object(VM, "verify_iso") as iso,
                  patch.object(VM, "run", side_effect=image_operation) as run):
                VM.prepare(import_trial=True)
                VM.prepare(import_trial=True)
                iso.assert_not_called()
            self.assertEqual(disks[0][0].read_bytes(), b"existing-pool-data")
            self.assertEqual(sum(call.args[0][1] == "create" for call in run.call_args_list), 3)
            self.assertTrue(all(path.exists() for path, _ in disks))

    def test_import_images_reject_missing_symlink_and_invalid_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "import-1.qcow2"
            with (patch.object(VM, "DISKS", []), patch.object(VM, "IMPORT_DISKS", [(disk, 4)]),
                  patch.object(VM, "running", return_value=None),
                  patch.object(VM, "binary", return_value="qemu-img")):
                with self.assertRaises(FileNotFoundError):
                    VM.start(False, True, import_trial=True)
                target = Path(directory) / "target"
                target.write_bytes(b"preserved")
                disk.symlink_to(target)
                with self.assertRaises(RuntimeError):
                    VM.prepare(import_trial=True)
                disk.unlink()
                disk.write_bytes(b"preserved")
                for extra in ({"virtual-size": 16 * 1024**3}, {"backing-filename": "/tmp/other"},
                              {"format-specific": {"data": {"data-file": "/tmp/other"}}},
                              {"encrypted": True}):
                    info = {"format": "qcow2", "virtual-size": 4 * 1024**3, **extra}
                    with self.subTest(extra=extra), patch.object(VM, "run", return_value=json.dumps(info)) as run:
                        with self.assertRaises(RuntimeError):
                            VM.prepare(import_trial=True)
                        with self.assertRaises(RuntimeError):
                            VM.start(False, True, import_trial=True)
                        self.assertTrue(all(call.args[0][1] == "info" for call in run.call_args_list))
                    self.assertEqual(disk.read_bytes(), b"preserved")

    def test_import_images_reject_wrong_owner_and_hardlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "import-1.qcow2"
            disk.write_bytes(b"preserved")
            metadata = disk.lstat()
            with (patch.object(VM, "IMPORT_DISKS", [(disk, 4)]),
                  patch.object(VM, "running", return_value=None),
                  patch.object(VM, "binary", return_value="qemu-img"),
                  patch.object(VM.os, "getuid", return_value=metadata.st_uid + 1),
                  patch.object(VM, "run") as run):
                with self.assertRaises(RuntimeError):
                    VM.prepare(import_trial=True)
                run.assert_not_called()
            (Path(directory) / "hardlink").hardlink_to(disk)
            with self.assertRaises(RuntimeError):
                VM.verify_disks("qemu-img", [(disk, 4)])
            self.assertEqual(disk.read_bytes(), b"preserved")

    def test_prepare_import_requires_stopped_vm(self):
        with patch.object(VM, "running", return_value={"status": "running"}), patch.object(VM, "run") as run:
            with self.assertRaises(RuntimeError):
                VM.prepare(import_trial=True)
            run.assert_not_called()

    def test_network_exposes_only_loopback_trial_ports(self):
        for installer in (False, True):
            with self.subTest(installer=installer), patch.object(VM, "binary", return_value="qemu"):
                args = VM.command(installer)
            self.assertEqual(args.count("-netdev"), 1)
            network = args[args.index("-netdev") + 1].split(",")
            self.assertEqual(network, [
                "user", "id=net0", "restrict=on", "ipv6=off",
                "hostfwd=tcp:127.0.0.1:18080-:80",
                "hostfwd=tcp:127.0.0.1:18443-:443",
                "hostfwd=tcp:127.0.0.1:18445-:445",
                "hostfwd=tcp:127.0.0.1:16379-:16379",
            ])

    def test_external_backing_and_wrong_size_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "disk.qcow2"
            disk.write_bytes(b"stub")
            for info in ({"format": "qcow2", "virtual-size": 32 * 1024**3, "backing-filename": "/tmp/other"},
                         {"format": "qcow2", "virtual-size": 1},
                         {"format": "qcow2", "virtual-size": 32 * 1024**3,
                          "format-specific": {"data": {"data-file": "/tmp/other"}}}):
                with patch.object(VM, "DISKS", [(disk, 32)]), patch.object(VM, "run", return_value=json.dumps(info)):
                    with self.assertRaises(RuntimeError):
                        VM.verify_disks("qemu-img")

    def test_checksum_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            iso = Path(directory) / "trial.iso"
            iso.write_bytes(b"installer")
            checksum = iso.with_suffix(".iso.sha256")
            checksum.write_text(hashlib.sha256(b"installer").hexdigest())
            with patch.object(VM, "ISO", iso):
                VM.verify_iso()
                checksum.write_text("0" * 64)
                with self.assertRaises(RuntimeError):
                    VM.verify_iso()
            link = Path(directory) / "link"
            link.symlink_to(iso)
            with self.assertRaises(RuntimeError):
                VM.regular(link)


if __name__ == "__main__":
    unittest.main()
