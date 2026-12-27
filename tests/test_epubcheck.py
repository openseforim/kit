"""The report of EPUBCheck as oskit.epubcheck reads it (no Java needed)."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from oskit import epubcheck


class Report(unittest.TestCase):
    def test_counts(self):
        data = {"messages": [
            {"ID": "RSC-005", "severity": "ERROR", "message": "bad", "additionalLocations": 2,
             "locations": [{"path": "OEBPS/c0001.xhtml", "line": 3}]},
            {"ID": "PKG-008", "severity": "FATAL", "message": "unreadable", "locations": []},
            {"ID": "OPF-1", "severity": "WARNING", "message": "w", "locations": [{"path": "a", "line": 1}]},
            {"ID": "ACC-1", "severity": "USAGE", "message": "u", "locations": [{"path": "a", "line": 1}]}]}
        lines, errors, warnings = epubcheck.report(data)
        self.assertEqual((errors, warnings, len(lines)), (4, 1, 3))
        self.assertIn("RSC-005 (3x)", lines[0])

    def test_one_copy_of_each_book(self):
        with TemporaryDirectory() as t:
            for n in ("a-b.epub", "A B - C.epub"):
                Path(t, n).write_bytes(b"")
            self.assertEqual([f.name for f in epubcheck.files([t])], ["a-b.epub"])


if __name__ == "__main__":
    unittest.main()
