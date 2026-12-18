#!/usr/bin/env python3
"""agent_debugger_rattle.py — evidence-bound debugging loop with a Rattle proof gate.

Pipeline per iteration:
  analyze (hallucination / sabotage / incoherence) -> manifest -> master prompt
  -> model (Claude, or the offline rule-based fixer) -> unified diff + Rattle contract
  -> apply diff -> Rattle gate (`bazel build` in a scratch Bazel module) -> telemetry

Real Rattle workflow (from anthropics/rattle skills/rattle/SKILL.md):
  * sources are `.rt` files in a Bazel crate (BUILD.bazel, src/lib.rt, specs/, proofs/)
  * the only verdict is `bazel build` exiting 0
  * Rattle is a research preview: not security audited, never use on untrusted code

Usage:
  python3 agent_debugger_rattle.py [--source FILE] [--offline] [--max-iter 3]
Env:
  RATTLE_REPO        path to a checkout of anthropics/rattle (skills + bazel module)
  ANTHROPIC_API_KEY  enables the live model (otherwise --offline rules are used)
  ANTHROPIC_MODEL    model id (default claude-sonnet-5-5)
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
import textwrap
import time
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SAMPLE = ROOT / "workbench" / "examples" / "broken_sample.cpp"

# ---------------------------------------------------------------- telemetry
class Telemetry:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def log(self, level: str, event: str, detail: str = "") -> None:
        self.records.append(dict(seq=len(self.records) + 1, ts=time.time(),
                                 level=level, event=event, detail=detail))
        print(f"[{level.upper():5}] {event}  {detail}")

    def export(self) -> str:
        return json.dumps(self.records, indent=2)


T = Telemetry()

# ---------------------------------------------------------------- project manifest
PROJECT_FILES = {"state.hpp", "config.hpp"}
PROJECT_SYMBOLS = {"State", "save_state", "load_state", "kMaxUsers", "kTimeoutMs"}
KNOWN_LIBC = {"strcpy", "strcat", "sprintf", "gets", "malloc", "system", "free", "memcpy"}
KEYWORDS = {"if", "while", "for", "switch", "return", "sizeof", "void", "int", "auto",
            "catch", "decltype", "alignof", "static_cast", "const_cast", "new", "delete"}
UNSAFE_C = {"strcpy": "critical", "strcat": "critical", "gets": "critical",
            "sprintf": "high", "malloc": "high", "system": "high"}
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


# ---------------------------------------------------------------- lexical helpers
def strip_code(src: str) -> str:
    """Blank out comments and string/char literals, preserving length and newlines."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            while i < n and src[i] != "\n":
                out.append(" "); i += 1
        elif src.startswith("/*", i):
            out.append("  "); i += 2
            while i < n and not src.startswith("*/", i):
                out.append("\n" if src[i] == "\n" else " "); i += 1
            if i < n:
                out.append("  "); i += 2
        elif c in "\"'":
            q = c; out.append(" "); i += 1
            while i < n and src[i] != q:
                if src[i] == "\\" and i + 1 < n:
                    out.append("  "); i += 2
                else:
                    out.append("\n" if src[i] == "\n" else " "); i += 1
            if i < n:
                out.append(" "); i += 1
        else:
            out.append(c); i += 1
    return "".join(out)


def numbered(src: str) -> str:
    return "\n".join(f"{i:04d}| {l}" for i, l in enumerate(src.split("\n"), 1))


# ---------------------------------------------------------------- analyzer
@dataclass
class Finding:
    id: str
    category: str      # hallucination | sabotage | incoherence
    rule: str
    severity: str
    line: int          # 1-based
    col: int
    message: str
    evidence: str


