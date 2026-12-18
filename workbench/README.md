# Agent Debug Telemetry & Correction Workbench

A professional **WYSIWYG debugging philosophy** workbench that treats hallucinated, state-sabotaged, and incoherent code as one unified telemetry pipeline. Includes:

- A complete offline browser workbench (single HTML file)
- A C++23 CLI analyzer
- Restartable master correction prompts
- Layman’s philosophy documentation

Built so agentic coding agents become more economical and more profitable through disciplined, evidence-bound correction instead of blind retries.

---

## Philosophy in one paragraph

An agent can fail in three distinct ways: **hallucination** (claims something exists that does not), **state sabotage** (works but damages shared state), and **incoherence** (contradicts itself). Treat each as a separate signal. Every finding must carry a line number and quoted evidence. No patch without a finding. One finding → one minimal diff. After every patch the analyzer re-runs. Same finding surviving three iterations → escalate. Missing symbol → ask for evidence instead of inventing it. That discipline collapses expensive guessing loops into targeted, reviewable patches.

Full write-up: [`philosophy/DEBUGGING_PHILOSOPHY.md`](philosophy/DEBUGGING_PHILOSOPHY.md)

---

## Repository layout

```
agent-debug-telemetry-workbench/
├── README.md
├── LICENSE                          # MIT
├── Makefile
├── CONTRIBUTING.md
├── js/
│   └── index.html                   # Full WYSIWYG workbench (your original code)
├── cpp/
│   ├── agent_debugger.cpp           # C++23 CLI (your original code)
│   └── README.md
├── docs/
│   ├── MASTER_PROMPT_JS.md
│   ├── MASTER_PROMPT_CPP.md
│   └── WHERE_THINGS_LIVE.md         # Exact locations of templates / styles / scripts
├── philosophy/
│   └── DEBUGGING_PHILOSOPHY.md      # Layman’s terms + the loop
├── examples/
│   ├── broken_sample.js
│   ├── clean_sample.js
│   └── broken_sample.cpp
└── scripts/
    ├── serve.sh                     # Local static server
    └── build_cpp.sh
```

---

## Quick start — Browser workbench (your code)

```bash
# Option A: open directly
open js/index.html          # or double-click it

# Option B: local server
make serve                  # → http://localhost:8765/js/index.html
```

1. Click **Load sample** (or paste your own JS).
2. Click **Run pipeline**.
3. Findings appear as cards with category, severity, line, evidence.
4. Click **Apply fix** for mechanical corrections.
5. Click **Generate** to produce a restartable master correction prompt.
6. Copy the prompt into any coding agent to continue the loop.

Edit `getAllowlist()` inside the `<script>` of `js/index.html` to match your real project files.

### Where everything lives inside `index.html`

See [`docs/WHERE_THINGS_LIVE.md`](docs/WHERE_THINGS_LIVE.md) — templates, the single `<style>` block, and the five named script regions (Telemetry, lexical helpers, `analyze`, `applyFix`, `buildMasterPrompt`).

---

## Quick start — C++23 CLI (your code)

```bash
make build-cpp              # or: bash scripts/build_cpp.sh
./cpp/agent_debugger
```

Requirements: GCC 13+ or Clang 16+ (`-std=c++23`).

The CLI runs the same Observe → Assert → Diff → Verify → Commit → Re-log loop against the embedded buggy sample, applies one mechanical fix, re-analyzes, and prints a complete master correction prompt.

---

## Master prompts

Both surfaces generate the same structured, machine-parseable prompt:

- Immutable laws (evidence-bound, one finding → one minimal diff)
- Severity-ordered pipeline (REPRODUCE → CLASSIFY → PATCH → VERIFY → COMMIT)
- Full source under repair + iteration counter
- Telemetry summary

Templates:  
[`docs/MASTER_PROMPT_JS.md`](docs/MASTER_PROMPT_JS.md) · [`docs/MASTER_PROMPT_CPP.md`](docs/MASTER_PROMPT_CPP.md)

---

## Why this makes agents more profitable

Blind retries burn context and money.  
A manifest that says “line 7 calls an undefined function, here is the exact line” turns a 30-turn guessing loop into a single targeted patch. Professional-quality output is the natural by-product of that discipline.

---

## License

MIT — see [LICENSE](LICENSE).
