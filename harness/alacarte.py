#!/usr/bin/env python3
"""alacarte.py — one-off fixes and changes, backed by a textbook library.

Instead of a long back-and-forth, each command makes ONE small, checked, reviewable patch:

  ingest  BOOK FILES...        add a book (md/txt/rst/html/pdf/source) to the library
  search  QUERY                look up passages (what the model will be shown)
  fix     FILE [--finding ID]  repair one analyzer finding
  change  FILE "instruction"   make one requested edit
  explain FILE[:LINE] [Q]      answer a question about code, citing passages

Every patch is validated before you see it as acceptable:
  1. the diff applies cleanly,
  2. (C++ files) the target finding is gone and no new finding appeared,
  3. every cited passage id really was in the prompt,
  4. a Rattle contract, if one was written, goes through the gate (UNAVAILABLE without bazel).
Nothing is written unless you pass --apply (a .orig backup is kept).

Backends: Claude (ANTHROPIC_API_KEY), the offline rule fixer (`fix` only), or the Betelgeuse
toy model (`--backend local`, BETELGEUSE_HOME). The toy model cannot write valid diffs, so its
output goes through the same validation and falls back to the rules when it fails.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent_debugger_rattle as h  # noqa: E402
from textlib import Library, render_reference  # noqa: E402

DEFAULT_LIB = Path(os.getenv("AGENT_LIBRARY", Path.home() / ".agent-rattle" / "library.json"))
CPP_EXT = {".cpp", ".cc", ".cxx", ".hpp", ".h"}

CHANGE_SYSTEM = """You make ONE requested change to ONE file, as one minimal unified diff.

LAWS
C1 Touch only what the instruction needs. Never reformat or "improve" unrelated lines.
C2 Use only symbols, headers and APIs that appear in the source or in REFERENCE. If one is
   missing, reply exactly `NEED_EVIDENCE: <symbol>` and stop.
C3 Cite the REFERENCE passage ids you relied on in a `CITES:` line (or `CITES: none`).
   Never cite an id that is not in REFERENCE.
C4 Output only the blocks below, no prose outside them.

OUTPUT
### CHANGE
PATCH:
```diff
@@ -<line>,<n> +<line>,<n> @@
 context
-removed
+added
```
CONTRACT:
```rattle
<optional Rattle contract for the changed function; omit the block if not applicable>
```
CITES: <ids or none>

## REFERENCE
<<REFERENCE>>

## SOURCE ({name})
<<SOURCE>>
"""

EXPLAIN_SYSTEM = """You explain code to its owner. Use REFERENCE passages where they apply and cite
their ids in square brackets. If REFERENCE does not cover something, say so plainly instead of
guessing. Be concise.

## REFERENCE
<<REFERENCE>>