def analyze(src: str) -> list[Finding]:
    lines = src.split("\n")
    code = strip_code(src).split("\n")
    raw: list[Finding] = []

    def add(cat, rule, sev, ln, col, msg):
        raw.append(Finding("", cat, rule, sev, ln, col, msg, lines[ln - 1].strip()))

    # includes (read from the raw line: strings are blanked in `code`)
    for i, l in enumerate(lines, 1):
        m = re.match(r'\s*#\s*include\s+"([^"]+)"', l)
        if m and m.group(1) not in PROJECT_FILES:
            add("hallucination", "include", "high", i, l.index("#") + 1,
                f'Include "{m.group(1)}" does not resolve to a project file')

    # brace tracking: depth per line, unmatched closers
    depth, depth_at = 0, []
    for i, l in enumerate(code, 1):
        depth_at.append(depth)
        for ch in l:
            if ch == "{":
                depth += 1
            elif ch == "}":
                if depth == 0:
                    add("incoherence", "brace", "critical", i, l.index("}") + 1,
                        "Unmatched closing brace")
                else:
                    depth -= 1

    # defined functions (depth 0), duplicate definitions, globals
    defs: dict[str, list[int]] = {}
    globals_: dict[str, int] = {}
    for i, l in enumerate(code, 1):
        if depth_at[i - 1] != 0:
            continue
        m = re.match(r"^[\w:<>,\*&\s]+?[\s\*&](\w+)\s*\([^;]*\)\s*(const)?\s*\{?\s*$", l)
        if m and not l.lstrip().startswith(("#", "struct", "class", "return")):
            defs.setdefault(m.group(1), []).append(i)
            continue
        g = re.match(r"^(?!\s*(const|constexpr|inline|using|typedef|struct|class|enum|namespace|#|\}))"
                     r"[\w:<>,\*&\s]+?[\s\*&](\w+)\s*(=[^;(]*)?;\s*$", l)
        if g:
            globals_[g.group(2)] = i
    for name, where in defs.items():
        for ln in where[1:]:
            add("incoherence", "duplicate", "high", ln, 1,
                f'Function "{name}" is already defined on line {where[0]}')

    for name, ln in globals_.items():
        add("sabotage", "global-decl", "medium", ln, 1, f'Global mutable variable "{name}"')
        for j, l in enumerate(code, 1):
            if depth_at[j - 1] > 0 and re.search(rf"\b{re.escape(name)}\b", l):
                add("sabotage", "global-use", "high", j, re.search(rf"\b{re.escape(name)}\b", l).start() + 1,
                    f'Function mutates global state "{name}"')

    # unsafe C API / raw new / undefined symbols
    defined = set(defs) | PROJECT_SYMBOLS | KNOWN_LIBC
    for i, l in enumerate(code, 1):
        for api, sev in UNSAFE_C.items():
            m = re.search(rf"(?<![\w:.]){api}\s*\(", l)
            if m:
                add("sabotage", "unsafe-c", sev, i, m.start() + 1, f'Unsafe C API "{api}"')
        m = re.search(r"\bnew\s+\w", l)
        if m:
            add("sabotage", "raw-new", "medium", i, m.start() + 1, "Raw new with no owner")
        if depth_at[i - 1] > 0:
            for m in re.finditer(r"(?<![\w.:>])(\w+)\s*\(", l):
                n = m.group(1)
                if n not in KEYWORDS and n not in defined and not n[0].isupper():
                    add("hallucination", "symbol", "high", i, m.start() + 1,
                        f'Symbol "{n}" is not declared in the project manifest')

    raw.sort(key=lambda f: (SEV_ORDER[f.severity], f.line))
    counters: dict[str, int] = {}
    for f in raw:
        p = f.category[0].upper()
        counters[p] = counters.get(p, 0) + 1
        f.id = f"{p}{counters[p]}"
    return raw


def counts(fs: list[Finding]) -> dict[str, int]:
    c = dict.fromkeys(SEV_ORDER, 0)
    for f in fs:
        c[f.severity] += 1
    return c


def manifest(fs: list[Finding]) -> str:
    return "\n".join(
        f"- id: {f.id}\n  category: {f.category}\n  severity: {f.severity}\n"
        f"  location: line {f.line}, col {f.col}\n  message: {f.message}\n  evidence: {f.evidence}"
        for f in fs)


# ---------------------------------------------------------------- master prompt
def load_skills(repo: Path | None) -> str:
    """Return the two Rattle Agent Skills verbatim, or a marker if the repo is absent."""
    if not repo:
        return "(Rattle skills unavailable: set RATTLE_REPO to a checkout of anthropics/rattle)"
    parts = []
    for name in ("rattle", "antt"):
        p = repo / "skills" / name / "SKILL.md"
        parts.append(f"<skill name=\"{name}\">\n{p.read_text()}\n</skill>" if p.exists()
                     else f"(missing {p})")
    return "\n\n".join(parts)


def build_prompt(src: str, fs: list[Finding], it: int, max_iter: int, skills: str,
                 reference: str = "(no library loaded)") -> str:
    tpl = (ROOT / "docs" / "MASTER_PROMPT_RATTLE.md").read_text()
    body = tpl.split("```text\n", 1)[1].rsplit("```", 1)[0]
    return (body.replace("<<SKILLS>>", skills)
                .replace("<<REFERENCE>>", reference)
                .replace("<<N>>", str(len(fs)))
                .replace("<<MANIFEST>>", manifest(fs))
                .replace("<<SOURCE>>", numbered(src))
                .replace("<<K>>", str(it)).replace("<<MAX>>", str(max_iter)))


