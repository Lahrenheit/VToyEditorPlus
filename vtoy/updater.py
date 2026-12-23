"""Newer versions of the editor: the releases of its GitHub repository (APP_URL), compared with APP_REV.

* ``Checker`` asks GitHub in the background (the editor never waits for the network) and says whether a release
  newer than this one exists, which one, its page and its files.
* ``Downloader`` gets a release's .zip or .7z and unpacks it next to the program, into a folder of its own
  (``_vtoy_update``); nothing of the running program is touched.
* ``launch_replace`` - once the editor has closed (a running .exe cannot be overwritten): a small script waits for it
  to end, copies the new files over the program's (vtoy_editor.json, imgui.ini and the log are kept), deletes the
  unpacked folder and starts the editor again.  The files of a release that does not look like this program (no
  VToyEditor.exe / run_editor.py at its top) are never copied over it: they stay in their folder.

A .7z is unpacked with py7zr (in requirements.txt, so the .exe has it), else 7-Zip's 7z.exe, else Windows' tar.exe.

GitHub's API answers 60 checks an hour per connection (everyone behind the same address: a shared or mobile
connection reaches it soon).  When it turns one down, the releases' feed (github.com/.../releases.atom) and the
release's page give the same (versions, notes, files) without that limit.

The check is on by default; Settings > "Check for newer versions on start" turns it off (``check_updates`` in
vtoy_editor.json).  Help > "Check for newer versions now" checks at any time.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import urllib.request
import zipfile
from typing import Callable, List, Optional

TIMEOUT = 10.0
ARCHIVES = (".zip", ".7z")
STAGING = "_vtoy_update"                                       # next to the program: the release unpacked
KEEP = ("vtoy_editor.json", "imgui.ini", "vtoy_editor.log")    # never replaced by an update


def repo_of(url: str):
    """(owner, repo) of a GitHub URL, or None."""
    m = re.match(r"https?://github\.com/([^/\s]+)/([^/\s#?]+)", str(url or "").strip())
    if not m:
        return None
    return m.group(1), m.group(2).removesuffix(".git")


def version_tuple(s: str):
    """The numbers of a version ("v1.0.15", "VToyEditor 1.0.16", "1.1") as a tuple, or None."""
    nums = re.findall(r"\d+", str(s or ""))
    if not nums:
        return None
    t = [int(n) for n in nums[:4]]
    while len(t) > 1 and t[-1] == 0:                          # 1.0 == 1.0.0
        t.pop()
    return tuple(t)


def is_newer(tag: str, current: str) -> bool:
    a, b = version_tuple(tag), version_tuple(current)
    return a is not None and b is not None and a > b


def _get(url: str, timeout: float = TIMEOUT) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "VToyEditorPlus-update-check",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


class RateLimited(Exception):
    """GitHub's API turned the check down: too many from this connection (60 an hour for everyone behind the same
    address - a shared or mobile connection reaches it soon)."""

    def __init__(self, reset: Optional[float] = None):
        self.reset = reset
        when = ""
        if reset:
            import time
            when = " - " + time.strftime("try again after %H:%M", time.localtime(reset))
        super().__init__("GitHub limits the checks from this connection (60 an hour)" + when)


def _api_error(e) -> Exception:
    """A RateLimited for GitHub's 403 / 429 'rate limit' answers, else ``e``."""
    import urllib.error
    if isinstance(e, urllib.error.HTTPError) and e.code in (403, 429):
        hdr = getattr(e, "headers", None) or {}
        try:
            body = e.read().decode("utf-8", "replace").lower()
        except Exception:
            body = ""
        if e.code == 429 or "rate limit" in body or str(hdr.get("X-RateLimit-Remaining", "")) == "0" \
                or "rate limit" in str(e).lower():
            try:
                reset = float(hdr.get("X-RateLimit-Reset")) if hdr.get("X-RateLimit-Reset") else None
            except (TypeError, ValueError):
                reset = None
            return RateLimited(reset)
    return e


