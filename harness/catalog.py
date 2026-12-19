#!/usr/bin/env python3
"""catalog.py — turn free-programming-books list files into a catalog, and fetch chosen entries.

The free-programming-books repo is a set of Markdown *link lists*, not book text. This tool:

  build   parse the list files into catalog.json (title, author, url, format, section)
  find    filter the catalog (subject / language / format / regex)
  fetch   download the matching direct-file entries (PDF / EPUB / HTML) to a folder, politely,
          and write a licenses.json template you fill in before anything is used for training

Fetching happens on YOUR machine: the sandbox this was built in blocks outside hosts. Landing pages
(publisher sites that need a click-through) are skipped and listed, never scraped around.
Downloaded books stay yours: do not redistribute them. "Free to read" is not "licensed for training";
see `license` handling in textlib.py and training/allowed_models.json.

    python3 catalog.py build FPB/books --out catalog.json
    python3 catalog.py find  catalog.json --section "Security" --format pdf
    python3 catalog.py fetch catalog.json --section "Security" --format pdf --out books/ --delay 2
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENTRY = re.compile(r"^\s*[*-]\s+\[(?P<title>[^\]]+)\]\((?P<url>[^)\s]+)\)\s*(?:[-–]\s*(?P<rest>.*))?$")
FMT = re.compile(r"\(([A-Za-z0-9 ,/+.-]{2,24})\)")
HEAD = re.compile(r"^(#{2,5})\s+(.*\S)\s*$")
DIRECT_EXT = (".pdf", ".epub", ".html", ".htm", ".md", ".txt")
UA = "agent-rattle-catalog/1.0 (personal study; contact: owner)"


def parse_file(path: Path) -> list[dict]:
    lang = path.stem.replace("free-programming-books-", "") or "en"
    out, trail, pending = [], [], False
    for line in path.read_text(errors="replace").split("\n"):
        h = HEAD.match(line)
        if h:
            lvl = len(h.group(1))
            trail = [t for t in trail if t[0] < lvl] + [(lvl, h.group(2))]
            continue
        m = ENTRY.match(line)
        if not m or m.group("url").startswith("#") or not m.group("url").startswith(("http://", "https://")):
            continue
        rest = m.group("rest") or ""
        fm = FMT.findall(rest)
        fmt = next((f.strip().upper() for f in fm if f.strip().upper() in
                    {"PDF", "HTML", "EPUB", "MOBI", "TXT", "MD", "DJVU", "GIT", "ZIP", "PS", "TEX"}), "")
        author = FMT.sub("", rest)
        author = re.sub(r"\*\(.*?\)\*", "", author).strip(" -–*")
        out.append({
            "title": m.group("title").strip(), "url": m.group("url"), "author": author,
            "format": fmt, "lang": lang, "file": path.name,
            "section": " > ".join(t for _, t in trail[1:]) or (trail[0][1] if trail else ""),
            "in_process": "construction" in rest,
        })
    return out


def build(books_dir: Path, langs: set[str] | None) -> list[dict]:
    rows: list[dict] = []
    for f in sorted(books_dir.glob("free-programming-books-*.md")):
        lang = f.stem.replace("free-programming-books-", "")
        if lang in ("langs", "subjects"):
            lang = "en"
        if langs and lang not in langs:
            continue
        for r in parse_file(f):
            r["lang"] = lang
            rows.append(r)
    seen, uniq = set(), []
    for r in rows:
        if r["url"] in seen:
            continue
        seen.add(r["url"]); r["id"] = f"b{len(uniq):05d}"; uniq.append(r)
    return uniq


def select(rows: list[dict], section=None, fmt=None, lang=None, rx=None, direct=False) -> list[dict]:
    out = []
    for r in rows:
        if section and section.lower() not in r["section"].lower():
            continue
        if fmt and r["format"].lower() != fmt.lower():
            continue
        if lang and r["lang"] != lang:
            continue
        if rx and not re.search(rx, f'{r["title"]} {r["author"]}', re.I):
            continue
        if direct and not is_direct(r):
            continue
        out.append(r)
    return out


def is_direct(r: dict) -> bool:
    path = urllib.parse.urlparse(r["url"]).path.lower()
    return path.endswith(DIRECT_EXT) and r["format"] not in ("GIT", "ZIP")


def slug(r: dict) -> str:
    return re.sub(r"[^a-z0-9]+", "-", r["title"].lower()).strip("-")[:60] or r["id"]


def fetch(rows: list[dict], out: Path, delay: float, max_bytes: int = 200 * 1024 * 1024) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    lic_path = out / "licenses.json"
    lic = json.loads(lic_path.read_text()) if lic_path.exists() else {}
    res = {"ok": [], "skipped_landing_page": [], "failed": []}
    for r in rows:
        if not is_direct(r):
            res["skipped_landing_page"].append(r["url"]); continue
        ext = Path(urllib.parse.urlparse(r["url"]).path).suffix.lower()
        dest = out / f"{slug(r)}{ext}"
        if dest.exists():
            res["ok"].append(dest.name); continue
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp, dest.open("wb") as fh:
                n = 0
                while chunk := resp.read(1 << 16):
                    n += len(chunk)
                    if n > max_bytes:
                        raise ValueError("file larger than limit")
                    fh.write(chunk)
            res["ok"].append(dest.name)
            lic.setdefault(dest.name, {"title": r["title"], "author": r["author"], "url": r["url"],
                                       "license": "UNKNOWN", "note": "set license (e.g. cc-by, cc0, public-domain) after checking the book's own terms"})
        except (urllib.error.URLError, OSError, ValueError) as e:
            dest.unlink(missing_ok=True)
            res["failed"].append(f'{r["url"]}: {e}')
        time.sleep(delay)
    lic_path.write_text(json.dumps(lic, indent=2, ensure_ascii=False))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("books_dir", type=Path); b.add_argument("--out", type=Path, default=Path("catalog.json"))
    b.add_argument("--langs", default="en", help="comma list of language codes, or 'all'")
    for name in ("find", "fetch"):
        s = sub.add_parser(name); s.add_argument("catalog", type=Path)
        s.add_argument("--section"); s.add_argument("--format"); s.add_argument("--lang"); s.add_argument("--match")
        if name == "find":
            s.add_argument("--direct", action="store_true", help="only entries that link straight to a file")
            s.add_argument("--limit", type=int, default=40)
        else:
            s.add_argument("--out", type=Path, default=Path("books")); s.add_argument("--delay", type=float, default=2.0)
            s.add_argument("--max", type=int, default=25, help="safety cap on files per run")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        rows = build(a.books_dir, None if a.langs == "all" else set(a.langs.split(",")))
        a.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
        direct = sum(is_direct(r) for r in rows)
        print(f"{len(rows)} entries ({direct} link straight to a file) -> {a.out}")
        return 0
    rows = json.loads(a.catalog.read_text())
    if a.cmd == "find":
        sel = select(rows, a.section, a.format, a.lang, a.match, a.direct)
        for r in sel[:a.limit]:
            print(f'{r["id"]}  [{r["format"] or "?":4}] {r["title"][:70]} — {r["author"][:30]}  ({r["section"][:40]})')
        print(f"{len(sel)} match" + ("" if len(sel) <= a.limit else f" (showing {a.limit})"))
        return 0
    sel = select(rows, a.section, a.format, a.lang, a.match)
    if len(sel) > a.max:
        print(f"{len(sel)} matches; capped at --max {a.max}. Narrow the filter or raise --max.")
        sel = sel[:a.max]
    res = fetch(sel, a.out, a.delay)
    print(f'downloaded {len(res["ok"])}, skipped {len(res["skipped_landing_page"])} landing pages, failed {len(res["failed"])}')
    for f in res["failed"]:
        print("  failed:", f)
    print(f"Next: edit {a.out}/licenses.json, then `alacarte.py ingest-dir {a.out}`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