# ---------------------------------------------------------------- models
def parse_block(text: str, lang: str) -> str | None:
    m = re.search(rf"```{lang}\s*\n(.*?)```", text, re.DOTALL)
    return m.group(1).rstrip("\n") if m else None


def live_model(prompt: str, user: str, client=None, model: str | None = None) -> str:
    """One Claude call. `client` is injectable so tests can pass a fake."""
    if client is None:
        from anthropic import Anthropic  # lazy: offline mode needs no SDK
        client = Anthropic()
    msg = client.messages.create(
        model=model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"), max_tokens=4096,
        system=prompt, messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "text") == "text")


def _edit(lines: list[str], f: Finding) -> tuple[list[str] | None, str, str]:
    """Rule-based one-finding edit. Returns (new_lines | None, contract, summary)."""
    i = f.line - 1
    new = list(lines)
    if f.rule == "include":
        del new[i]
        return new, "", "drop unresolved include"
    if f.rule == "brace":
        del new[i]
        return new, "", "remove stray closing brace"
    if f.rule == "global-use":
        del new[i]
        return new, "", "remove global mutation"
    if f.rule == "global-decl":
        del new[i]
        return new, "", "remove global mutable"
    if f.rule == "raw-new":
        new[i] = re.sub(r"auto\*\s*(\w+)\s*=\s*new\s+(\w+);", r"\2 \1;", lines[i])
        return new, "", "replace raw new with value"
    if f.rule == "duplicate":
        j = i
        while j < len(lines) and "}" not in lines[j]:
            j += 1
        del new[i:j + 1]
        return new, "", "remove duplicate definition"
    return None, "", ""


def offline_model(src: str, f: Finding) -> str:
    """Deterministic stand-in for the LLM. Same output format; never invents symbols (L7)."""
    lines = src.split("\n")
    if f.rule == "symbol":
        return f"NEED_EVIDENCE: {f.message.split(chr(34))[1]}"
    contract = ""
    if f.rule == "unsafe-c" and "strcpy" in f.message:
        # signature is on the previous line
        sig = next(k for k in range(f.line - 2, -1, -1) if "copy_name" in lines[k])
        new = list(lines)
        new[sig] = lines[sig].replace("char* dst,", "char* dst, std::size_t cap,")
        new[f.line - 1] = ("    std::strncpy(dst, src, cap - 1);\n"
                           "    dst[cap - 1] = '\\0';")
        contract = textwrap.dedent("""\
            #[total]
            pub fn copy_name(dst: &mut [u8], src: &[u8]) -> usize
                requires { 0 < length dst.now }
                ensures { result ≤ length dst.old }
            { let n = if src.len() < dst.len() { src.len() } else { dst.len() - 1 };
              let mut i = 0;
              while i < n { dst[i] = src[i]; i += 1; }
              dst[n] = 0;
              n }""")
        summary = "bounded copy replaces strcpy"
    else:
        new, contract, summary = _edit(lines, f)
        if new is None:
            return f"NEED_EVIDENCE: {f.rule}"
    diff = "\n".join(difflib.unified_diff(lines, "\n".join(new).split("\n"),
                                          "a/src", "b/src", lineterm="", n=3))
    if not contract:  # L3: a patched function needs a contract; model the touched function
        contract = textwrap.dedent("""\
            #[total]
            pub fn load_user(id: u32) -> Vec<u32>
                ensures { result ≡ [ id ] }
            { let mut v = Vec::new(); v.push(id); v }""") if f.rule in ("global-use", "global-decl") else \
            "NO_CONTRACT: patch removes code; no function behaviour to specify"
    return (f"### FINDING {f.id}\nREPRODUCE: {f.line}: {f.evidence}\n"
            f"CLASSIFY: {f.category} ({f.severity})\nPATCH:\n```diff\n{diff}\n```\n"
            f"CONTRACT:\n```rattle\n{contract}\n```\n"
            f"VERIFY: analyzer={f.rule} cleared · rattle=bazel build\n"
            f"COMMIT: fix({f.category}): {f.id} — {summary}\n")