def releases(url: str, fetch: Optional[Callable[[str], bytes]] = None) -> List[dict]:
    """The published releases of the repository of ``url``: [{'tag', 'name', 'page', 'date', 'notes', 'prerelease',
    'assets': [{'name', 'url', 'size'}] (None: not known yet, see assets_of), 'zipball'}], newest first as GitHub lists
    them.  From GitHub's API; when it turns the check down (its limit of 60 an hour per connection), from the
    releases' feed (releases.atom), which has no such limit."""
    ro = repo_of(url)
    if ro is None:
        raise ValueError(f"not a GitHub repository: {url}")
    try:
        raw = (fetch or _get)(f"https://api.github.com/repos/{ro[0]}/{ro[1]}/releases?per_page=20")
    except Exception as e:
        err = _api_error(e)
        try:
            return releases_from_feed(url, fetch)
        except Exception:
            raise err
    data = json.loads(raw)
    if isinstance(data, dict):
        raise ValueError(str(data.get("message", "unexpected answer from GitHub")))
    out = []
    for r in data:
        if r.get("draft"):
            continue
        out.append({"tag": str(r.get("tag_name", "")), "name": str(r.get("name") or r.get("tag_name", "")),
                    "page": str(r.get("html_url", "")), "date": str(r.get("published_at") or "")[:10],
                    "notes": str(r.get("body") or ""), "prerelease": bool(r.get("prerelease")),
                    "zipball": str(r.get("zipball_url") or ""),
                    "assets": [{"name": str(a.get("name", "")), "url": str(a.get("browser_download_url", "")),
                                "size": int(a.get("size") or 0)} for a in r.get("assets") or []]})
    return out


