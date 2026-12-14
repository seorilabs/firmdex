import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from collector import checksum
from relay import mounted, retained, save_verified


class RelayTest(unittest.TestCase):
    def test_disconnect(self):
        with patch(
            "relay.subprocess.check_output",
            return_value=b"Filesystem\n/dev/root 500 200\n",
        ):
            with self.assertRaises(OSError):
                mounted()
        with patch(
            "relay.subprocess.check_output",
            return_value=b"Filesystem\n//user@nas1dual/Data 500 200\n",
        ):
            mounted()

    def test_retention(self):
        newest = date(2026, 12, 14)
        stamps = [(newest - timedelta(days=i)).isoformat() for i in range(50)]
        keep = retained(stamps)
        self.assertTrue(set(stamps[:7]) <= keep)
        self.assertEqual(
            len({date.fromisoformat(s).isocalendar()[:2] for s in keep}), 4
        )
        self.assertNotIn(stamps[-1], keep)

    def test_smb_removed_destination_before_rename_failure(self):
        def fail(source, target):
            target.unlink()
            raise OSError(83, "Device error")

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "entry.age"
            dest.write_bytes(b"old")
            src = Path(tmp) / "input"
            src.write_bytes(b"new")
            with patch.object(Path, "replace", fail):
                save_verified(dest, src.read_bytes(), checksum(src))
            self.assertEqual(dest.read_bytes(), b"new")
            self.assertEqual(set(Path(tmp).iterdir()), {src, dest})

    def test_resend(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "entry.age"
            src = Path(tmp) / "input"
            src.write_bytes(b"ciphertext")
            digest = checksum(src)
            with self.assertRaises(ValueError):
                save_verified(dest, b"broken", digest)
            self.assertFalse(dest.exists())
            save_verified(dest, src.read_bytes(), digest)
            self.assertEqual(checksum(dest), digest)
            with self.assertRaises(ValueError):
                save_verified(dest, b"broken", digest)
            self.assertEqual(checksum(dest), digest)


if __name__ == "__main__":
    unittest.main()
