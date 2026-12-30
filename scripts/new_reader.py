"""One command for a new reader: make its files and its entries in the other places, and check that nothing is missing.

    py -3.13 -I scripts/new_reader.py spec <slug> [--candidate <file name>]   writes <workspace>/<slug>/new-reader.json: fill it in
    py -3.13 -I scripts/new_reader.py make <slug>                             files and entries; what exists is never written over
    py -3.13 -I scripts/new_reader.py check <slug> [--live]                   what is missing, what is still TODO, what is private
    py -3.13 -I scripts/new_reader.py steps <slug>                            the commands that publish it, in order (it runs none of them)

`make` writes: the reader's folder from templates/reader/ (common + play or prose); here the entries in titles.json, search-titles.json
and keywords.json; in openseforim-site the lines of WORKS, GROUPS and YEAR in build.py (its works.json and the titles in os.js are written by
build.py itself); in openseforim-candidates the status and the address; in .claude/launch.json the preview. It commits nothing.
`check` ends with an error when something is missing or when a file that would go public holds a local path or a private address.
--root DIR: another workspace (for the test). The workspace is the folder that holds this repository."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KIT = Path(__file__).resolve().parents[1]
FIELDS = {
    "kind": "play or prose", "title": "the title as we write it, without marks: Yesod Olam", "title_he": "the title in its own letters",
    "title_en": "the English title: The Foundation of the World", "desc": "a few words for the home page: A play on the young Abraham and the idols",
    "search_title": "the <title> of the home page of the work, at most 69 characters", "author": "the name: Moses Zacuto",
    "author_long": "name and years: Moses Zacuto (about 1625–1697)", "short": "family name, title: Zacuto, Yesod Olam", "lang": "the language: Hebrew", "year": 0, "group": "a heading of GROUPS in build.py",
    "summary": "one sentence, at most 160 characters", "keywords": ["3 to 7: author, title, genre, period, subject"], "candidate": ""}
COPY = {".jpg", ".png"}
PRIVATE = [(r"[A-Za-z]:\\\\?Users\\", "a local path"), (r"/c/Users/|C:/Users/", "a local path"), (r"[A-Za-z]:\\\\?Claude\\|/d/Claude/|D:/Claude/", "a local path"),
           (r"AppData|scratchpad", "a local path"), (r"[\w.+-]+@gmail\.com", "a private e-mail address"), (r"mail\.google\.com", "a private mail"),
           (r"sk-[A-Za-z0-9_-]{16,}|ghp_\w{20,}", "a key")]


class Work:
    def __init__(self, root, slug):
        self.root, self.slug, self.dir = Path(root), slug, Path(root) / slug
        self.kit, self.site, self.cand = (self.root / f"openseforim-{n}" for n in ("kit", "site", "candidates"))
        self.data = self.kit / "src/oskit/data"
        self.build, self.launch = self.site / "build.py", self.root / ".claude/launch.json"
        self.spec_file = self.dir / "new-reader.json"

    def spec(self):
        s = json.loads(self.spec_file.read_text(encoding="utf-8"))
        bad = [k for k in FIELDS if k != "candidate" and (not s.get(k) or s[k] == FIELDS[k])]
        if s.get("kind") not in ("play", "prose"):
            bad.append("kind (play or prose)")
        if len(s.get("search_title", "")) > 69:
            bad.append("search_title (over 69 characters)")
        if len(s.get("summary", "")) > 160:
            bad.append("summary (over 160 characters)")
        if s.get("group") not in re.findall(r'^    \("([^"]+)", \[', read(self.build), re.M):
            bad.append("group (not a heading of GROUPS in build.py)")
        if bad:
            sys.exit(f"{self.spec_file}: fill in or correct: " + ", ".join(dict.fromkeys(bad)))
        return s


def read(p):
    return Path(p).read_text(encoding="utf-8")


def write(p, t):
    """Keep the line ends that the file has."""
    crlf = Path(p).exists() and b"\r\n" in Path(p).read_bytes()
    Path(p).write_text(t, encoding="utf-8", newline="\r\n" if crlf else "\n")


def edit(p, what, done, change):
    """One entry in a shared file: nothing when it is there, else the changed text."""
    t = read(p)
    if done(t):
        print(f"  there already: {what}")
        return
    new = change(t)
    assert new != t and done(new), f"{p}: the place for '{what}' was not found; add it by hand"
    write(p, new)
    print(f"  added: {what}")


def spec(w, candidate):
    if w.spec_file.exists():
        sys.exit(f"{w.spec_file} is there already")
    s = dict(FIELDS, candidate=candidate or "")
    if candidate:
        head = read(w.cand / "candidates" / f"{candidate.removesuffix('.md')}.md").split("---")[1]
        get = lambda k: (re.search(rf"^{k}: (.+)$", head, re.M) or [0, ""])[1].strip()  # noqa: E731
        if m := re.fullmatch(r"(.+), \*(.+)\*", get("title")):
            s["author"], s["title"] = m[1], m[2]
            s["short"] = f"{m[1].split()[-1]}, {m[2]}"
        s["title_he"], s["author_long"], s["lang"] = get("title_he"), get("author") or s["author_long"], get("language") or "Hebrew"
        s["candidate"] = candidate.removesuffix(".md")
    w.dir.mkdir(exist_ok=True)
    write(w.spec_file, json.dumps(s, ensure_ascii=False, indent=1) + "\n")
    print(f"written: {w.spec_file}\nFill in every field, then: new_reader.py make {w.slug}")


def make(w):
    s = w.spec()
    launch = json.loads(read(w.launch))
    mine = [c for c in launch["configurations"] if c["name"] == f"{w.slug}-preview"]
    port = mine[0]["port"] if mine else max([8780] + [c.get("port", 0) for c in launch["configurations"] if 8700 <= c.get("port", 0) < 8990]) + 1
    works = json.loads(read(w.site / "works.json"))
    order = next((x["order"] for x in works if x["slug"] == w.slug), max([x.get("order", 0) for x in works if x.get("order", 0) < 90] + [0]) + 1)
    fill = {f"@@{k.upper()}@@": str(v) for k, v in s.items() if isinstance(v, (str, int))} | {"@@SLUG@@": w.slug, "@@PORT@@": str(port), "@@ORDER@@": str(order)}
    print(f"{w.dir}:")
    for part in ("common", s["kind"]):
        src = KIT / "templates/reader" / part
        for f in sorted(x for x in src.rglob("*") if x.is_file()):
            to = w.dir / f.relative_to(src)
            if to.exists():
                print(f"  there already: {f.relative_to(src).as_posix()}")
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix in COPY:
                shutil.copy(f, to)
            else:
                t = read(f)
                for k, v in fill.items():
                    t = t.replace(k, v)
                write(to, t)
            print(f"  made: {f.relative_to(src).as_posix()}")
    for d in ("data", "source", "docs"):
        (w.dir / d).mkdir(exist_ok=True)

    q = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    has = lambda t: q(w.slug) + ":" in t  # noqa: E731
    print("kit:")
    edit(w.data / "titles.json", "titles.json", has,
         lambda t: t.replace("{\n", f'{{\n  {q(w.slug)}: {{"en": {q(s["title_en"])}, "desc": {q(s["desc"])}}},\n', 1))
    edit(w.data / "search-titles.json", "search-titles.json", has,
         lambda t: re.sub(r'\n( +)"', lambda m: f'\n{m[1]}{q(w.slug)}: {q(s["search_title"])},\n{m[1]}"', t, count=1))
    edit(w.data / "keywords.json", "keywords.json", has,
         lambda t: t.replace('"works": {\n', f'"works": {{\n  {q(w.slug)}: [\n' + ",\n".join(f"   {q(k)}" for k in s["keywords"]) + "\n  ],\n", 1))
    for n in ("titles", "search-titles", "keywords"):
        json.loads(read(w.data / f"{n}.json"))
    print("site, build.py:")

    def in_works(t):
        return re.sub(r"(\nWORKS = \{\n.*?)(\n\})", lambda m: f'{m[1]}\n    {q(w.slug)}: ({q(w.slug)}, "docs"),{m[2]}', t, count=1, flags=re.S)

    def in_group(t):
        a = t.index(f'    ({q(s["group"])}, [')
        b = t.index("])", a)
        years = {k: int(v) for k, v in re.findall(r'"([\w-]+)": (\d{3,4})\b', t[t.index("\nYEAR = {"):])}
        slugs = re.findall(r'"([\w-]+)"', t[t.index("[", a):b])
        later = next((x for x in slugs if years.get(x, 9999) > s["year"]), None)     # the group is in the order of the years
        if later:
            i = t.index(q(later), t.index("[", a))
            return t[:i] + q(w.slug) + ", " + t[i:]
        return t[:b] + ", " + q(w.slug) + t[b:]

    works_block = lambda t: has(t.partition("\nWORKS = {")[2].partition("\n}")[0])  # noqa: E731
    group_block = lambda t: q(w.slug) in t.partition("\nGROUPS = [")[2].partition("\n]")[0]  # noqa: E731
    year_block = lambda t: has(t.partition("\nYEAR = {")[2].partition("\n}")[0])  # noqa: E731
    edit(w.build, "WORKS", works_block, in_works)
    edit(w.build, f"GROUPS ({s['group']})", group_block, in_group)
    edit(w.build, "YEAR", year_block, lambda t: t.replace("\nYEAR = {\n", f"\nYEAR = {{\n    {q(w.slug)}: {s['year']},\n", 1))
    if s["candidate"]:
        print("candidates:")
        url = f"https://openseforim.org/{w.slug}/"
        edit(w.cand / "candidates" / f"{s['candidate']}.md", "status: started, and the reader's address", lambda t: f"\nreader: {url}" in t,
             lambda t: re.sub(r"\nstatus: .*", f"\nstatus: started\nreader: {url}", t, count=1))
    print(".claude/launch.json:")
    entry = {"name": f"{w.slug}-preview", "runtimeExecutable": "py", "runtimeArgs": ["-3.13", str(w.dir / "scripts/serve_preview.py"), str(port)], "port": port}
    body = "\n".join("    " + x for x in json.dumps(entry, indent=2).splitlines())
    edit(w.launch, f"preview on port {port}", lambda t: f'"{w.slug}-preview"' in t, lambda t: re.sub(r"\}\s*\n  \]", lambda m: "},\n" + body + "\n  ]", t, count=1))
    json.loads(read(w.launch))
    print(f"\nNext: the TODO places (new_reader.py check {w.slug} lists them).")


def check(w, live):
    bad, todo = [], []
    need = lambda ok, what: ok or bad.append(what)  # noqa: E731
    files = [".github/workflows/build.yml", ".gitignore", "LICENSE", "README.md", "scripts/build_site.py", "scripts/config.py", "scripts/serve_preview.py"]
    for f in files:
        need((w.dir / f).exists(), f"file {f}")
    cfg = read(w.dir / "scripts/config.py") if (w.dir / "scripts/config.py").exists() else ""
    if "oskit import play" in (read(w.dir / "scripts/build_site.py") if (w.dir / "scripts/build_site.py").exists() else ""):
        need((w.dir / "docs/style.css").exists(), "file docs/style.css: a play has no layout without it")
    yml = w.dir / ".github/workflows/build.yml"
    need(yml.exists() and re.search(rf"slug: {re.escape(w.slug)}\s", read(yml)), "the slug in build.yml")
    wj = w.dir / "docs/work.json"
    if wj.exists():
        j = json.loads(read(wj))
        need(j.get("slug") == w.slug and j.get("url") == f"https://openseforim.org/{w.slug}/", "slug and url in work.json")
        need((w.dir / "docs" / j.get("start", "?")).exists(), f"the first page to read ({j.get('start')})")
        if j.get("status_label", "").startswith("In progress"):
            idx = read(w.dir / "docs/index.html")
            need(re.search(r"About \d+% of the work is done", idx), "the line 'About N% of the work is done' on the index page")
        need(len(j.get("summary", "")) <= 160 or f'"{w.slug}"' in read(w.data / "descriptions.json"), "a summary of at most 160 characters (or a line in descriptions.json)")
        pages = [p for p in (w.dir / "docs").glob("*.html")]
        shown = {m for p in pages for m in re.findall(r'data-scan-img="(scans/[^"]+)"', read(p))}
        gone = sorted(x for x in shown if not (w.dir / "docs" / x).exists())
        need(not gone, f"{len(gone)} page images, first {gone[:1]} (scripts/make_scans.py)")
    else:
        bad.append("docs/work.json: build the reader first (scripts/build_site.py)")
    key = f'"{w.slug}":'
    for n in ("titles", "search-titles", "keywords"):
        need(key in read(w.data / f"{n}.json"), f"kit: {n}.json")
    b = read(w.build)
    for name, end in (("WORKS = {", "\n}"), ("GROUPS = [", "\n]"), ("YEAR = {", "\n}")):
        need(f'"{w.slug}"' in b.partition("\n" + name)[2].partition(end)[0], f"site: {name.split()[0]} in build.py")
    need(any(x["slug"] == w.slug for x in json.loads(read(w.site / "works.json"))), f"site: works.json (py -3.13 build.py --only {w.slug})")
    need(key in read(w.site / "assets/os.js").partition("/*TITLES*/")[2].partition("/*END*/")[0], f"site: TITLES in os.js (py -3.13 build.py --only {w.slug})")
    need(any(f"reader: https://openseforim.org/{w.slug}/" in read(f) for f in (w.cand / "candidates").glob("*.md")), "candidates: 'reader:' in the file of the work")
    need(f'"{w.slug}-preview"' in read(w.launch) or f"{w.slug}\\\\docs" in read(w.launch), ".claude/launch.json: the preview")

    # what would go public
    r = subprocess.run(["git", "-C", str(w.dir), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8")
    if (w.dir / ".git").exists() and r.returncode == 0:
        public = [w.dir / x for x in r.stdout.splitlines()]
    else:
        public = [x for x in w.dir.rglob("*") if x.is_file() and x != w.spec_file and "reports" not in x.parts and "__pycache__" not in x.parts]
    private = []
    for f in public:
        if not f.exists() or f.suffix in COPY | {".pdf", ".pyc"}:
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        name = f.relative_to(w.dir).as_posix()
        for pat, what in PRIVATE:
            if m := re.search(pat, t):
                private.append(f"{name}, line {t.count(chr(10), 0, m.start()) + 1}: {what}")
        if f.suffix in (".py", ".md", ".yml", ".html", ".json"):
            todo += [f"{name}, line {i}" for i, x in enumerate(t.splitlines(), 1) if re.search(r"\bTODO\b|@@[A-Z_]+@@", x)]
    if live:
        gh = lambda *a: subprocess.run(["gh", "api", *a], capture_output=True, text=True, encoding="utf-8")  # noqa: E731
        need(gh(f"repos/openseforim/{w.slug}").returncode == 0, "GitHub: the repository")
        need(gh(f"repos/openseforim/{w.slug}/pages", "-q", ".build_type").stdout.strip() == "workflow", "GitHub: Pages from the workflow")
        need(gh(f"repos/openseforim/{w.slug}/topics", "-q", ".names|length").stdout.strip() not in ("", "0"), "GitHub: topics")
    for head, xs in (("MISSING", bad), ("PRIVATE, must not go public", private), ("STILL TODO", todo)):
        if xs:
            print(f"{head}:")
            print("\n".join(f"  {x}" for x in xs))
    if not (bad or private or todo):
        print(f"{w.slug}: nothing is missing ({len(public)} public files looked at)")
    return 1 if bad or private or todo else 0


def steps(w):
    print(f"""In this order (each is a step that goes public; the reader's `check` must be clean first):
1. Kit: raise the version (pyproject.toml, src/oskit/__init__.py), CHANGELOG.md, commit, push main. Wait for `test` and `readers`
   (only data changed: 4 small builds), then the tags (README, "Release").
2. The reader: git init -b main, git add, git commit;
     gh repo create openseforim/{w.slug} --public --source . --push
     gh api -X POST repos/openseforim/{w.slug}/pages -f build_type=workflow
     gh repo edit openseforim/{w.slug} --homepage https://openseforim.org/{w.slug}/ --add-topic judaica,hebrew,digital-humanities
   Start the workflow `build` again if its first run was before Pages was on. Then git pull --rebase: CI adds the citation files.
3. Site: git pull --rebase, py -3.13 build.py --only {w.slug}, commit build.py, works.json and assets/os.js, push.
4. Candidates: commit and push the file. Then start the site's workflow next.yml (home page, /next/, sitemap).
5. new_reader.py check {w.slug} --live, and look at the live pages. Zenodo: the owner switches the repository on.""")


def main(argv):
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else KIT.parent
    if len(argv) < 2 or argv[0] not in ("spec", "make", "check", "steps") or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", argv[1]):
        sys.exit(__doc__)
    w = Work(root, argv[1])
    if argv[0] == "spec":
        return spec(w, argv[argv.index("--candidate") + 1] if "--candidate" in argv else None)
    return {"make": lambda: make(w), "check": lambda: check(w, "--live" in argv), "steps": lambda: steps(w)}[argv[0]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
