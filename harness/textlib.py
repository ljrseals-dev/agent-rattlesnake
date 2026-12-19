#!/usr/bin/env python3
"""textlib.py — a searchable library of coding textbooks, with citations.

A model does not learn to fix code by reading a book once. What works is letting it *look up*
the right passage for the task in front of it and quote it. This module ingests books, splits
them into passages that respect headings and code fences, indexes them with BM25, and returns
passages with stable ids ("rattle-guide#12") that prompts can cite and tests can check.

No third-party dependencies. PDFs need the `pdftotext` tool (poppler-utils) or `pypdf`.

    python3 textlib.py ingest GUIDE.md REFERENCE.md --name rattle --lib lib.json
    python3 textlib.py search "loop invariant" --lib lib.json -k 3
"""
from __future__ import annotations

import argparse
import html.parser
import json
import math
import re
import shutil
import subprocess
import sys
import urllib.parse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

TEXT_EXT = {".md", ".markdown", ".txt", ".rst", ".adoc", ".rs", ".rt", ".antt", ".py", ".c", ".h",
            ".cpp", ".hpp", ".cc", ".js", ".ts", ".java", ".go", ".lean", ".v", ".tex"}
MAX_CHARS = 1800   # target passage size
MIN_CHARS = 200    # merge anything smaller into its neighbour


# Licenses that allow using a book's text in model-training data. Anything else, including
# UNKNOWN, is retrieval-only. cc-by-sa and the NC/ND licenses are deliberately NOT here:
# whether share-alike reaches a trained model is unsettled, and NC/ND forbid it outright.
TRAIN_OK = {"public-domain", "cc0", "cc-by", "mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "isc"}


def norm_license(x: str | None) -> str:
    return re.sub(r"[\s_]+", "-", (x or "unknown").strip().lower())


@dataclass
class Passage:
    id: str          # "<book>#<n>"
    book: str
    source: str      # file the text came from
    heading: str     # heading path, e.g. "Loops > Invariants"
    line: int        # first line in the source (1-based; page for PDFs is not tracked)
    text: str


# ---------------------------------------------------------------- loading
class _Strip(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(); self.out: list[str] = []; self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.skip += 1
        if tag in ("h1", "h2", "h3", "h4"): self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("p", "div", "br", "li", "pre", "tr"): self.out.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.skip = max(0, self.skip - 1)
    def handle_data(self, d):
        if not self.skip: self.out.append(d)


def load_epub(path: Path) -> str:
    """EPUB = zip of XHTML in spine order. Headings become Markdown headings; images are dropped."""
    import posixpath
    import xml.etree.ElementTree as ET
    import zipfile
    with zipfile.ZipFile(path) as z:
        ns = {"c": "urn:oasis:names:tc:opendocument:xmlns:container", "o": "http://www.idpf.org/2007/opf"}
        opf = ET.fromstring(z.read("META-INF/container.xml")).find(".//c:rootfile", ns).get("full-path")
        root = ET.fromstring(z.read(opf)); base = posixpath.dirname(opf)
        manifest = {i.get("id"): i.get("href") for i in root.findall(".//o:manifest/o:item", ns)}
        order = [manifest[r.get("idref")] for r in root.findall(".//o:spine/o:itemref", ns) if r.get("idref") in manifest]
        parts = []
        for href in order:
            name = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(href.split("#")[0])))
            if name in z.namelist():
                st = _Strip(); st.feed(z.read(name).decode("utf-8", "replace")); parts.append("".join(st.out))
    return "\n\n".join(parts)


def load_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        if shutil.which("pdftotext"):
            r = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout
        try:
            from pypdf import PdfReader  # type: ignore
            return "\n\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
        except ImportError:
            raise SystemExit(f"cannot read {path}: install poppler-utils (pdftotext) or pypdf")
    if ext == ".epub":
        return load_epub(path)
    if ext in (".html", ".htm"):
        s = _Strip(); s.feed(path.read_text(errors="replace")); return "".join(s.out)
    if ext in TEXT_EXT or ext == "":
        return path.read_text(errors="replace")
    raise SystemExit(f"unsupported file type {ext!r}: {path} (convert to .md/.txt/.pdf/.html; EPUB is not supported)")