## SOURCE ({name})
<<SOURCE>>
"""


@dataclass
class Outcome:
    ok: bool
    summary: str
    diff: str = ""
    new_src: str = ""
    cites: list[str] = field(default_factory=list)
    gate: str = "n/a"
    project: str = ""
    problems: list[str] = field(default_factory=list)
    passages: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- shared validation
def keyset(findings) -> dict:
    out: dict = {}
    for f in findings:
        k = (f.rule, f.message)
        out[k] = out.get(k, 0) + 1
    return out


def check_cites(reply: str, shown: set[str]) -> tuple[list[str], list[str]]:
    m = re.search(r"^CITES:\s*(.*)$", reply, re.M)
    if not m or m.group(1).strip().lower() in ("none", ""):
        return [], []
    ids = re.findall(r"[\w.-]+#\d+", m.group(1))
    return ids, [i for i in ids if i not in shown]


def validate(path: Path, src: str, reply: str, shown: set[str], target: h.Finding | None,
             gate: h.RattleGate, tag: str, analyzer=None, project=None, rel: str | None = None) -> Outcome:
    analyzer = analyzer or h.analyze
    o = Outcome(False, "", passages=sorted(shown))
    if reply.lstrip().startswith(("NEED_EVIDENCE", "ESCALATE")):
        o.summary = reply.strip().split("\n")[0]; return o
    diff = h.parse_block(reply, "diff")
    if not diff:
        o.problems.append("reply has no ```diff block"); o.summary = "no diff"; return o
    try:
        new = h.apply_unified_diff(src, diff)
    except ValueError as e:
        o.problems.append(f"diff does not apply: {e}"); o.summary = "diff rejected"; return o
    if new == src:
        o.problems.append("diff changes nothing"); o.summary = "empty patch"; return o
    o.diff, o.new_src = diff, new
    o.cites, bad = check_cites(reply, shown)
    if bad:
        o.problems.append(f"cites passages that were not provided: {bad}")
    if path.suffix in CPP_EXT:
        before, after = keyset(analyzer(src)), keyset(analyzer(new))
        added = {k: v for k, v in after.items() if v > before.get(k, 0)}
        if added:
            o.problems.append("introduces new findings: " + "; ".join(f"{r}: {m}" for (r, m) in added))
        if target and (target.rule, target.message) in after \
                and after[(target.rule, target.message)] >= before[(target.rule, target.message)]:
            o.problems.append(f"target finding {target.id} is still present")
    if project is not None and not o.problems:       # slow: only for patches that passed the cheap checks
        ok, note = project.verify(rel or path.name, new)
        o.project = note
        if not ok:
            o.problems.append("project check: " + note)
    contract = h.parse_block(reply, "rattle")
    if contract and not contract.startswith("NO_CONTRACT"):
        verdict, detail = gate.check(tag, contract)
        o.gate = verdict
        if verdict == "FAIL":
            o.problems.append("Rattle gate rejected the contract:\n" + detail)
    o.ok = not o.problems
    o.summary = "patch validated" if o.ok else "patch rejected"
    return o


# ---------------------------------------------------------------- backends
def local_model(prompt_user: str) -> str:
    """Betelgeuse toy model through its ntk kernel device. Output is untrusted text."""
    home = os.getenv("BETELGEUSE_HOME")
    exe = Path(home) / "bin" / "betelgeuse" if home else None
    if not exe or not exe.exists():
        return ""
    r = subprocess.run([str(exe), "gen", "-t", "0", "-n", "400", prompt_user[-64:]],
                       capture_output=True, text=True, timeout=120)
    return r.stdout if r.returncode == 0 else ""


def pick_reply(backend: str, system: str, user: str, offline_fn, client) -> tuple[str, str]:
    """Returns (reply, backend actually used)."""
    if backend == "local":
        text = local_model(user)
        if h.parse_block(text, "diff"):
            return text, "local"
        if offline_fn:
            return offline_fn(), "rules (local model gave no usable diff)"
        return "", "local (no usable output)"
    if backend == "offline":
        return (offline_fn() if offline_fn else ""), "rules"
    return h.live_model(system, user, client), "claude"


# ---------------------------------------------------------------- commands
def crypto_system(src: str, fs: list, f: h.Finding, reference: str, name: str) -> str:
    """bug-tracer's MASTER_PROMPT (verbatim, copyright line included) + an output adapter."""
    mp = (HERE.parent / "crypto" / "bug-tracer" / "MASTER_PROMPT.md")
    master = mp.read_text() if mp.exists() else "(MASTER_PROMPT.md not found)"
    return (f"{master}\n\n---\n## ADAPTER (this harness)\n"
            "Reply with the four lines VULN/CAUSE/FIX/TEST, then the fix as a ```diff block against the SOURCE below, "
            "then `CITES: <ids or none>`. Cite only ids that appear in REFERENCE. If the evidence is not in the "
            "source or REFERENCE, reply `NEED_EVIDENCE: <what>`. The diff must keep every copyright line, add no heap "
            "allocation, and add or change a test that exposes the defect.\n\n"
            f"## FINDING\n{f.id} {f.rule} line {f.line}: {f.message}\n    {f.evidence}\n\n"
            f"## REFERENCE\n{reference}\n\n## SOURCE ({name})\n{h.numbered(src)}\n")


