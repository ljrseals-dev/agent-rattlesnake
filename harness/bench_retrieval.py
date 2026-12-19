#!/usr/bin/env python3
"""bench_retrieval.py — does the library put the right passage in front of the model?

Each case is (query, phrase). A hit at rank k means a phrase occurs in one of the top-k passages.
The cases below were written BEFORE looking at results, from reading the sources; they are few,
so treat the numbers as a smoke test of retrieval, not a measurement of model quality.

    python3 bench_retrieval.py --rattle ~/rattle --bugtracer ../crypto/bug-tracer
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from textlib import Library

CASES = [  # (query, a phrase the right passage contains)
    ("what counts as done when proving a rattle crate", "`bazel build` exits with 0"),
    ("how do I give a loop an invariant", "A loop is named after its `for` variable"),
    ("never pass by weakening a contract", "weakening a contract"),
    ("where does the default tactic go", "default_tactic"),
    ("operators create proof obligations for overflow and out of bounds indices", "Operators need proofs"),
    ("how to depend on rattle from another bazel module", "local_path_override"),
    ("why does ntt round trip test fail", "invntt"),
    ("division by q timing leak in compression", "KyberSlash"),
    ("stack buffer overflow compress d=11 tmp size", "352"),
    ("CBD eta 2 reads wrong number of bytes", "CBD_2"),
    ("harness masks command failures rollback discards work", "mask"),
    ("what does a passing ctest not prove", "does **not** mean"),
    ("secret dependent branch in poly_compress", "branches on the compressed value"),
    ("research note on compression constants F4", "F4"),
    ("which standard defines ML-KEM", "FIPS 203"),
]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rattle", type=Path, required=True)
    ap.add_argument("--bugtracer", type=Path, required=True); a = ap.parse_args()
    L = Library()
    L.add_book("rattle", [a.rattle / "rattle/docs/GUIDE.md", a.rattle / "skills/rattle/SKILL.md", a.rattle / "skills/antt/SKILL.md"], "apache-2.0")
    bt = a.bugtracer
    L.add_book("bugtracer", [bt / "README.md", bt / "notes/audit_2026-11-27.md", bt / "notes/F0-F6_README.md", bt / "docs/REFERENCES.md", bt / "paper/paper.md"], "UNKNOWN")
    hits = {1: 0, 3: 0, 5: 0}
    for q, phrase in CASES:
        res = L.search(q, 5)
        rank = next((i + 1 for i, (_, p) in enumerate(res) if phrase.lower() in p.text.lower()), None)
        for k in hits:
            hits[k] += bool(rank and rank <= k)
        print(f"{'rank ' + str(rank) if rank else 'MISS  '}  {q}")
    n = len(CASES)
    print(f"\n{len(L.passages)} passages | recall@1 {hits[1]}/{n}  @3 {hits[3]}/{n}  @5 {hits[5]}/{n}")

main()