# ---------------------------------------------------------------- chunking
HEAD = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


def chunk(book: str, source: str, text: str) -> list[Passage]:
    """Split on headings; never split inside a ``` fence; pack paragraphs up to MAX_CHARS."""
    lines = text.split("\n")
    sections: list[tuple[str, int, list[str]]] = []   # (heading path, first line, lines)
    path: list[tuple[int, str]] = []
    cur: list[str] = []; start = 1; head = ""; in_fence = False
    for n, l in enumerate(lines, 1):
        if l.lstrip().startswith("```"):
            in_fence = not in_fence
        m = HEAD.match(l) if not in_fence else None
        if m:
            if any(x.strip() for x in cur):
                sections.append((head, start, cur))
            lvl, title = len(m.group(1)), m.group(2)
            path = [p for p in path if p[0] < lvl] + [(lvl, title)]
            head, cur, start = " > ".join(t for _, t in path), [l], n
        else:
            cur.append(l)
    if any(x.strip() for x in cur):
        sections.append((head, start, cur))

    out: list[Passage] = []
    for head, first, body in sections:
        # blocks = paragraphs or whole fences
        blocks: list[tuple[int, str]] = []
        buf: list[str] = []; bstart = first; fence = False
        for k, l in enumerate(body):
            if l.lstrip().startswith("```"):
                fence = not fence
            buf.append(l)
            if not fence and (not l.strip() or l.lstrip().startswith("```")):
                if any(x.strip() for x in buf):
                    blocks.append((bstart, "\n".join(buf).strip("\n")))
                buf, bstart = [], first + k + 1
        if any(x.strip() for x in buf):
            blocks.append((bstart, "\n".join(buf).strip("\n")))
        piece: list[str] = []; pstart = first; size = 0
        for bl, bt in blocks:
            if piece and size + len(bt) > MAX_CHARS:
                out.append(_mk(book, source, head, pstart, piece, len(out)))
                piece, size = [], 0
            if not piece:
                pstart = bl
            piece.append(bt); size += len(bt) + 2
        if piece:
            out.append(_mk(book, source, head, pstart, piece, len(out)))
    # merge tiny passages into the previous one from the same book (keeps context)
    merged: list[Passage] = []
    for p in out:
        if merged and len(p.text) < MIN_CHARS and merged[-1].source == p.source \
                and len(merged[-1].text) + len(p.text) < MAX_CHARS * 1.3:
            merged[-1].text += "\n\n" + p.text
        else:
            merged.append(p)
    for i, p in enumerate(merged):
        p.id = f"{book}#{i}"
    return merged


def _mk(book, source, head, line, piece, n):
    return Passage(f"{book}#{n}", book, source, head or "(top)", line, "\n\n".join(piece))


# ---------------------------------------------------------------- index (BM25)
_ID = re.compile(r"[A-Za-z][A-Za-z0-9]*|[0-9]+|[≡≤≥∷⊎×→↔]")


def tokens(s: str) -> list[str]:
    """Lowercased words, with snake_case and camelCase also split so `get_elem?` matches `get elem`."""
    out: list[str] = []
    for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|[≡≤≥∷⊎×→↔]", s):
        low = w.lower()
        out.append(low)
        parts = [p for p in re.split(r"_|(?<=[a-z0-9])(?=[A-Z])", w) if p]
        if len(parts) > 1:
            out += [p.lower() for p in parts]
    return out