def cmd_fix(path: Path, finding_id: str | None, lib: Library, backend: str, repo: Path | None,
            work: Path, client=None, profile: str = "default", project=None, rel: str | None = None) -> Outcome:
    src = path.read_text()
    if profile == "crypto":
        import crypto_rules
        analyzer = lambda s: crypto_rules.analyze_crypto(s, str(path))   # noqa: E731
        fs = analyzer(src)
        if not fs:
            return Outcome(True, "no crypto findings (heuristics only: this does not show the code is constant-time)")
        f = next((x for x in fs if x.id == finding_id), None) if finding_id else fs[0]
        if f is None:
            return Outcome(False, f"no finding {finding_id}; have: {', '.join(x.id for x in fs)}")
        hits = lib.search(f"{f.message} {f.rule} constant time side channel", 4)
        shown = {p.id for _, p in hits}
        system = crypto_system(src, fs, f, render_reference(hits), path.name)
        reply, used = pick_reply(backend, system, f"Repair finding {f.id} only.", None, client)
        o = validate(path, src, reply, shown, f, h.RattleGate(repo, work), f"fix_{f.id.lower()}",
                     analyzer=analyzer, project=project, rel=rel)
        o.summary = f"[{used}] {f.id} {f.rule}: {o.summary}"
        return o
    if path.suffix not in CPP_EXT:
        return Outcome(False, f"`fix` uses the C++ analyzer; {path.suffix or 'this file'} is not supported. "
                              f"Use `change` for other languages.")
    fs = h.analyze(src)
    if not fs:
        return Outcome(True, "no findings: nothing to fix")
    f = next((x for x in fs if x.id == finding_id), None) if finding_id else fs[0]
    if f is None:
        return Outcome(False, f"no finding {finding_id}; have: {', '.join(x.id for x in fs)}")
    ref_hits = lib.search(f"{f.message} {h.RULE_QUERY.get(f.rule, '')}", 4)
    shown = {p.id for _, p in ref_hits}
    prompt = h.build_prompt(src, fs, 1, 3, h.load_skills(repo), render_reference(ref_hits))
    reply, used = pick_reply(backend, prompt, f"Repair finding {f.id} only.",
                             lambda: h.offline_model(src, f), client)
    o = validate(path, src, reply, shown, f, h.RattleGate(repo, work), f"fix_{f.id.lower()}")
    o.summary = f"[{used}] {f.id} {f.rule}: {o.summary}"
    return o


def cmd_change(path: Path, instruction: str, lib: Library, backend: str, client=None,
               work: Path = Path(".rattle-work"), repo: Path | None = None) -> Outcome:
    if backend == "offline":
        return Outcome(False, "`change` needs a model: set ANTHROPIC_API_KEY (or --backend local). "
                              "The offline rule fixer only knows analyzer findings.")
    src = path.read_text()
    hits = lib.search(instruction, 4)
    shown = {p.id for _, p in hits}
    system = (CHANGE_SYSTEM.replace("<<REFERENCE>>", render_reference(hits))
              .replace("<<SOURCE>>", h.numbered(src)).replace("{name}", path.name))
    reply, used = pick_reply(backend, system, f"Instruction: {instruction}", None, client)
    o = validate(path, src, reply, shown, None, h.RattleGate(repo, work), "change")
    o.summary = f"[{used}] {o.summary}"
    return o


def cmd_explain(path: Path, line: int | None, question: str, lib: Library, client=None) -> str:
    src = path.read_text()
    lines = src.split("\n")
    focus = "\n".join(lines[max(0, (line or 1) - 6):(line or 1) + 6]) if line else src[:800]
    hits = lib.search(f"{question} {focus}", 4)
    system = (EXPLAIN_SYSTEM.replace("<<REFERENCE>>", render_reference(hits))
              .replace("<<SOURCE>>", h.numbered(src)).replace("{name}", path.name))
    return h.live_model(system, question or f"Explain {path.name}" + (f" around line {line}" if line else ""), client)


# ---------------------------------------------------------------- CLI
def show(o: Outcome) -> None:
    print(("OK   " if o.ok else "FAIL ") + o.summary)
    if o.diff:
        print("\n" + o.diff)
    if o.cites:
        print("\ncites:", ", ".join(o.cites))
    if o.gate != "n/a":
        print("rattle gate:", o.gate)
    if o.project:
        print("project check:", o.project)
    for p in o.problems:
        print("  problem:", p)