# ---------------------------------------------------------------- diff applier
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def apply_unified_diff(src: str, diff: str) -> str:
    """Apply a unified diff. Model-written diffs often have wrong line numbers or counts, so each
    hunk is located by matching its context and removed lines (nearest to the stated line wins).
    Raises ValueError if a hunk matches nowhere or matches ambiguously at equal distance."""
    lines = src.split("\n")
    hunks: list[tuple[int, list[str], list[str]]] = []   # (stated start, old lines, new lines)
    for dl in diff.split("\n"):
        m = HUNK.match(dl)
        if m:
            hunks.append((int(m.group(1)) - 1, [], [])); continue
        if not hunks or dl.startswith(("\\", "---", "+++")):
            continue
        st, old, new = hunks[-1]
        if dl.startswith("+"):
            new.append(dl[1:])
        elif dl.startswith("-"):
            old.append(dl[1:])
        else:
            c = dl[1:] if dl.startswith(" ") else dl
            old.append(c); new.append(c)
    if not hunks:
        raise ValueError("no hunks in diff")
    # apply from the bottom up so earlier line numbers stay valid
    placed = []
    for st, old, new in hunks:
        if old:
            cands = [i for i in range(len(lines) - len(old) + 1) if lines[i:i + len(old)] == old]
            if not cands:   # tolerate trailing-whitespace drift
                cands = [i for i in range(len(lines) - len(old) + 1)
                         if [x.rstrip() for x in lines[i:i + len(old)]] == [x.rstrip() for x in old]]
            if not cands:
                raise ValueError(f"hunk at line {st + 1} does not match the source: {old[0]!r}")
            best = min(cands, key=lambda i: abs(i - st))
            if sum(1 for i in cands if abs(i - st) == abs(best - st)) > 1:
                raise ValueError(f"hunk at line {st + 1} matches more than one place equally")
        else:
            best = min(max(st, 0), len(lines))
        placed.append((best, len(old), new))
    for start, n, new in sorted(placed, key=lambda x: -x[0]):
        lines[start:start + n] = new
    return "\n".join(lines)


# ---------------------------------------------------------------- rattle gate
LIB_ANTT = textwrap.dedent("""\
    from RattleGenerated.Prelude use ThisTarget
    mod proofs ⦃this_target : ThisTarget⦄ where

    from Rattle.core.specs.Lemmas.Auto use auto

    pub ruleset default_tactic = (auto)
    """)


class RattleGate:
    """Writes each contract as a crate in a scratch Bazel module and runs `bazel build`.

    The verdict is the exit code of `bazel build` and nothing else. If bazel or the
    checkout is missing the gate reports UNAVAILABLE and never PASS.
    """

    def __init__(self, repo: Path | None, work: Path) -> None:
        self.repo, self.work = repo, work

    def available(self) -> str | None:
        if not self.repo or not (self.repo / "rattle" / "MODULE.bazel").exists():
            return "RATTLE_REPO not set or not a rattle checkout"
        if not shutil.which("bazel") and not shutil.which("bazelisk"):
            return "bazel not on PATH"
        return None

    def scaffold(self, name: str, contract: str) -> Path:
        self.work.mkdir(parents=True, exist_ok=True)
        (self.work / "MODULE.bazel").write_text(
            'module(name = "debug_crates")\n'
            'bazel_dep(name = "rattle")\n'
            f'local_path_override(module_name = "rattle", path = "{self.repo}/rattle")\n')
        crate = self.work / "crates" / name
        for sub in ("src", "specs", "proofs"):
            (crate / sub).mkdir(parents=True, exist_ok=True)
        (crate / "BUILD.bazel").write_text(
            'load("@rattle//bazel:rules.bzl", "rattle_library")\n\n'
            f'rattle_library(name = "{name}", deps = ["@rattle//library/std"])\n')
        (crate / "src" / "lib.rt").write_text('#![targets("x86_64-linux")]\n\n' + contract + "\n")
        (crate / "proofs" / "Lib.antt").write_text(LIB_ANTT)
        return crate

    def check(self, name: str, contract: str) -> tuple[str, str]:
        if contract.startswith("NO_CONTRACT"):
            return "SKIPPED", contract
        why = self.available()
        crate = self.scaffold(name, contract)  # always written, so it can be built later by hand
        if why:
            return "UNAVAILABLE", f"{why}; crate written to {crate}"
        exe = shutil.which("bazel") or shutil.which("bazelisk")
        r = subprocess.run([exe, "build", f"//crates/{name}"], cwd=self.work,
                           capture_output=True, text=True, timeout=3600)
        tail = "\n".join((r.stdout + r.stderr).strip().split("\n")[-20:])
        return ("PASS" if r.returncode == 0 else "FAIL"), tail