def _html_text(html: str) -> str:
    """The HTML of release notes (the feed's) as Markdown-like text for plain_notes: list items as "- "."""
    import html as H
    t = re.sub(r"\s*\n\s*", " ", str(html or ""))
    t = re.sub(r"(?i)<li[^>]*>", "\n- ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|ul|ol|pre|blockquote|tr)>", "\n", t)
    t = re.sub(r"(?i)<(p|div|h[1-6]|ul|ol|pre|blockquote|table|tr)[^>]*>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = H.unescape(t)
    return "\n".join(ln.strip() for ln in t.split("\n"))


def releases_from_feed(url: str, fetch=None) -> List[dict]:
    """The releases from the repository's Atom feed (github.com/<owner>/<repo>/releases.atom): tag, name, page, date
    and notes; their files are looked up later (assets_of) - the feed does not list them."""
    import urllib.parse
    import xml.etree.ElementTree as ET
    ro = repo_of(url)
    if ro is None:
        raise ValueError(f"not a GitHub repository: {url}")
    raw = (fetch or _get)(f"https://github.com/{ro[0]}/{ro[1]}/releases.atom")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(raw)
    out = []
    for e in root.findall("a:entry", ns):
        link = e.find("a:link", ns)
        page = link.get("href", "") if link is not None else ""
        tag = ""
        m = re.search(r"/releases/tag/([^/?#]+)", page)
        if m:
            tag = urllib.parse.unquote(m.group(1))
        else:
            tag = (e.findtext("a:id", "", ns) or "").rsplit("/", 1)[-1]
        if not tag:
            continue
        out.append({"tag": tag, "name": (e.findtext("a:title", "", ns) or tag).strip(), "page": page,
                    "date": (e.findtext("a:updated", "", ns) or "")[:10],
                    "notes": _html_text(e.findtext("a:content", "", ns) or ""), "prerelease": False,
                    "zipball": f"https://github.com/{ro[0]}/{ro[1]}/archive/refs/tags/{urllib.parse.quote(tag)}.zip",
                    "assets": None})
    return out


def assets_of(url: str, tag: str, fetch=None) -> List[dict]:
    """The files of the release ``tag`` from its page on github.com (no API, no limit): [{'name', 'url', 'size' 0}]."""
    import html as H
    import urllib.parse
    ro = repo_of(url)
    if ro is None:
        return []
    q = urllib.parse.quote(tag)
    raw = (fetch or _get)(f"https://github.com/{ro[0]}/{ro[1]}/releases/expanded_assets/{q}")
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    out, seen = [], set()
    for href in re.findall(r'href="([^"]*/releases/download/[^"]+)"', text):
        href = H.unescape(href)
        full = href if href.startswith("http") else "https://github.com" + href
        name = urllib.parse.unquote(full.rsplit("/", 1)[-1])
        if full not in seen:
            seen.add(full)
            out.append({"name": name, "url": full, "size": 0})
    return out


def plausible(v: tuple, current: str) -> bool:
    """A version this program could have: its first number at most one over this one's (v1.0.34 -> v2.x is fine,
    v10.11.26 is a tag of some other kind)."""
    c = version_tuple(current)
    return v is not None and c is not None and v[0] <= c[0] + 1


def feed_release_ok(url: str, rel: dict, fetch=None, prerelease: bool = False) -> bool:
    """For a release read from the feed (which lists every tag, also those with no release or whose release was
    deleted, and does not mark pre-releases): its page is a published release, not a pre-release.  Its files are put
    in ``rel['assets']`` on the way."""
    import urllib.error
    ro = repo_of(url)
    try:
        rel["assets"] = assets_of(url, rel["tag"], fetch)
    except urllib.error.HTTPError as e:
        if e.code == 404:                                    # a tag with no release (or a deleted one)
            return False
        rel["assets"] = []
    except Exception:
        rel["assets"] = []
    if not prerelease and ro is not None:
        import urllib.parse
        try:
            raw = (fetch or _get)(f"https://github.com/{ro[0]}/{ro[1]}/releases/tag/{urllib.parse.quote(rel['tag'])}")
            text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
            if re.search(r">\s*Pre-release\s*<", text):
                rel["prerelease"] = True
                return False
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
        except Exception:
            pass
    return True


def newest(url: str, current: str, fetch=None, prerelease: bool = False) -> Optional[dict]:
    """The highest release newer than ``current`` (pre-releases only if ``prerelease``), or None.  Its 'changes':
    [(tag, date, notes as plain text)] of every release newer than ``current`` that has notes, newest first - what
    changed since this version, also when several were skipped.  Tags that cannot be a version of this program
    (v10.11.26) are left out; read from the feed, each is looked up on its page (gone, or a pre-release: left out)."""
    newer = []
    for r in releases(url, fetch):
        if r["prerelease"] and not prerelease:
            continue
        v = version_tuple(r["tag"]) or version_tuple(r["name"])
        if v is None or not is_newer(".".join(map(str, v)), current) or not plausible(v, current):
            continue
        newer.append((v, dict(r)))
    newer.sort(key=lambda x: x[0], reverse=True)
    ok = []
    for v, r in newer:
        if r.get("assets") is None and not feed_release_ok(url, r, fetch, prerelease):
            continue
        ok.append((v, r))
    if not ok:
        return None
    rel = dict(ok[0][1])
    if rel.get("assets") is None:
        rel["assets"] = []
    rel["name"] = latin1_text(rel.get("name", ""))           # (shown in the notice: the font draws Latin-1 only)
    rel["changes"] = [(r["tag"], r["date"], plain_notes(r["notes"])) for _v, r in ok if plain_notes(r["notes"])]
    return rel


def plain_notes(md: str) -> str:
    """The notes of a release (GitHub Markdown) as plain text to show: bullets as "-", no #, **, `, links or pictures,
    no HTML comments, no empty lines in a row."""
    text = re.sub(r"<!--.*?-->", "", str(md or "").replace("\r\n", "\n").replace("\r", "\n"), flags=re.S)
    out = []
    for line in text.split("\n"):
        ln = line.rstrip()
        ln = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", ln)                # pictures
        ln = re.sub(r"\[([^\]]+)\]\(([^)]*)\)", r"\1", ln)         # [text](link) -> text
        ln = re.sub(r"<[^>]+>", "", ln)                             # html tags
        ln = re.sub(r"^\s{0,3}#{1,6}\s*", "", ln)                  # headings
        m = re.match(r"^(\s*)(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.*)$", ln)
        if m:                                                    # bullets / numbered / task lists
            ln = "  " * (len(m.group(1).expandtabs(4)) // 2) + "- " + m.group(2)
        ln = re.sub(r"(\*\*|__)(.+?)\1", r"\2", ln)
        ln = re.sub(r"(?<![\w*])[*_](\S.*?\S|\S)[*_](?![\w*])", r"\1", ln)
        ln = ln.replace("`", "")
        if re.fullmatch(r"\s*([-*_])\s*(\1\s*){2,}", ln):            # --- rules
            ln = ""
        if not ln.strip() and (not out or not out[-1].strip()):
            continue
        out.append(ln)
    while out and not out[-1].strip():
        out.pop()
    return latin1_text("\n".join(out))


# the editor's font draws only Latin-1 (accents and n with tilde included): anything else showed as "?"
_ASCII_FOR = {"\u2022": "-", "\u25e6": "-", "\u25aa": "-", "\u25cf": "-", "\u2023": "-", "\u2043": "-", "\u2013": "-",
              "\u2014": "-", "\u2212": "-", "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2018": "'", "\u2019": "'",
              "\u2026": "...", "\u2192": "->", "\u2190": "<-", "\u00a0": " "}


def latin1_text(text: str) -> str:
    """``text`` with what the editor's font cannot draw changed to its plain look (bullets and dashes to "-", curly
    quotes to straight ones, the ellipsis to "...") or left out (emoji and the like)."""
    out = []
    for ch in str(text):
        if ch in _ASCII_FOR:
            out.append(_ASCII_FOR[ch])
        elif ord(ch) <= 255:
            out.append(ch)
    return "".join(out)


def install_kind() -> str:
    """How this program runs: 'exe' (VToyEditor.exe), 'portable' (its own Python, in the folder ``runtime`` next to
    run_editor.py) or 'source' (an installed Python)."""
    if getattr(sys, "frozen", False):
        return "exe"
    if os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))) == \
            os.path.normcase(os.path.join(program_dir(), "runtime")):
        return "portable"
    return "source"


