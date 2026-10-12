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