def apply_outcome(path: Path, o: Outcome) -> None:
    shutil.copy(path, str(path) + ".orig")
    path.write_text(o.new_src)
    print(f"written {path} (backup {path}.orig)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", type=Path, default=DEFAULT_LIB)
    ap.add_argument("--profile", choices=["default", "crypto"], default="default")
    ap.add_argument("--project", type=Path, help="CMake project root: patches are also built and tested in an isolated copy")
    ap.add_argument("--backend", choices=["claude", "offline", "local"],
                    default="claude" if os.getenv("ANTHROPIC_API_KEY") else "offline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ingest"); s.add_argument("book"); s.add_argument("files", nargs="+", type=Path); s.add_argument("--license", help="e.g. cc-by, mit, public-domain; omitted = UNKNOWN (retrieval-only)")
    s = sub.add_parser("ingest-dir"); s.add_argument("dir", type=Path)
    s = sub.add_parser("search"); s.add_argument("query", nargs="+"); s.add_argument("-k", type=int, default=5)
    s = sub.add_parser("books")
    s = sub.add_parser("fix"); s.add_argument("file", type=Path); s.add_argument("--finding"); s.add_argument("--apply", action="store_true")
    s = sub.add_parser("change"); s.add_argument("file", type=Path); s.add_argument("instruction"); s.add_argument("--apply", action="store_true")
    s = sub.add_parser("explain"); s.add_argument("target"); s.add_argument("question", nargs="*")
    a = ap.parse_args(argv)

    lib = Library.load(a.lib)
    repo = Path(os.environ["RATTLE_REPO"]).resolve() if os.getenv("RATTLE_REPO") else None
    work = Path(os.getenv("WORKDIR", ".rattle-work")).resolve()

    if a.cmd == "ingest":
        n = lib.add_book(a.book, a.files, a.license); a.lib.parent.mkdir(parents=True, exist_ok=True); lib.save(a.lib)
        print(f"ingested {n} passages as {a.book!r} (license={lib.meta[a.book]['license']}); library: {lib.books()}")
    elif a.cmd == "ingest-dir":
        lic = json.loads((a.dir / "licenses.json").read_text()) if (a.dir / "licenses.json").exists() else {}
        total = 0
        for f in sorted(a.dir.iterdir()):
            if f.name == "licenses.json" or not f.is_file():
                continue
            try:
                total += lib.add_book(f.stem, [f], lic.get(f.name, {}).get("license"), lic.get(f.name, {}).get("url"))
            except (SystemExit, Exception) as e:   # one bad file must not stop the batch
                print(f"  skipped {f.name}: {e}")
        a.lib.parent.mkdir(parents=True, exist_ok=True); lib.save(a.lib)
        print(f"ingested {total} passages from {a.dir}\n{lib.report()}")
    elif a.cmd == "books":
        print(lib.report())
    elif a.cmd == "search":
        for sc, p in lib.search(" ".join(a.query), a.k):
            print(f"{sc:6.2f} [{p.id}] {p.source}:{p.line} — {p.heading}\n       {p.text[:200].replace(chr(10), ' ')}")
    elif a.cmd == "fix":
        proj = None
        if a.project:
            from project_check import ProjectCheck
            proj = ProjectCheck(a.project)
        rel = str(a.file.resolve().relative_to(a.project.resolve())) if a.project else None
        o = cmd_fix(a.file, a.finding, lib, a.backend, repo, work, profile=a.profile, project=proj, rel=rel); show(o)
        if a.apply and o.ok and o.new_src:
            apply_outcome(a.file, o)
        return 0 if o.ok else 1
    elif a.cmd == "change":
        o = cmd_change(a.file, a.instruction, lib, a.backend, None, work, repo); show(o)
        if a.apply and o.ok and o.new_src:
            apply_outcome(a.file, o)
        return 0 if o.ok else 1
    elif a.cmd == "explain":
        f, _, ln = a.target.partition(":")
        if a.backend == "offline":
            print("`explain` needs a model: set ANTHROPIC_API_KEY."); return 1
        print(cmd_explain(Path(f), int(ln) if ln else None, " ".join(a.question), lib))
    return 0


if __name__ == "__main__":
    sys.exit(main())