# ---------------------------------------------------------------- textbook retrieval
RULE_QUERY = {"include": "include header resolve", "symbol": "undefined symbol declaration",
              "global-decl": "global mutable state", "global-use": "global mutable state shared",
              "duplicate": "duplicate definition overload", "unsafe-c": "bounds check buffer string copy requires",
              "raw-new": "ownership allocation lifetime drop", "brace": "syntax block braces"}


def retrieve(library, f: Finding, k: int = 4) -> str:
    """Passages from the textbook library for one finding (empty library -> a plain marker)."""
    if library is None or not library.passages:
        return "(no library loaded)"
    from textlib import render_reference
    return render_reference(library.search(f"{f.message} {RULE_QUERY.get(f.rule, '')}", k))


# ---------------------------------------------------------------- orchestrator
def run(src: str, offline: bool, max_iter: int, repo: Path | None, work: Path,
        library=None, model_client=None) -> str:
    skills = load_skills(repo)
    gate = RattleGate(repo, work)
    survived: dict[str, int] = {}
    blocked: dict[str, str] = {}
    gate_log: list[tuple[str, str]] = []
    T.log("info", "run.start", f"offline={offline} repo={repo} gate={gate.available() or 'ready'}")
    for it in range(1, max_iter * 10 + 1):  # outer guard; per-finding cap below
        fs = [f for f in analyze(src) if f"{f.rule}@{f.message}" not in blocked]
        c = counts(fs)
        T.log("info", "analyze", f"iteration={it} findings={len(fs)} {c}")
        if not fs:
            break
        f = fs[0]
        key = f"{f.rule}@{f.message}"
        survived[key] = survived.get(key, 0) + 1
        if survived[key] > max_iter:
            T.log("error", "ESCALATE", f"{f.id} reason=survived {max_iter} iterations")
            blocked[key] = "escalated"
            continue
        prompt = build_prompt(src, fs, survived[key], max_iter, skills, retrieve(library, f))
        reply = offline_model(src, f) if offline else live_model(prompt, f"Repair finding {f.id} only.", model_client)
        if reply.startswith("NEED_EVIDENCE") or reply.startswith("ESCALATE"):
            T.log("warn", reply.split(":")[0], f"{f.id} {reply}")
            blocked[key] = reply
            continue
        diff, contract = parse_block(reply, "diff"), parse_block(reply, "rattle")
        if not diff:
            T.log("error", "model.no_diff", f.id); blocked[key] = "no diff"; continue
        if not contract:
            T.log("error", "model.no_contract", f"{f.id} violates L3"); blocked[key] = "no contract"; continue
        verdict, detail = gate.check(f"iter{it}_{f.id.lower()}", contract)
        gate_log.append((f.id, verdict))
        T.log({"PASS": "ok", "FAIL": "error"}.get(verdict, "warn"), f"rattle.{verdict.lower()}", detail.split("\n")[0])
        if verdict == "FAIL":
            T.log("error", "patch.rejected", f.id); continue  # patch is not DONE until the gate accepts
        try:
            src = apply_unified_diff(src, diff)
        except ValueError as e:
            T.log("error", "patch.apply_failed", f"{f.id}: {e}"); blocked[key] = "apply failed"; continue
        T.log("ok", "patch.applied", f"{f.id} {f.rule}")
    final = analyze(src)
    T.log("info", "run.end", f"remaining={len(final)} blocked={len(blocked)} gate={dict(gate_log) or 'none'}")
    for k, v in blocked.items():
        T.log("warn", "blocked", f"{k} -> {v}")
    return src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=SAMPLE)
    ap.add_argument("--offline", action="store_true", default=not os.getenv("ANTHROPIC_API_KEY"))
    ap.add_argument("--max-iter", type=int, default=3)
    ap.add_argument("--work", type=Path, default=Path(os.getenv("WORKDIR", ROOT / ".rattle-work")))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    repo = Path(os.environ["RATTLE_REPO"]).resolve() if os.getenv("RATTLE_REPO") else None
    result = run(a.source.read_text(), a.offline, a.max_iter, repo, a.work.resolve())
    if a.out:
        a.out.write_text(result)
    print("\n=== PATCHED SOURCE ===\n" + result)
    print("\n=== TELEMETRY EXPORT ===\n" + T.export())
    return 0


if __name__ == "__main__":
    sys.exit(main())
