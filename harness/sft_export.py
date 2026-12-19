#!/usr/bin/env python3
"""sft_export.py — turn verified fixes into supervised fine-tuning data.

Every row is a (prompt, completion) pair where the completion is a diff that was checked:
it applies, clears the target finding and adds no new one. Prompts include the passages the
library retrieves for that finding, so the model sees the format of grounded prompts. Synthetic rows cite nothing (the rules
do not use the passages); real cited examples must come from a model run you have reviewed.

Bugs are injected into clean C++ snippets (mutations), so rows are synthetic: they teach the
format and the discipline, not new programming knowledge. Mix them with real data before use.

    python3 sft_export.py --lib library.json --n 300 --out sft.jsonl
Only books whose license allows training (textlib.TRAIN_OK) can appear in a prompt; a manifest
next to the output records which, and training/guard.py refuses data without one.
Output format matches Betelgeuse's trainer: {"prompt": ..., "completion": ...} per line.
"""
from __future__ import annotations
import argparse, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_debugger_rattle as h
from textlib import Library, render_reference

CLEAN = '''#include "state.hpp"

State load_user(int id) {
    State s;
    s.entries.push_back(std::to_string(id));
    save_state(s);
    return s;
}

int main() {
    auto s = load_user(42);
    return 0;
}
'''
NAMES = ["g_counter", "g_cache", "g_total", "g_hits"]
HEADERS = ["does_not_exist.hpp", "ghost.hpp", "missing_utils.hpp", "legacy.hpp"]


def mutate(rng: random.Random) -> str:
    src = CLEAN.split("\n")
    kinds = rng.sample(["include", "global", "strcpy", "new", "dup", "brace"], rng.randint(1, 3))
    for k in kinds:
        if k == "include":
            src.insert(rng.randint(1, 2), f'#include "{rng.choice(HEADERS)}"')
        elif k == "global":
            n = rng.choice(NAMES)
            src.insert(2, f"int {n} = 0;")
            i = next(j for j, l in enumerate(src) if l.strip() == "State s;")
            src.insert(i + 1, f"    {n}++;")
        elif k == "strcpy":
            src += ["", "void copy_name(char* dst, const char* src) {", "    strcpy(dst, src);", "}"]
        elif k == "new":
            src += ["", "void start() {", "    auto* p = new State;", "    (void)p;", "}"]
        elif k == "dup":
            src += ["", "State load_user(int id) {", "    return State{};", "}"]
        elif k == "brace":
            src.append("}")
    return "\n".join(src)


def rows(lib: Library, n: int, seed: int, used: set):
    rng = random.Random(seed); seen = set()
    skills = "(Rattle skills omitted in training rows)"
    for _ in range(n * 6):
        src = mutate(rng)
        if src in seen:
            continue
        seen.add(src)
        fs = h.analyze(src)
        fs = [f for f in fs if f.rule != "symbol"]
        if not fs:
            continue
        f = fs[0]
        reply = h.offline_model(src, f)
        diff = h.parse_block(reply, "diff")
        if not diff:
            continue
        try:
            new = h.apply_unified_diff(src, diff)
        except ValueError:
            continue
        before, after = {(x.rule, x.message) for x in h.analyze(src)}, {(x.rule, x.message) for x in h.analyze(new)}
        if (f.rule, f.message) in after or (after - before):      # verified: cleared, nothing new
            continue
        hits = lib.search(f"{f.message} {h.RULE_QUERY.get(f.rule, '')}", 3, train_only=True) if lib.passages else []
        used.update(p.book for _, p in hits)
        prompt = h.build_prompt(src, fs, 1, 3, skills, render_reference(hits))
        # The rule-based generator never reads the passages, so claiming a citation would teach the
        # model to cite things it did not use. Synthetic rows therefore always say CITES: none.
        completion = reply.replace("VERIFY:", "CITES: none\nVERIFY:", 1)
        yield {"prompt": prompt + f"\n\nRepair finding {f.id} only.\n\n", "completion": completion}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", type=Path); ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=7); ap.add_argument("--out", type=Path, default=Path("sft.jsonl"))
    a = ap.parse_args()
    lib = Library.load(a.lib) if a.lib else Library()
    cnt, used = 0, set()
    with a.out.open("w") as fh:
        for r in rows(lib, a.n, a.seed, used):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n"); cnt += 1
            if cnt >= a.n:
                break
    man = {"rows": cnt, "seed": a.seed,
           "books_used": {b: {"license": lib.meta.get(b, {}).get("license", "unknown"), "train_ok": lib.train_ok(b)} for b in sorted(used)},
           "excluded_retrieval_only": sorted(b for b in lib.books() if not lib.train_ok(b))}
    a.out.with_suffix(".manifest.json").write_text(json.dumps(man, indent=2))
    print(f"wrote {cnt} verified rows to {a.out}; passages came from {sorted(used) or 'no book'}; "
          f"left out (license does not allow training): {man['excluded_retrieval_only'] or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