def asset_kind(name: str) -> str:
    """What a file of a release holds, by its name: 'portable', 'source' (github / source in the name) or 'exe'."""
    n = name.lower()
    if "portable" in n:
        return "portable"
    return "source" if re.search(r"github|source|(?<![a-z])src(?![a-z])", n) else "exe"


def pick_asset(rel: dict, kind: Optional[str] = None) -> Optional[dict]:
    """The file of a release to download for this ``kind`` of program (install_kind): the .exe takes the .zip or .7z with
    'win' / 'exe' / 'editor' in the name first; the portable one takes the portable .zip, else the code (its Python
    stays); the code takes the code.  A release with only another kind of file is not mixed with this one: None."""
    kind = kind or install_kind()
    zips = [a for a in rel.get("assets", []) if a["name"].lower().endswith(ARCHIVES) and a["url"]]
    zips.sort(key=lambda a: (not any(k in a["name"].lower() for k in ("win", "exe", "editor")), a["name"]))
    for want in {"exe": ("exe",), "portable": ("portable", "source")}.get(kind, ("source",)):
        for a in zips:
            if asset_kind(a["name"]) == want:
                return a
    if rel.get("zipball") and (kind != "exe" or not zips):
        return {"name": f"source-{rel['tag']}.zip", "url": rel["zipball"], "size": 0}
    return None


