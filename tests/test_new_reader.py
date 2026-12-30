"""scripts/new_reader.py: a made-up play and a made-up prose work in a small workspace of its own."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "scripts"))
import new_reader as N  # noqa: E402

BUILD = '''HERE = 1
WORKS = {
    "old": ("old", "docs"),
}
GROUPS = [
    ("Hebrew literature", ["old", "late"]),
    ("Memoirs", ["diary"]),
]
YEAR = {
    "old": 1200, "late": 1800, "diary": 1750,
}
'''


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = N.main(list(argv))
    return code, out.getvalue()


class NewReader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.root = Path(self.tmp.name)
        for d in ("openseforim-kit/src/oskit/data", "openseforim-site/assets", "openseforim-candidates/candidates", ".claude"):
            (r / d).mkdir(parents=True)
        for n in ("titles", "search-titles", "keywords", "descriptions"):
            N.write(r / f"openseforim-kit/src/oskit/data/{n}.json", N.read(KIT / f"src/oskit/data/{n}.json"))
        N.write(r / "openseforim-site/build.py", BUILD)
        N.write(r / "openseforim-site/works.json", '[{"slug": "old", "order": 7}]')
        N.write(r / "openseforim-site/assets/os.js", 'var TITLES = /*TITLES*/{"old": "*Old*"}/*END*/;')
        N.write(r / "openseforim-candidates/candidates/a-new.md", "---\ntitle: Ann Author, *New Play*\ntitle_he: חדש\nauthor: Ann Author (1600)\nlanguage: Hebrew\nstatus: researched\nadded: x\n---\n")
        N.write(r / ".claude/launch.json", json.dumps({"version": "0.0.1", "configurations": [{"name": "a", "port": 8781}]}, indent=2) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, slug, kind):
        run("spec", slug, "--candidate", "a-new", "--root", str(self.root))
        f = self.root / slug / "new-reader.json"
        s = json.loads(N.read(f))
        self.assertEqual((s["author"], s["title"], s["short"]), ("Ann Author", "New Play", "Author, New Play"))
        with self.assertRaises(SystemExit):              # not filled in yet
            run("make", slug, "--root", str(self.root))
        s |= {"kind": kind, "title_en": "The New", "desc": "New", "search_title": "New", "year": 1500, "group": "Hebrew literature", "summary": "New.", "keywords": ["a", "b"]}
        N.write(f, json.dumps(s, ensure_ascii=False))
        run("make", slug, "--root", str(self.root))
        return self.root / slug

    def test_entries_once(self):
        self.make("new-play", "play")
        names = ["openseforim-kit/src/oskit/data/titles.json", "openseforim-kit/src/oskit/data/search-titles.json", "openseforim-kit/src/oskit/data/keywords.json",
                 "openseforim-site/build.py", "openseforim-candidates/candidates/a-new.md", ".claude/launch.json"]
        before = [N.read(self.root / n) for n in names]
        self.assertIn('["old", "new-play", "late"]', before[3])          # in the order of the years
        scope = {}
        exec(before[3], scope)
        self.assertEqual((scope["YEAR"]["new-play"], scope["WORKS"]["new-play"]), (1500, ("new-play", "docs")))
        self.assertIn("status: started\nreader: https://openseforim.org/new-play/\n", before[4])
        self.assertEqual(json.loads(before[5])["configurations"][1]["port"], 8782)
        self.assertEqual(json.loads(before[2])["works"]["new-play"], ["a", "b"])
        config = self.root / "new-play/scripts/config.py"
        N.write(config, "mine")
        run("make", "new-play", "--root", str(self.root))                 # a second time: nothing changes
        self.assertEqual(before, [N.read(self.root / n) for n in names])
        self.assertEqual(N.read(config), "mine")

    def test_play_builds_and_check_finds_faults(self):
        d = self.make("new-play", "play")
        N.write(d / "source/text.txt", "@ACT א\n@SCENE א\n@SPEAKER תרח\n@PAGE 5\nשורה אחת\nשורה שתיים\n")
        N.write(d / "data/part-01.en.txt", "Act 1\n\nScene 1\n\nTerah\n\nOne line\nTwo lines\n")
        N.write(d / "data/part-01.notes.json", "{}")
        c = d / "scripts/config.py"
        N.write(c, N.read(c).replace("(0, 0), (1, 1)", "(1, 0), (1, 1)"))
        for f in ("extract_hebrew", "build_site"):
            r = subprocess.run([sys.executable, str(d / f"scripts/{f}.py")], capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL, env=dict(__import__("os").environ, OSKIT_SITE_ROOT=str(self.root / "openseforim-site")))
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn("שורה שתיים", N.read(d / "docs/part-01.html"))
        code, out = run("check", "new-play", "--root", str(self.root))
        self.assertEqual(code, 1)
        for x in ("site: works.json", "site: TITLES in os.js", "scans/p05.jpg", "STILL TODO"):
            self.assertIn(x, out)
        self.assertNotIn("PRIVATE", out)
        (d / "docs/style.css").unlink()
        N.write(d / "RESEARCH.md", "see C:\\Users\\somebody\\file")
        out = run("check", "new-play", "--root", str(self.root))[1]
        self.assertIn("docs/style.css", out)
        self.assertIn("RESEARCH.md, line 1: a local path", out)

    def test_prose_settings_load(self):
        d = self.make("new-prose", "prose")
        for f in ("config", "build_site"):
            compile(N.read(d / f"scripts/{f}.py"), f, "exec")
        self.assertNotIn("@@", N.read(d / "scripts/config.py") + N.read(d / ".github/workflows/build.yml"))


if __name__ == "__main__":
    unittest.main()
