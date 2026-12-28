import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.system.filesystem import read_text_file


class FileReadBoundsTests(unittest.TestCase):
    def test_exact_limit_and_actual_size(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "test.txt"
            file.write_bytes(b"abc")
            self.assertEqual(read_text_file(file, 3)["size_bytes"], 3)
            self.assertEqual(read_text_file(file, 3)["content"], "abc")

    def test_large_file_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "test.txt"
            file.write_bytes(b"abcd")
            with self.assertRaisesRegex(ValueError, "read limit"):
                read_text_file(file, 3)

    def test_file_growth_after_metadata_check_cannot_bypass_limit(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "test.txt"
            file.write_bytes(b"abc")
            real_fstat = os.fstat

            def stale_fstat(fd):
                info = real_fstat(fd)
                with file.open("ab") as writer:
                    writer.write(b"defgh")
                return info

            with patch("agent.system.filesystem.os.fstat", side_effect=stale_fstat):
                with self.assertRaisesRegex(ValueError, "read limit"):
                    read_text_file(file, 3)

    def test_nonpositive_limit_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "test.txt"
            file.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "positive"):
                read_text_file(file, 0)


if __name__ == "__main__":
    unittest.main()
