"""Offline regression for archive integrity. No external requests."""
import tempfile,unittest
from pathlib import Path
from dmd_local.collector import Archive
class ArchiveIntegrity(unittest.TestCase):
    def test_same_hash_destination_corrupted_is_not_silent_success(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);tmp=Path(d)/"first.csv";tmp.write_bytes(b"abcd")
            a.register("fut_daily","a",tmp,1)
            row=a.existing("fut_daily","a")
            original=a.root/row["path"];original.write_bytes(b"wxyz")
            tmp=Path(d)/"second.csv";tmp.write_bytes(b"abcd")
            with self.assertRaises(ValueError):a.register("fut_daily","b",tmp,1)
            self.assertIsNone(a.existing("fut_daily","b"))
            self.assertEqual(original.read_bytes(),b"wxyz")
    def test_missing_or_truncated_file_not_existing(self):
        with tempfile.TemporaryDirectory() as d:
            a=Archive(d);tmp=Path(d)/"first.csv";tmp.write_bytes(b"abcd")
            a.register("fut_daily","a",tmp,1)
            row=a.existing("fut_daily","a");(a.root/row["path"]).write_bytes(b"x")
            self.assertIsNone(a.existing("fut_daily","a"))
if __name__=="__main__":unittest.main()
