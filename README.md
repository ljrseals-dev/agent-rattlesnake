# Agent Rattlesnake Studio

Three of your projects combined, plus `anthropics/rattle` as the proof gate.

| Folder | What it is | Status here |
|---|---|---|
| `workbench/` | Original Agent Debug Telemetry Workbench (browser JS + C++23 CLI + prompts) | unchanged |
| `harness/` | **New.** Debugging loop (analyzer -> manifest -> prompt -> Claude or offline rules -> diff -> Rattle gate), plus the textbook library and à la carte commands below | 20 tests pass |
| `training/` | LoRA trainer + config for `sft.jsonl` | **not run** (no GPU here) |
| `studio/` | BrowserOS NAND Studio. The faux-folder zip's `src/vfs` was byte-identical to this one's, so it is merged in (its docs are in `studio/docs/`) | 15/15 tests pass |
| `docs/MASTER_PROMPT_RATTLE.md` | Corrected Rattle master prompt (v1.1) | |

## Run
```
make test                      # harness tests
make run                       # offline demo on workbench/examples/broken_sample.cpp
make studio-test               # NAND studio tests
export ANTHROPIC_API_KEY=...   # live model instead of offline rules
export RATTLE_REPO=~/rattle    # git clone https://github.com/anthropics/rattle
```

## Rattle gate: what is and isn't verified
Per Rattle's own `skills/rattle/SKILL.md`, a proof is a Bazel crate (`.rt` source, AnTT in `specs/` and `proofs/`) and the only verdict is `bazel build` exiting 0. The gate writes each contract as a crate in a scratch Bazel module that points at `$RATTLE_REPO/rattle`, then builds it.
**It has not been run against a real compiler.** Building Rattle takes hours and 32 GB RAM and wasn't done here. Without bazel the gate reports `UNAVAILABLE`, never `PASS`. The offline model's contracts are untested templates. Rattle is a research preview and not security audited: throwaway code only.

## Changes to your originals
- The HTML spec's Python was cut off mid-file; `harness/` is a full rewrite, not a repair.
- The spec used `rattle build x.rattle` and `.rattle` files. Neither exists; fixed to Bazel and `.rt`.
- `studio/src/vfs/PathResolver.ts`: the `\\?\` prefix was stripped after backslashes were already converted, so it never matched. Fixed (that test failed before).
- `studio/tests/setup-opfs.ts`: in-memory OPFS shim so the FAT32 test runs under Node.
- Known and left alone: `tsc --noEmit` reports strict-null errors in `studio/src/nand/`.

## Textbook library + à la carte commands (new)

A model does not learn to fix code by reading a book once, so the books are a **library it looks things up in**:
passages are indexed (BM25, no dependencies), the relevant ones are put in each prompt with ids like `rattle#28`,
and the model must cite them. A citation to a passage that was not in the prompt is rejected.

```
cd harness
python3 alacarte.py ingest rattle ~/rattle/rattle/docs/GUIDE.md ~/rattle/skills/rattle/SKILL.md   # md/txt/rst/html/pdf/source
python3 alacarte.py search "loop invariant"                 # what the model would be shown
python3 alacarte.py fix  src/foo.cpp --finding S1 [--apply]   # one finding -> one checked diff
python3 alacarte.py change src/foo.cpp "add a size parameter to copy_name" [--apply]   # needs a model
python3 alacarte.py explain src/foo.cpp:42 "why is this unsafe?"                       # needs a model
```
A patch is accepted only if: the diff applies (located by context, so wrong line numbers from a model are fine),
the target finding is gone and no new one appeared (C++ files), every cited id was really provided, and any Rattle
contract passes the gate. `--apply` writes the file and keeps a `.orig` backup. Library lives in `~/.agent-rattle/library.json`
(or `AGENT_LIBRARY`). EPUB is not supported; convert to PDF/HTML/Markdown first. PDFs need `pdftotext`.

**Training data:** `python3 harness/sft_export.py --lib lib.json --n 300 --out sft.jsonl` writes verified (prompt, diff) pairs
made by injecting bugs into clean snippets. These are synthetic: they teach format and discipline, not programming
knowledge, and cite nothing. `training/train_lora.py` fine-tunes a model on them; it was never run.

**Betelgeuse as a local model:** `--backend local` with `BETELGEUSE_HOME` set. I built it and ran it for real: given a
finding prompt it printed `2` and whitespace, so every call fell back to the rule fixer. That is the validation doing its job;
the 1.85M-parameter model is a toy and is not a substitute for Claude here.

## Not verified
- The live Claude path (all tests use a fake client; no API key was available).
- The Rattle gate against a real compiler, `training/train_lora.py`, and retrieval quality on real textbooks (tested only on Rattle's docs and a small test book).
