"""oskit.publish in a made-up reader with a local 'origin': no network, no GitHub."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from oskit import publish as P

BUILD = '''import json, pathlib
docs = pathlib.Path("docs"); docs.mkdir(exist_ok=True)
names = sorted(p.parent.name for p in pathlib.Path("data/entries").glob("*/en.json"))
page = "<!doctype html><title>{0}</title><p>{1}</p>{2}"
for n in names:
    text = json.loads(pathlib.Path(f"data/entries/{n}/en.json").read_text(encoding="utf-8"))["text"]
    (docs / f"{n}.html").write_text(page.format(n, "Text. " * 50, text), encoding="utf-8")
(docs / "index.html").write_text(page.format("Home", "Text. " * 50, " ".join(f'<a href="{n}.html">{n}</a>' for n in names)), encoding="utf-8")
(docs / "work.json").write_text('{"slug": "w"}', encoding="utf-8")
print("built", len(names))
'''


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Publish(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.origin, self.r, self.wt = base / "origin.git", base / "reader", base / "reader-publish"
        git(base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(base, "clone", "-q", str(self.origin), str(self.r))
        self.identity(self.r)
        self.write("scripts/build_site.py", BUILD)
        self.write("scripts/config.py", 'PUBLISH = {"slug": "w", "repo": None, "trailer": "Made-By: a test"}\n')
        self.write(".gitignore", "docs/*.html\ndocs/work.json\n__pycache__/\n")
        self.write("README.md", "one\n")
        self.entry("a", "First.")
        git(self.r, "checkout", "-q", "-b", "main")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-q", "-m", "start")
        git(self.r, "push", "-q", "-u", "origin", "main")

    @staticmethod
    def identity(folder):
        git(folder, "config", "user.name", "Test")
        git(folder, "config", "user.email", "test@example.org")
        git(folder, "config", "core.autocrlf", "false")

    def write(self, name, text):
        f = self.r / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8", newline="\n")

    def entry(self, slug, text):
        self.write(f"data/entries/{slug}/en.json", json.dumps({"text": text}))

    def go(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = P.main([str(self.r), *argv])
        self.out = buf.getvalue()
        return code

    def head(self):
        return git(self.origin, "log", "-1", "--format=%s", "main")

    def test_dry_then_push(self):
        self.entry("b", "Second.")
        self.entry("later", "Not ready.")
        self.write("README.md", "two\n")
        self.write("notes.txt", "mine\n")
        self.assertEqual(self.go("Add b", "--entries", "b"), 0, self.out)
        self.assertIn("READY, not pushed", self.out)
        self.assertEqual(self.head(), "start")
        self.assertEqual(self.go("Add b", "--entries", "b", "--push"), 0, self.out)
        self.assertEqual(self.head(), "Add b")
        self.assertEqual(git(self.origin, "show", "--name-only", "--format=", "main").split(), ["README.md", "data/entries/b/en.json"])
        self.assertIn("Made-By: a test", git(self.origin, "log", "-1", "--format=%B", "main"))
        # the reader follows, and keeps what was not published
        self.assertEqual(git(self.r, "rev-parse", "HEAD"), git(self.origin, "rev-parse", "main"))
        self.assertEqual((self.r / "README.md").read_text(encoding="utf-8"), "two\n")
        self.assertEqual(set(git(self.r, "status", "--porcelain").splitlines()), {"?? data/entries/later/", "?? notes.txt"})

    def test_an_error_stops_it(self):
        self.entry("b", 'x{tn:a} <a href="c.html">c</a>')
        self.assertEqual(self.go("Add b", "--entries", "b", "--push"), 1)
        self.assertIn("link to a missing file c.html", self.out)
        self.assertIn("code left in the text", self.out)
        self.assertEqual(self.head(), "start")
        self.assertFalse(self.wt.exists())

    def test_a_forgotten_file_stops_it_in_the_worktree(self):
        self.entry("c", "Third.")
        self.entry("b", '<a href="c.html">c</a>')
        self.assertEqual(self.go("Add b", "--entries", "b", "--push"), 1)
        self.assertIn("worktree: the pages have errors", self.out)
        self.assertEqual(self.head(), "start")
        self.assertEqual(self.go("Add b and c", "--entries", "b,c", "--push"), 0, self.out)  # the worktree was left clean

    def test_missing_and_empty(self):
        self.assertEqual(self.go("x", "--entries", "nope"), 1)
        self.assertEqual(self.go("x", "--files", "data/none.json"), 1)
        self.assertEqual(self.go("x"), 1)
        self.assertIn("nothing to publish", self.out)

    def other_commit(self, name, text):
        o = self.r.parent / "other"
        git(self.r.parent, "clone", "-q", str(self.origin), str(o))
        self.identity(o)
        (o / name).write_text(text, encoding="utf-8")
        git(o, "add", "-A")
        git(o, "commit", "-q", "-m", "other")
        git(o, "push", "-q", "origin", "HEAD:main")

    def test_does_not_take_back_another_commit(self):
        self.other_commit("README.md", "from another session\n")
        self.write("README.md", "two\n")
        self.assertEqual(self.go("Mine", "--push"), 1)
        self.assertIn("README.md", self.out)
        self.assertEqual(self.head(), "other")

    def test_other_files_of_another_commit_are_fine(self):
        self.other_commit("LICENSE", "x\n")
        self.entry("b", "Second.")
        self.assertEqual(self.go("Add b", "--entries", "b", "--push"), 0, self.out)
        self.assertEqual(self.head(), "Add b")
        self.assertTrue((self.r / "LICENSE").exists())

    def test_a_foreign_folder_is_not_touched(self):
        self.wt.mkdir()
        (self.wt / "mine.txt").write_text("x", encoding="utf-8")
        self.entry("b", "Second.")
        self.assertEqual(self.go("Add b", "--entries", "b"), 1)
        self.assertIn("not a worktree", self.out)
        self.assertTrue((self.wt / "mine.txt").exists())

    def test_scan_names(self):
        self.assertEqual(P.scan_files("docs/scans/{vol}_p{page:03}.jpg", ["III:9-10,12"]),
                         [f"docs/scans/III_p{n}.jpg" for n in ("009", "010", "012")])


if __name__ == "__main__":
    unittest.main()