def program_dir() -> str:
    """The folder of the program: the .exe's when frozen, else the one with run_editor.py."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def target_dir(base: str, rel: dict, url: str) -> str:
    """A new folder in ``base`` for the release (``VToyEditorPlus-v1.0.16``, ``-2`` ... if that one exists)."""
    ro = repo_of(url)
    stem = re.sub(r'[<>:"/\\|?*\s]+', "_", f"{ro[1] if ro else 'VToyEditorPlus'}-{rel.get('tag') or 'new'}")
    d, k = os.path.join(base, stem), 2
    while os.path.exists(d):
        d, k = os.path.join(base, f"{stem}-{k}"), k + 1
    return d


def staging_dir(base: str) -> str:
    """The folder next to the program a release is unpacked into (emptied first)."""
    import shutil
    d = os.path.join(base, STAGING)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
    return d


def program_files(folder: str, kind: Optional[str] = None) -> bool:
    """True if ``folder`` holds at its top what can replace this ``kind`` of program (install_kind): VToyEditor.exe for
    the .exe, run_editor.py + vtoy for the other two."""
    if (kind or install_kind()) == "exe":
        return os.path.isfile(os.path.join(folder, "VToyEditor.exe"))
    return os.path.isfile(os.path.join(folder, "run_editor.py")) and os.path.isdir(os.path.join(folder, "vtoy"))


def _flatten(dest: str) -> None:
    """One top folder that holds everything (GitHub's source zips, "VToyEditor/..." archives): its files moved up."""
    import shutil
    items = os.listdir(dest)
    if len(items) != 1 or not os.path.isdir(os.path.join(dest, items[0])):
        return
    top = os.path.join(dest, items[0])
    tmp = top + "__up"
    os.rename(top, tmp)
    for n in os.listdir(tmp):
        shutil.move(os.path.join(tmp, n), os.path.join(dest, n))
    os.rmdir(tmp)


def _files_in(dest: str) -> List[str]:
    root = os.path.realpath(dest)
    out = []
    for r, _d, fs in os.walk(dest):
        for f in fs:
            p = os.path.realpath(os.path.join(r, f))
            if not p.startswith(root + os.sep):                 # (a link out of the folder: not ours)
                raise ValueError(f"the archive writes outside its folder: {f}")
            out.append(p)
    return sorted(out)


def _extract_zip(path: str, dest: str) -> None:
    root = os.path.realpath(dest)
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            n = info.filename.replace("\\", "/")
            if n.endswith("/") or ".." in n.split("/"):
                continue
            p = os.path.realpath(os.path.join(root, *[s for s in n.split("/") if s not in ("", ".")]))
            if not p.startswith(root + os.sep):
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(info) as src, open(p, "wb") as dst:
                while True:
                    b = src.read(1 << 16)
                    if not b:
                        break
                    dst.write(b)


def seven_zip_tools() -> List[List[str]]:
    """Commands that unpack a .7z here (``{a}`` the archive, ``{d}`` the folder): 7-Zip's 7z.exe, Windows' tar.exe."""
    import shutil
    out = []
    cands = [shutil.which("7z"), shutil.which("7za")]
    for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        if os.environ.get(env):
            cands.append(os.path.join(os.environ[env], "7-Zip", "7z.exe"))
    for c in cands:
        if c and os.path.isfile(c) and [c, "x", "-y", "-o{d}", "{a}"] not in out:
            out.append([c, "x", "-y", "-o{d}", "{a}"])
    if sys.platform == "win32":
        t = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
        if os.path.isfile(t):
            out.append([t, "-xf", "{a}", "-C", "{d}"])
    return out


def _extract_7z(path: str, dest: str, tools=None) -> None:
    errs = []
    try:
        import py7zr                                          # (requirements.txt)
        with py7zr.SevenZipFile(path, "r") as z:
            z.extractall(dest)
        return
    except ImportError:
        errs.append("py7zr is not installed")
    except Exception as e:
        errs.append(f"py7zr: {e}")
    import shutil
    import subprocess
    for cmd in (seven_zip_tools() if tools is None else tools):
        for n in os.listdir(dest):                            # (what a failed try left)
            q = os.path.join(dest, n)
            shutil.rmtree(q, ignore_errors=True) if os.path.isdir(q) else os.remove(q)
        try:
            r = subprocess.run([c.replace("{a}", path).replace("{d}", dest) for c in cmd], capture_output=True,
                               timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0 and os.listdir(dest):
                return
            errs.append(f"{os.path.basename(cmd[0])}: exit {r.returncode}")
        except Exception as e:
            errs.append(f"{os.path.basename(cmd[0])}: {e}")
    raise ValueError("could not unpack the .7z (" + "; ".join(errs) + ") - install 7-Zip or publish a .zip")


def extract(path: str, dest: str, kind: str = "", tools=None) -> List[str]:
    """Unpack the archive ``path`` (.zip or .7z, by ``kind`` or its name) into the new folder ``dest`` (made here;
    nothing outside it is written).  One top folder that holds everything is left out.  The files written."""
    os.makedirs(dest, exist_ok=False)
    kind = (kind or os.path.splitext(path)[1]).lower()
    if kind == ".7z":
        _extract_7z(path, dest, tools)
    elif zipfile.is_zipfile(path):
        _extract_zip(path, dest)
    else:
        raise ValueError("the downloaded file is not a .zip or a .7z")
    _flatten(dest)
    return _files_in(dest)


class Checker:
    """Asks GitHub in a thread.  ``state``: 'idle', 'checking', 'newer' (``release``), 'latest', 'error' (``error``)."""

    def __init__(self, url: str, current: str, fetch=None):
        self.url, self.current, self.fetch = url, current, fetch
        self.state, self.release, self.error = "idle", None, ""
        self.limit_reset = None
        self._t = None

    def start(self) -> "Checker":
        if self.state == "checking":
            return self
        self.state, self.release, self.error = "checking", None, ""

        def work():
            try:
                r = newest(self.url, self.current, self.fetch)
                self.release = r
                self.state = "newer" if r else "latest"
            except Exception as e:                            # (offline, GitHub's rate limit ...)
                self.error = str(e) or e.__class__.__name__
                self.limit_reset = e.reset if isinstance(e, RateLimited) else None
                self.state = "error"
        self._t = threading.Thread(target=work, name="vtoy-update-check", daemon=True)
        self._t.start()
        return self

    def wait(self, timeout: Optional[float] = None) -> str:
        if self._t is not None:
            self._t.join(timeout)
        return self.state


class Downloader:
    """Downloads a release's .zip / .7z and unpacks it into ``_vtoy_update`` next to the program, in a thread.
    ``state``: 'working' (``done`` / ``total`` bytes), 'unpacking', 'done' (``folder``, ``files``, ``replaceable``: it
    is this program - launch_replace can put it in place), 'error' (``error``)."""

    def __init__(self, rel: dict, url: str, base: Optional[str] = None, opener=None, tools=None,
                 kind: Optional[str] = None):
        self.rel, self.url, self.base = rel, url, base or program_dir()
        self.kind = kind or install_kind()
        self.opener = opener or (lambda u: urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": "VToyEditorPlus-update"}), timeout=60))
        self.state, self.done, self.total = "idle", 0, 0
        self.folder, self.files, self.error = "", [], ""
        self.replaceable, self.tools = False, tools
        self._t = None

    def start(self) -> "Downloader":
        if self.state in ("working", "unpacking"):
            return self
        self.state, self.done, self.error = "working", 0, ""

        def work():
            tmp = None
            try:
                a = pick_asset(self.rel, self.kind)
                if a is None:
                    raise ValueError("the release has no .zip for this version of the program (look on its page)")
                self.total = int(a.get("size") or 0)
                kind = ".7z" if a["name"].lower().endswith(".7z") else ".zip"
                fd, tmp = tempfile.mkstemp(suffix=kind, prefix="vtoy-update-")
                with os.fdopen(fd, "wb") as f, self.opener(a["url"]) as r:
                    try:
                        self.total = self.total or int(r.headers.get("Content-Length") or 0)
                    except Exception:
                        pass
                    while True:
                        b = r.read(1 << 16)
                        if not b:
                            break
                        f.write(b)
                        self.done += len(b)
                self.state = "unpacking"
                dest = staging_dir(self.base)
                self.files = extract(tmp, dest, kind, self.tools)
                self.folder = dest
                self.replaceable = program_files(dest, self.kind)
                self.state = "done"
            except Exception as e:
                self.error = str(e) or e.__class__.__name__
                self.state = "error"
            finally:
                if tmp and os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
        self._t = threading.Thread(target=work, name="vtoy-update-download", daemon=True)
        self._t.start()
        return self

    def wait(self, timeout: Optional[float] = None) -> str:
        if self._t is not None:
            self._t.join(timeout)
        return self.state


def open_folder(path: str) -> None:
    """Show ``path`` in the file manager."""
    if sys.platform == "win32":
        os.startfile(path)                                     # noqa: (Windows only)
    else:
        import subprocess
        subprocess.Popen(["xdg-open" if sys.platform != "darwin" else "open", path])


def replace_script(staging: str, prog: str, pid: int, restart: List[str]) -> str:
    """The Windows batch file that puts an unpacked update in place once the editor (process ``pid``) has ended: waits
    for it, copies ``staging`` over ``prog`` (robocopy, retrying files still locked; the settings kept), deletes
    ``staging``, starts ``restart`` and deletes itself.  If the copy fails the window stays open and says where the
    new files are."""
    keep = " ".join(f'"{k}"' for k in KEEP)
    run = " ".join(f'"{a}"' for a in restart)
    return "\r\n".join([
        "@echo off",
        "chcp 65001 >nul",
        "title VToyEditor Plus+ update",
        "echo Updating VToyEditor Plus+ - waiting for the editor to close...",
        f'powershell -NoProfile -NonInteractive -Command "Wait-Process -Id {int(pid)} -ErrorAction SilentlyContinue"',
        "timeout /t 2 /nobreak >nul",
        f'robocopy "{staging}" "{prog}" /E /R:10 /W:1 /XF {keep} /NFL /NDL /NJH /NJS /NP >nul',
        "if %ERRORLEVEL% GEQ 8 goto fail",
        f'rmdir /S /Q "{staging}"',
        f'cd /d "{prog}"',
        f'start "" {run}',
        "goto end",
        ":fail",
        "echo.",
        "echo The new files could not be copied over the program (is it still open, or the folder read-only?).",
        f"echo They are in: {staging}",
        "echo Copy them over the program's folder by hand.",
        "pause",
        ":end",
        '(goto) 2>nul & del "%~f0"',
        ""])


def restart_command(prog: str) -> List[str]:
    """How to start the editor again from ``prog``: its .exe, or Python with run_editor.py."""
    if getattr(sys, "frozen", False):
        return [os.path.join(prog, os.path.basename(sys.executable))]
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.isfile(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    return [exe, os.path.join(prog, "run_editor.py")]


def launch_replace(staging: str, prog: Optional[str] = None, pid: Optional[int] = None) -> str:
    """Start (detached) the script that replaces the program with ``staging`` once this process has ended.  Windows
    only.  The script's path."""
    import subprocess
    prog = prog or program_dir()
    if sys.platform != "win32":
        raise OSError("the program can only replace itself on Windows")
    if not program_files(staging):
        raise ValueError("the release does not hold the program at its top - copy it by hand")
    fd, path = tempfile.mkstemp(suffix=".cmd", prefix="vtoy-update-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:          # (chcp 65001: paths with accents)
        f.write(replace_script(os.path.abspath(staging), os.path.abspath(prog), pid or os.getpid(), restart_command(prog)))
    subprocess.Popen(["cmd", "/c", path], cwd=os.path.dirname(path), close_fds=True,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    return path