class Library:
    K1, B = 1.5, 0.75

    def __init__(self, passages: list[Passage] | None = None) -> None:
        self.passages: list[Passage] = passages or []
        self.meta: dict[str, dict] = {}
        self._build()

    def _build(self) -> None:
        self.tf: list[Counter] = [Counter(tokens(p.heading + " " + p.heading + " " + p.text)) for p in self.passages]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1.0
        self.df: Counter = Counter()
        self.post: dict[str, list[int]] = defaultdict(list)
        for i, c in enumerate(self.tf):
            for t in c:
                self.df[t] += 1; self.post[t].append(i)

    # -- building
    def add_book(self, name: str, files: list[Path], license: str | None = None, url: str | None = None) -> int:
        self.passages = [p for p in self.passages if p.book != name]
        self.meta[name] = {"license": norm_license(license), "url": url or ""}
        n = 0
        for f in files:
            ps = chunk(name, f.name, load_text(f))
            self.passages += ps; n += len(ps)
        # renumber ids per book so they stay dense and stable for a given ingest
        k = 0
        for p in self.passages:
            if p.book == name:
                p.id = f"{name}#{k}"; k += 1
        self._build()
        return n

    # -- querying
    def train_ok(self, book: str) -> bool:
        return self.meta.get(book, {}).get("license", "unknown") in TRAIN_OK

    def search(self, query: str, k: int = 5, book: str | None = None,
               train_only: bool = False) -> list[tuple[float, Passage]]:
        N = len(self.passages)
        scores: Counter = Counter()
        for t in set(tokens(query)):
            if t not in self.df:
                continue
            idf = math.log(1 + (N - self.df[t] + 0.5) / (self.df[t] + 0.5))
            for i in self.post[t]:
                f = self.tf[i][t]
                scores[i] += idf * f * (self.K1 + 1) / (f + self.K1 * (1 - self.B + self.B * self.len[i] / self.avg))
        hits = [(s, self.passages[i]) for i, s in scores.items()
                if book in (None, self.passages[i].book)
                and (not train_only or self.train_ok(self.passages[i].book))]
        hits.sort(key=lambda x: -x[0])
        return hits[:k]

    def get(self, pid: str) -> Passage | None:
        return next((p for p in self.passages if p.id == pid), None)

    # -- persistence
    def save(self, path: Path) -> None:
        path.write_text(json.dumps({"version": 2, "meta": self.meta,
                                    "passages": [asdict(p) for p in self.passages]}))

    @classmethod
    def load(cls, path: Path) -> "Library":
        if not path.exists():
            return cls()
        d = json.loads(path.read_text())
        lib = cls([Passage(**p) for p in d["passages"]])
        lib.meta = d.get("meta", {})     # version-1 files have no meta: every book reads as UNKNOWN license
        return lib

    def books(self) -> dict[str, int]:
        return dict(Counter(p.book for p in self.passages))

    def report(self) -> str:
        rows = [f"{b:30} {n:5} passages  license={self.meta.get(b, {}).get('license', 'unknown'):14} "
                f"{'train-ok' if self.train_ok(b) else 'retrieval-only'}" for b, n in sorted(self.books().items())]
        return "\n".join(rows) or "(empty library)"


def render_reference(hits: list[tuple[float, Passage]], budget: int = 6000) -> str:
    """Format passages for a prompt. Each starts with its id so the model can cite it."""
    out, used = [], 0
    for _, p in hits:
        block = f"[{p.id}] {p.source}:{p.line} — {p.heading}\n{p.text}"
        if used + len(block) > budget and out:
            break
        out.append(block); used += len(block)
    return "\n\n".join(out) if out else "(no matching passages in the library)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ingest", "search", "stats"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--lib", type=Path, default=Path("library.json"))
    ap.add_argument("--name"); ap.add_argument("-k", type=int, default=5); ap.add_argument("--license")
    a = ap.parse_args()
    lib = Library.load(a.lib)
    if a.cmd == "ingest":
        files = [Path(x) for x in a.args]
        name = a.name or files[0].stem
        n = lib.add_book(name, files, a.license); lib.save(a.lib)
        print(f"ingested {n} passages as book {name!r}; library now {lib.books()}")
    elif a.cmd == "search":
        for s, p in lib.search(" ".join(a.args), a.k, a.name):
            print(f"{s:6.2f}  [{p.id}] {p.source}:{p.line} — {p.heading}\n        {p.text[:160].replace(chr(10), ' ')}")
    else:
        print(lib.report())
    return 0


if __name__ == "__main__":
    sys.exit(main())
