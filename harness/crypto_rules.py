#!/usr/bin/env python3
"""crypto_rules.py — side-channel and hygiene rules for C++ crypto code (ML-KEM style).

These are HEURISTICS over text. They find places a human or model should look; they cannot prove
code is constant-time, and a clean result proves nothing. Real evidence is: assembly review, a
timing harness, and known-answer tests (see bug-tracer's README). Each finding says what to check.

Rules (category "sidechannel" unless noted):
  ct-div        division or modulo by a constant/modulus that is not a power of two (KyberSlash class)
  ct-branch     branch whose condition tests data bits or array elements (review for secrets)
  ct-memcmp     memcmp/strcmp/std::equal on data (compare ciphertexts and tags with a constant-time eq)
  ct-early-exit loop that returns/breaks as soon as two elements differ
  ct-heap       new/malloc/std::vector/std::string in the cryptographic core
  ct-rand       rand()/mt19937/time() used as a randomness source
  placeholder   (incoherence) code that says it is a placeholder/stub, so it is not the standard it names
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_debugger_rattle as h  # noqa: E402

MODULUS_NAMES = re.compile(r"^(Q|q|KYBER_Q|MLKEM_Q|\w*_Q|MOD|MODULUS|mod|p|P)$")
DIV = re.compile(r"(?<![/*<>])(?P<op>[/%])(?P<eq>=?)(?![/*])\s*\(?\s*(?P<rhs>[A-Za-z_]\w*|0x[0-9a-fA-F]+|\d+)")
BRANCH = re.compile(r"\b(if|while)\s*\((?P<c>.*)\)|\?(?P<t>[^:]*):")
HEAP = re.compile(r"\b(new\s+\w|malloc\s*\(|calloc\s*\(|realloc\s*\(|std::vector|std::string|make_unique|make_shared)")
RAND = re.compile(r"\b(rand|srand|random|mt19937|mt19937_64|default_random_engine|random_device)\b\s*[\(<{]?|(?<![\w.])time\s*\(")
CMP = re.compile(r"\b(memcmp|strcmp|strncmp|bcmp)\s*\(|std::equal\s*\(")


def _is_pow2(n: int) -> bool:
    return n > 0 and n & (n - 1) == 0


def analyze_crypto(src: str, filename: str = "") -> list[h.Finding]:
    is_test = "/tests/" in filename or "/benchmarks/" in filename or Path(filename).name.startswith(("test_", "bench_"))
    lines = src.split("\n")
    code = h.strip_code(src).split("\n")
    out: list[h.Finding] = []

    def add(cat, rule, sev, i, col, msg):
        out.append(h.Finding("", cat, rule, sev, i, col, msg, lines[i - 1].strip()))

    for i, l in enumerate(code, 1):
        if l.lstrip().startswith("#"):
            continue
        for m in DIV.finditer(l):
            rhs = m.group("rhs")
            if rhs[0].isdigit():
                n = int(rhs, 0)
                if n == 0 or _is_pow2(n):
                    continue
                why = f"constant {n}"
            elif MODULUS_NAMES.match(rhs):
                why = f"modulus {rhs}"
            else:
                continue   # divisor unknown here; not flagged to keep noise down
            op = "division" if m.group("op") == "/" else "modulo"
            add("sidechannel", "ct-div", "high", i, m.start() + 1,
                f"{op} by non-power-of-two {why}: not guaranteed constant-time (KyberSlash class); "
                "check generated assembly, or use a Barrett/Montgomery multiply with a tested constant")
        if CMP.search(l):
            add("sidechannel", "ct-memcmp", "high", i, CMP.search(l).start() + 1,
                "variable-time comparison: compare secrets/ciphertexts with a constant-time equality")
        if RAND.search(l):
            add("sidechannel", "ct-rand", "high", i, RAND.search(l).start() + 1,
                "not a cryptographic randomness source")
        if not is_test:
            m = HEAP.search(l)
            if m:
                add("sidechannel", "ct-heap", "medium", i, m.start() + 1,
                    "dynamic allocation in the cryptographic core (project rule: none)")
            for b in BRANCH.finditer(l):
                cond = b.group("c") or b.group("t") or ""
                if re.search(r">>\s*\w+\s*\)?\s*&|&\s*1\b", cond) or re.search(r"\w\s*\[[^\]]+\]\s*(==|!=|<|>|<=|>=)", cond):
                    add("sidechannel", "ct-branch", "medium", i, b.start() + 1,
                        "branch on a data bit or array element: if it can depend on a secret, use a mask/select")
            if re.search(r"\bif\s*\(.*\w\s*\[[^\]]+\]\s*(!=|==)", l) and re.search(r"\b(return|break)\b", l + (code[i] if i < len(code) else "")):
                add("sidechannel", "ct-early-exit", "high", i, 1,
                    "returns/breaks at the first difference: running time reveals the position")
    for i, l in enumerate(lines, 1):
        if re.search(r"\b(placeholder|stub|not implemented|TODO|FIXME)\b", l, re.I) and not is_test:
            add("incoherence", "placeholder", "medium", i, 1,
                "placeholder code: this is not the standard it is named after, and must not protect real data")
    seen, uniq = set(), []
    for f in out:
        k = (f.rule, f.line)
        if k not in seen:
            seen.add(k); uniq.append(f)
    uniq.sort(key=lambda f: (h.SEV_ORDER[f.severity], f.line))
    pre = {"sidechannel": "C", "incoherence": "I"}
    cnt: dict[str, int] = {}
    for f in uniq:
        p = pre[f.category]; cnt[p] = cnt.get(p, 0) + 1; f.id = f"{p}{cnt[p]}"
    return uniq


def main() -> int:
    rows = 0
    for p in map(Path, sys.argv[1:]):
        for f in analyze_crypto(p.read_text(), str(p)):
            print(f"{p}:{f.line}: [{f.severity}] {f.id} {f.rule} — {f.message}\n    {f.evidence}"); rows += 1
    print(f"{rows} findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
