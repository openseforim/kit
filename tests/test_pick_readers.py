"""scripts/pick_readers.py: a small check only when nothing but the data of single works changed."""
import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pick_readers", Path(__file__).resolve().parents[1] / "scripts/pick_readers.py")
pr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pr)
D = "src/oskit/data/"


def fake(files, diffs=None):
    """A git() for {path: (old, new)}."""
    def git(*a):
        if a[:2] == ("diff", "--name-only"):
            return "\n".join(files)
        if a[0] == "show":
            ref, f = a[1].split(":", 1)
            return json.dumps(files[f][ref == "HEAD"])
        return diffs[a[-1]]
    return git


class Pick(unittest.TestCase):
    def works(self, files, diffs=None):
        return pr.changed_works("v0", fake(files, diffs))

    def test_new_title(self):
        v = {"pyproject.toml": '--- a/pyproject.toml\n+++ b/pyproject.toml\n@@ -7 +7 @@\n-version = "1"\n+version = "2"\n'}
        self.assertEqual(self.works({D + "titles.json": ({"a": 1}, {"a": 1, "b": 2}), "pyproject.toml": None, "CHANGELOG.md": None,
                                     "tests/test_x.py": None}, v), {"b"})

    def test_keywords(self):
        old = {"generic": ["x"], "works": {"a": ["1"]}}
        self.assertEqual(self.works({D + "keywords.json": (old, {"generic": ["x"], "works": {"a": ["2"]}})}), {"a"})
        self.assertIsNone(self.works({D + "keywords.json": (old, {"generic": ["y"], "works": {"a": ["1"]}})}))

    def test_code_means_every_reader(self):
        for f in ("src/oskit/export.py", ".github/workflows/build-reader.yml", D + "sefaria_manifest.json", "LICENSE"):
            self.assertIsNone(self.works({f: None, D + "titles.json": ({}, {"b": 1})}), f)

    def test_dependency_means_every_reader(self):
        v = {"pyproject.toml": '--- a/p\n+++ b/p\n-version = "1"\n+version = "2"\n+dependencies = ["x"]\n'}
        self.assertIsNone(self.works({"pyproject.toml": None}, v))

    def test_order_and_sample(self):
        rs = [{"slug": s} for s in ("a", "glikl", "loew", *pr.SAMPLE)]
        self.assertEqual(pr.pick(rs, None)[0]["slug"], "loew")
        self.assertEqual(len(pr.pick(rs, None)), len(rs))
        self.assertEqual({r["slug"] for r in pr.pick(rs, {"glikl", "new-work"})}, {"glikl", *pr.SAMPLE})


if __name__ == "__main__":
    unittest.main()
