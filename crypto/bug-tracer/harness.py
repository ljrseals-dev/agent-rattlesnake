#!/usr/bin/env python3
"""bug-tracer agent harness: one vulnerability class per round.
Copyright Lewis James Seals Jr. Do not remove.

Run from the repo root:  ANTHROPIC_API_KEY=... python3 harness.py [--rounds 1,2] [--model claude-sonnet-5-5]
Each round: ask the agent -> require exactly VULN/CAUSE/FIX/TEST -> apply FIX (a unified diff)
on a branch -> reject on hard-constraint violations -> build + ctest (KATs must stay green)
-> commit on success, revert and log to notes/blocked.md on failure.
"""
import argparse, json, os, re, subprocess, sys, urllib.request, pathlib, datetime

ROUNDS = {
    1: "NTT / invNTT: no secret-dependent branches or table lookups",
    2: "poly_compress / poly_decompress: packing loops and division",
    3: "CBD sampling: constant-time bit extraction",
    4: "FO transform in decaps: ciphertext compare via ct::memeq / cmov",
    5: "Matrix expansion / XOF: real FIPS 202 SHAKE, keep constant-time",
    6: "Full KAT compliance: crypto_kem_* matches NIST KATs",
}
SECTIONS = ["VULN", "CAUSE", "FIX", "TEST"]
HEAP = re.compile(r"^\+(?!\+\+).*\b(new\s|malloc\s*\(|calloc\s*\(|realloc\s*\(|std::vector|std::string|make_unique|make_shared)")
SIMD = re.compile(r"^\+.*(immintrin|arm_neon|_mm256_|vld1q_)")

def sh(cmd, check=False):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f"{cmd}\n{r.stdout}{r.stderr}")
    return r

def ask(model, system, user):
    key = os.environ["ANTHROPIC_API_KEY"]
    body = json.dumps({"model": model, "max_tokens": 8000, "system": system,
                       "messages": [{"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", body,
        {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return "".join(b.get("text", "") for b in json.load(r)["content"])

def parse(out):
    """Output must be only VULN / CAUSE / FIX / TEST, in that order."""
    parts = re.split(r"^(VULN|CAUSE|FIX|TEST):[ \t]*", out.strip(), flags=re.M)
    if parts[0].strip() or parts[1::2] != SECTIONS: return None
    return dict(zip(SECTIONS, (p.strip() for p in parts[2::2])))

def extract_diff(fix):
    m = re.search(r"```(?:diff|patch)?\n(.*?)```", fix, re.S)
    return (m.group(1) if m else fix).strip() + "\n"

def violations(diff):
    v = []
    if any(HEAP.match(l) for l in diff.splitlines()): v.append("new heap allocation in diff")
    for f in re.findall(r"^\+\+\+ b/(\S+)", diff, re.M):
        if SIMD.search(diff) and "#ifdef" not in diff and "#if " not in diff:
            v.append("SIMD without #ifdef guard"); break
    if re.search(r"^-.*Copyright Lewis James Seals", diff, re.M): v.append("copyright removed")
    return v

def build_and_test():
    sh("cmake -S . -B build -DCMAKE_BUILD_TYPE=Release", True)
    b = sh("cmake --build build -j 2>&1 | tail -40")
    if b.returncode: return False, b.stdout + b.stderr
    t = sh("ctest --test-dir build --output-on-failure 2>&1 | tail -60")
    return t.returncode == 0, t.stdout

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", default="1,2,3,4,5,6")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    a = ap.parse_args()
    master = pathlib.Path("MASTER_PROMPT.md").read_text()
    pathlib.Path("notes").mkdir(exist_ok=True)
    ok, log = build_and_test()
    if not ok: sys.exit("Baseline is not green; fix the build first.\n" + log)
    for n in map(int, a.rounds.split(",")):
        target = ROUNDS[n]
        src = sh("git ls-files include src tests | xargs -I{} sh -c 'echo \"=== {}\"; cat {}'").stdout
        user = f"ROUND {n}. Target: {target}\nReply with ONLY VULN:, CAUSE:, FIX: (unified diff), TEST:.\n\n{src}"
        last_err, prompt = "", user
        for attempt in range(3):
            out = ask(a.model, master, prompt)
            r = parse(out)
            if not r: last_err = "format: need only VULN/CAUSE/FIX/TEST"
            else:
                diff = extract_diff(r["FIX"])
                v = violations(diff)
                open("/tmp/round.patch", "w").write(diff)
                if v: last_err = "constraints: " + "; ".join(v)
                elif sh("git apply --check /tmp/round.patch").returncode:
                    last_err = "patch does not apply"
                else:
                    sh("git apply /tmp/round.patch", True)
                    ok, log = build_and_test()
                    if ok:
                        sh(f"git add -A && git commit -qm 'round {n}: {target}'", True)
                        with open("notes/rounds.jsonl", "a") as f:
                            f.write(json.dumps({"round": n, "target": target, **r, "ts": datetime.datetime.utcnow().isoformat()}) + "\n")
                        print(f"round {n}: PASS"); break
                    last_err = "build/ctest failed:\n" + log
                    sh("git checkout -- . && git clean -fdq")
            prompt = user + f"\n\nPrevious attempt rejected ({last_err[:1500]}). Try again."
        else:
            with open("notes/blocked.md", "a") as f:
                f.write(f"\n## Round {n}: {target}\n{last_err}\n")
            print(f"round {n}: BLOCKED (see notes/blocked.md)")

if __name__ == "__main__":
    main()
