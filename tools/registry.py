#!/usr/bin/env python3
"""Registry tool: check entries, build the site, draft a new entry.

    registry.py check [--remote]     validate entries/*.json
    registry.py build [--offline]    write site/ (index.json, gallery, READMEs)
    registry.py new OWNER/REPO [--type T] [--path FILE ...] [--print]
    registry.py update ID [--version V]  move an entry to its newest version
    registry.py from-issue           draft an entry from a submission issue

Standard library only. Set GITHUB_TOKEN to avoid the anonymous API rate limit.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRIES = os.path.join(ROOT, "entries")
WEB = os.path.join(ROOT, "web")
SITE = os.path.join(ROOT, "site")

SCHEMA_VERSION = 2
TYPES = ["widget", "library", "script-library", "plugin", "stack"]
PLATFORMS = ["mac", "windows", "linux", "ios", "android", "web", "server"]
KINDS = ["extension", "script", "stack", "archive", "other"]
# What a file is for. An installer installs "install" files, offers "optional"
# ones, and leaves the rest as downloads.
ROLES = ["install", "optional", "demo", "source", "other"]
INSTALLED = ("install", "optional")
PACKAGE_RE = re.compile(r"^[a-z][a-z0-9]*(\.[a-z0-9][a-z0-9_-]*){2,}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")
KNOWN_KEYS = {
    "id", "name", "summary", "type", "author", "repo", "license", "version",
    "ref", "platforms", "minEngine", "tags", "screenshot", "files", "install",
    "package", "history",
}
HISTORY_KEYS = {"version", "ref", "files", "minEngine"}


# ---------------------------------------------------------------- GitHub

class Remote:
    def __init__(self):
        self.token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        # python.org builds on macOS ship without root certificates
        self.ssl = ssl.create_default_context()
        if not self.ssl.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
            self.ssl.load_verify_locations("/etc/ssl/cert.pem")

    def _open(self, url, accept=None):
        req = urllib.request.Request(url, headers={"User-Agent": "hxt-registry"})
        if accept:
            req.add_header("Accept", accept)
        if self.token and urllib.parse.urlparse(url).netloc == "api.github.com":
            req.add_header("Authorization", "Bearer " + self.token)
        return urllib.request.urlopen(req, timeout=60, context=self.ssl)

    def api(self, path, accept="application/vnd.github+json"):
        with self._open("https://api.github.com" + path, accept) as r:
            body = r.read()
        return body.decode("utf-8") if "html" in accept else json.loads(body)

    def raw(self, repo, ref, path):
        with self._open(raw_url(repo, ref, path)) as r:
            return r.read()


def raw_url(repo, ref, path):
    return "https://raw.githubusercontent.com/%s/%s/%s" % (
        repo, urllib.parse.quote(ref), urllib.parse.quote(path))


def asset_url(repo, ref, name):
    return "https://github.com/%s/releases/download/%s/%s" % (
        repo, urllib.parse.quote(ref), urllib.parse.quote(name))


def file_url(repo, ref, f):
    if "asset" in f:
        return asset_url(repo, ref, f["asset"])
    return raw_url(repo, ref, f["path"])


def file_name(f):
    return f.get("asset") or f["path"].rsplit("/", 1)[-1]


# ------------------------------------------------------------ validation

def load_entries():
    out = []
    for fn in sorted(os.listdir(ENTRIES)):
        if fn.endswith(".json"):
            with open(os.path.join(ENTRIES, fn), encoding="utf-8") as fh:
                try:
                    out.append((fn, json.load(fh)))
                except ValueError as e:
                    out.append((fn, {"__error__": "not valid JSON: %s" % e}))
    return out


def is_str(v, maxlen=200):
    return isinstance(v, str) and 0 < len(v.strip()) <= maxlen


def validate(fn, e):
    """Local checks. Returns a list of problems."""
    if "__error__" in e:
        return [e["__error__"]]
    p = []
    for k in e:
        if k not in KNOWN_KEYS:
            p.append("unknown key '%s'" % k)
    if not (isinstance(e.get("id"), str) and ID_RE.match(e["id"])):
        p.append("id must be lower-case letters, digits and hyphens")
    elif fn != e["id"] + ".json":
        p.append("file must be named %s.json" % e["id"])
    if not is_str(e.get("name"), 60):
        p.append("name is required (60 characters at most)")
    if not is_str(e.get("summary"), 160):
        p.append("summary is required (160 characters at most)")
    if e.get("type") not in TYPES:
        p.append("type must be one of: " + ", ".join(TYPES))
    a = e.get("author")
    if not (isinstance(a, dict) and is_str(a.get("name"), 80)):
        p.append("author.name is required")
    elif "github" in a and not re.match(r"^[A-Za-z0-9-]{1,39}$", str(a["github"])):
        p.append("author.github is not a GitHub user name")
    if not (isinstance(e.get("repo"), str) and REPO_RE.match(e["repo"])):
        p.append("repo must be OWNER/NAME on GitHub")
    if not is_str(e.get("license"), 40):
        p.append("license is required (an SPDX id such as MIT)")
    if not is_str(e.get("version"), 30):
        p.append("version is required")
    p += validate_ref(e.get("ref"))
    for key, allowed in (("platforms", PLATFORMS),):
        v = e.get(key, [])
        if not isinstance(v, list) or any(x not in allowed for x in v):
            p.append("%s may only contain: %s" % (key, ", ".join(allowed)))
    tags = e.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 8 or any(
            not (isinstance(t, str) and re.match(r"^[a-z0-9][a-z0-9-]{0,24}$", t)) for t in tags):
        p.append("tags: up to 8, lower-case letters, digits and hyphens")
    for key in ("minEngine", "install"):
        if key in e and not is_str(e[key], 600):
            p.append("%s must be text" % key)
    s = e.get("screenshot")
    if s is not None and not (isinstance(s, str) and re.match(r"^https://[^\s\"'<>]+$", s)):
        p.append("screenshot must be an https URL")
    pkg = e.get("package")
    if pkg is not None and not (isinstance(pkg, str) and PACKAGE_RE.match(pkg)):
        p.append("package must be a reverse-DNS name such as com.example.library.mylib")
    p += validate_files(e.get("files", []), e.get("ref"), pkg, "files")
    history = e.get("history", [])
    if not isinstance(history, list):
        return p + ["history must be a list"]
    versions = [e.get("version")]
    for i, h in enumerate(history):
        w = "history[%d]" % i
        if not isinstance(h, dict):
            p.append(w + " must be an object")
            continue
        for k in h:
            if k not in HISTORY_KEYS:
                p.append("%s: unknown key '%s'" % (w, k))
        if not is_str(h.get("version"), 30):
            p.append(w + " version is required")
        elif h["version"] in versions:
            p.append("%s: version %s is listed twice" % (w, h["version"]))
        versions.append(h.get("version"))
        if "minEngine" in h and not is_str(h["minEngine"], 30):
            p.append(w + " minEngine must be text")
        p += [w + " " + m for m in validate_ref(h.get("ref"))]
        p += validate_files(h.get("files", []), h.get("ref"), pkg, w + ".files")
    return p


def validate_ref(ref):
    if not (isinstance(ref, str) and REF_RE.match(ref) and ".." not in ref):
        return ["ref is required: a release tag or a full commit id"]
    return []


def validate_files(files, ref, pkg, where):
    p = []
    if not isinstance(files, list):
        return [where + " must be a list"]
    for i, f in enumerate(files):
        w = "%s[%d]" % (where, i)
        if not isinstance(f, dict):
            p.append(w + " must be an object")
            continue
        if ("asset" in f) == ("path" in f):
            p.append(w + " needs exactly one of 'asset' (release file) or 'path' (file in the repo)")
            continue
        loc = f.get("asset") or f.get("path")
        if not is_str(loc, 200) or loc.startswith("/") or ".." in loc.split("/") or "\\" in loc:
            p.append(w + " has a bad file name")
        if "asset" in f and "/" in str(f["asset"]):
            p.append(w + " asset is a file name, not a path")
        if "path" in f and isinstance(ref, str) and not COMMIT_RE.match(ref):
            p.append(w + " is a repo file, so ref must be a full commit id (a branch can change)")
        if not (isinstance(f.get("sha256"), str) and SHA256_RE.match(f["sha256"])):
            p.append(w + " sha256 must be 64 lower-case hex digits")
        if f.get("kind") not in KINDS:
            p.append(w + " kind must be one of: " + ", ".join(KINDS))
        if f.get("role") not in ROLES:
            p.append(w + " role must be one of: " + ", ".join(ROLES))
        elif f["role"] in INSTALLED:
            if f.get("kind") == "archive":
                p.append(w + " is an archive, which cannot be installed: list the files in it, or give it the role 'source' or 'other'")
            if f.get("kind") == "other" and not pkg:
                p.append(w + " can only be installed as part of a package folder: set 'package', or give it the role 'other'")
        if "size" in f and not (isinstance(f["size"], int) and f["size"] >= 0):
            p.append(w + " size must be a number of bytes")
        if "label" in f and not is_str(f["label"], 80):
            p.append(w + " label must be short text")
    return p


def validate_remote(e, gh):
    """Checks against GitHub: the repo, the ref, each file and its checksum."""
    p = []
    try:
        info = gh.api("/repos/" + e["repo"])
    except urllib.error.HTTPError as err:
        return ["repo %s: HTTP %d" % (e["repo"], err.code)]
    if info.get("private"):
        p.append("repo is private")
    if info.get("archived"):
        p.append("repo is archived")
    if not info.get("license"):
        p.append("repo has no licence file GitHub recognises")
    p += check_version(e["repo"], e["ref"], e.get("files", []), gh)
    for h in e.get("history", []):
        p += ["version %s: %s" % (h["version"], m)
              for m in check_version(e["repo"], h["ref"], h.get("files", []), gh)]
    return p


def check_version(repo, ref, files, gh):
    p = []
    assets = {}
    if any("asset" in f for f in files):
        try:
            rel = gh.api("/repos/%s/releases/tags/%s" % (repo, urllib.parse.quote(ref)))
            assets = {a["name"]: a for a in rel.get("assets", [])}
        except urllib.error.HTTPError as err:
            p.append("release %s: HTTP %d" % (ref, err.code))
    else:
        try:
            gh.api("/repos/%s/commits/%s" % (repo, urllib.parse.quote(ref)))
        except urllib.error.HTTPError as err:
            p.append("ref %s: HTTP %d" % (ref, err.code))
    for f in files:
        name = file_name(f)
        try:
            if "asset" in f:
                a = assets.get(f["asset"])
                if a is None:
                    p.append("%s is not in release %s" % (name, ref))
                    continue
                digest = (a.get("digest") or "").replace("sha256:", "")
                if not digest:
                    digest = sha256_of_url(gh, a["browser_download_url"])
            else:
                digest = hashlib.sha256(gh.raw(repo, ref, f["path"])).hexdigest()
        except urllib.error.HTTPError as err:
            p.append("%s: HTTP %d" % (name, err.code))
            continue
        if digest != f["sha256"]:
            p.append("%s: checksum does not match (file has %s)" % (name, digest))
    return p


def sha256_of_url(gh, url):
    h = hashlib.sha256()
    with gh._open(url) as r:
        for chunk in iter(lambda: r.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_checks(remote):
    entries = load_entries()
    gh = Remote() if remote else None
    bad = 0
    seen = {}
    for fn, e in entries:
        problems = validate(fn, e)
        key = str(e.get("repo", "")).lower() + "|" + str(e.get("name", "")).lower()
        if key in seen and "__error__" not in e:
            problems.append("same repo and name as " + seen[key])
        seen[key] = fn
        if not problems and gh:
            problems = validate_remote(e, gh)
        for msg in problems:
            print("%s: %s" % (fn, msg))
        bad += bool(problems)
    print("%d entries, %d with problems" % (len(entries), bad))
    return entries, bad


# ----------------------------------------------------------------- build

def rewrite_links(html, repo, ref):
    """GitHub renders a README with repo-relative links; make them absolute."""
    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//|#)", url):
            return m.group(0)
        path = url.lstrip("./")
        if attr == "src":
            return 'src="%s"' % raw_url(repo, ref, urllib.parse.unquote(path))
        return 'href="https://github.com/%s/blob/%s/%s"' % (repo, urllib.parse.quote(ref), path)
    return re.sub(r'\b(src|href)="([^"]*)"', fix, html)


def build(offline):
    entries, bad = run_checks(remote=False)
    if bad:
        sys.exit(1)
    gh = None if offline else Remote()
    if os.path.isdir(SITE):
        shutil.rmtree(SITE)
    shutil.copytree(WEB, SITE)
    os.makedirs(os.path.join(SITE, "readme"))
    open(os.path.join(SITE, ".nojekyll"), "w").close()
    out = []
    for _, e in entries:
        item = dict(e)
        item["url"] = "https://github.com/" + e["repo"]
        item["files"] = [dict(f, name=file_name(f), url=file_url(e["repo"], e["ref"], f)) for f in e.get("files", [])]
        item["history"] = [dict(h, files=[dict(f, name=file_name(f), url=file_url(e["repo"], h["ref"], f))
                                          for f in h.get("files", [])]) for h in e.get("history", [])]
        item["readme"] = None
        if gh:
            try:
                html = gh.api("/repos/%s/readme?ref=%s" % (e["repo"], urllib.parse.quote(e["ref"])),
                              accept="application/vnd.github.html+json")
                with open(os.path.join(SITE, "readme", e["id"] + ".html"), "w", encoding="utf-8") as fh:
                    fh.write(rewrite_links(html, e["repo"], e["ref"]))
                item["readme"] = "readme/%s.html" % e["id"]
            except (urllib.error.URLError, OSError) as err:
                print("warning: no README for %s (%s)" % (e["id"], err))
        out.append(item)
    out.sort(key=lambda x: x["name"].lower())
    index = {
        "schema": SCHEMA_VERSION,
        "registry": os.environ.get("GITHUB_REPOSITORY") or None,
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "entries": out,
    }
    with open(os.path.join(SITE, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1, ensure_ascii=False)
    print("wrote %s (%d entries)" % (os.path.relpath(SITE, ROOT), len(out)))


# ------------------------------------------------------------- new entry

def guess_kind(name):
    n = name.lower()
    if n.endswith(".lce"):
        return "extension"
    if n.endswith(("script", ".lcb")):
        return "script"
    if n.endswith((".hyperxtalk", ".livecode", ".oxtstack", ".rev")):
        return "stack"
    if n.endswith((".zip", ".tar.gz", ".tgz")):
        return "archive"
    return "other"


def guess_role(name, kind, etype):
    """A first guess for the reviewer to correct."""
    if kind == "archive":
        return "source"
    if kind == "stack" and etype == "stack":
        return "install"
    if kind == "stack" or re.search(r"demo|example|sample|test", name.lower()):
        return "demo"
    return "install" if kind in ("extension", "script") else "other"


def new_file(loc_key, loc, size, digest, etype):
    kind = guess_kind(loc)
    return {loc_key: loc, "kind": kind, "role": guess_role(loc.rsplit("/", 1)[-1], kind, etype),
            "size": size, "sha256": digest}


def new_entry(repo, etype, paths):
    """Draft an entry from what GitHub knows about the repo."""
    if not REPO_RE.match(repo):
        sys.exit("repo must be OWNER/NAME")
    gh = Remote()
    info = gh.api("/repos/" + repo)
    owner = gh.api("/users/" + info["owner"]["login"])
    entry = {
        "id": re.sub(r"[^a-z0-9]+", "-", info["name"].lower()).strip("-"),
        "name": info["name"],
        "summary": (info.get("description") or "TODO: one line saying what it does")[:160],
        "type": etype or "TODO",
        "author": {"name": owner.get("name") or owner["login"], "github": owner["login"]},
        "repo": info["full_name"],
        "license": (info.get("license") or {}).get("spdx_id") or "TODO",
        "platforms": [],
        "tags": [],
    }
    files = []
    release = None
    if not paths:
        try:
            release = gh.api("/repos/%s/releases/latest" % repo)
        except urllib.error.HTTPError:
            release = None
    if release:
        entry["version"] = release["tag_name"].lstrip("v")
        entry["ref"] = release["tag_name"]
        for a in release.get("assets", []):
            digest = (a.get("digest") or "").replace("sha256:", "") or sha256_of_url(gh, a["browser_download_url"])
            files.append(new_file("asset", a["name"], a["size"], digest, etype))
    else:
        commit = gh.api("/repos/%s/commits/%s" % (repo, info["default_branch"]))
        entry["version"] = "TODO"
        entry["ref"] = commit["sha"]
        for path in paths:
            data = gh.raw(repo, commit["sha"], path)
            files.append(new_file("path", path, len(data), hashlib.sha256(data).hexdigest(), etype))
    entry["files"] = files
    return entry


def update_entry(eid, version):
    """Point an entry at its newest release (or, for repo files, the newest
    commit) and keep the version it had in 'history'."""
    dest = os.path.join(ENTRIES, eid + ".json")
    if not os.path.exists(dest):
        sys.exit("no entries/%s.json" % eid)
    with open(dest, encoding="utf-8") as fh:
        old = json.load(fh)
    paths = [f["path"] for f in old.get("files", []) if "path" in f]
    fresh = new_entry(old["repo"], old["type"], paths)
    if fresh["ref"] == old["ref"]:
        sys.exit("%s is already at %s" % (eid, old["ref"]))
    if fresh["version"] == "TODO":
        fresh["version"] = (version or "").lstrip("v")
    if not fresh["version"] or fresh["version"] == old["version"]:
        sys.exit("give the new version number with --version (the entry is at %s)" % old["version"])
    before = {file_name(f): f for f in old.get("files", [])}
    if before:
        # Keep to the files the entry already offers; a release often has more.
        extra = [file_name(f) for f in fresh["files"] if file_name(f) not in before]
        gone = [n for n in before if n not in {file_name(f) for f in fresh["files"]}]
        fresh["files"] = [f for f in fresh["files"] if file_name(f) in before]
        if extra:
            print("not added (new in this release, add by hand if wanted): " + ", ".join(extra))
        if gone:
            print("no longer in the release, dropped: " + ", ".join(gone))
    for f in fresh["files"]:
        for key in ("kind", "role", "label"):
            if key in before.get(file_name(f), {}):
                f[key] = before[file_name(f)][key]
    past = {k: old[k] for k in ("version", "ref", "minEngine", "files") if k in old}
    entry = {k: v for k, v in old.items() if k != "history"}
    entry.update(version=fresh["version"], ref=fresh["ref"], files=fresh["files"])
    entry["history"] = [past] + old.get("history", [])
    write_entry(entry, overwrite=True)
    print("%s: %s -> %s. Check roles and minEngine, then run: registry.py check --remote"
          % (eid, old["version"], entry["version"]))


def write_entry(entry, to_stdout=False, overwrite=False):
    text = json.dumps(entry, indent=2, ensure_ascii=False) + "\n"
    if to_stdout:
        sys.stdout.write(text)
        return
    dest = os.path.join(ENTRIES, entry["id"] + ".json")
    if os.path.exists(dest) and not overwrite:
        sys.exit("entries/%s.json already exists: that project is already listed." % entry["id"])
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote entries/%s.json" % entry["id"])


def from_issue():
    """Draft an entry from a submission issue. The issue text is in ISSUE_BODY
    and is untrusted: every field is checked before it is used."""
    body = os.environ.get("ISSUE_BODY", "").replace("\r\n", "\n")
    fields = {m.group(1).strip().lower(): m.group(2).strip()
              for m in re.finditer(r"^### (.+?)[ \t]*\n(.*?)(?=^### |\Z)", body, re.S | re.M)}
    def get(key):
        v = fields.get(key, "")
        return "" if v == "_No response_" else v
    repo = re.sub(r"^https?://github\.com/", "", get("repository")).strip().rstrip("/")
    repo = re.sub(r"\.git$", "", repo)
    if not REPO_RE.match(repo):
        sys.exit("The repository must be a GitHub repository, as OWNER/NAME or its URL.")
    etype = get("type")
    if etype not in TYPES:
        sys.exit("The type must be one of: " + ", ".join(TYPES))
    paths = [ln.strip() for ln in get("files").splitlines() if ln.strip()]
    for path in paths:
        if len(path) > 200 or path.startswith("/") or ".." in path.split("/") or not re.match(r"^[\w ./()+-]+$", path):
            sys.exit("Not a usable file path: " + path[:80])
    try:
        entry = new_entry(repo, etype, paths[:10])
    except urllib.error.HTTPError as err:
        sys.exit("GitHub answered HTTP %d for %s or one of its files." % (err.code, repo))
    version = get("version").lstrip("v")
    if entry["version"] == "TODO" and re.match(r"^[0-9A-Za-z][0-9A-Za-z.+-]{0,29}$", version):
        entry["version"] = version
    platforms = [p for p in PLATFORMS if re.search(r"\[[xX]\] *%s\b" % re.escape(p), get("platforms"), re.I)]
    entry["platforms"] = platforms
    shot = get("screenshot")
    m = re.search(r"https://[^\s\"'<>()]+", shot)
    if m:
        entry["screenshot"] = m.group(0)
    write_entry(entry)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as fh:
            fh.write("id=%s\n" % entry["id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--remote", action="store_true", help="also check repos, refs and checksums on GitHub")
    b = sub.add_parser("build")
    b.add_argument("--offline", action="store_true", help="skip fetching READMEs")
    n = sub.add_parser("new")
    n.add_argument("repo")
    n.add_argument("--type", choices=TYPES)
    n.add_argument("--path", action="append", default=[], help="file in the repo to offer (no release needed)")
    n.add_argument("--print", action="store_true", help="print the entry instead of writing it")
    u = sub.add_parser("update", help="move an entry to its newest version, keeping the old one in history")
    u.add_argument("id")
    u.add_argument("--version", help="the new version number, when the repository has no release to read it from")
    sub.add_parser("from-issue", help="draft an entry from ISSUE_BODY (used by the submission workflow)")
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(1 if run_checks(args.remote)[1] else 0)
    if args.cmd == "build":
        build(args.offline)
    if args.cmd == "new":
        write_entry(new_entry(args.repo, args.type, args.path), args.print)
    if args.cmd == "update":
        update_entry(args.id, args.version)
    if args.cmd == "from-issue":
        from_issue()


if __name__ == "__main__":
    main()
