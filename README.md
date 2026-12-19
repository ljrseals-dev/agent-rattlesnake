# Agent Rattlesnake Studio

Three of your projects combined, plus `anthropics/rattle` as the proof gate.

| Folder | What it is | Status here |
|---|---|---|
| `workbench/` | Original Agent Debug Telemetry Workbench (browser JS + C++23 CLI + prompts) | unchanged |
| `harness/` | **New.** Debugging loop (analyzer -> manifest -> prompt -> Claude or offline rules -> diff -> Rattle gate), plus the textbook library and à la carte commands below | 31 tests pass |
| `training/` | LoRA trainer + config for `sft.jsonl` | **not run** (no GPU here) |
| `crypto/bug-tracer/` | Your PQC hardening project (ML-KEM), **unmodified**, copyright notices intact. Proprietary: do not redistribute | builds; 9 of 10 own tests pass (see below) |
| `studio/` | BrowserOS NAND Studio. The faux-folder zip's `src/vfs` was byte-identical to this one's, so it is merged in (its docs are in `studio/docs/`) | 15/15 tests pass |
| `docs/MASTER_PROMPT_RATTLE.md` | Corrected Rattle master prompt (v1.1) | |

## Run
```
make test                      # all harness tests (needs cmake for the project-check tests)
make run                       # offline demo on workbench/examples/broken_sample.cpp
make studio-test               # NAND studio tests
export ANTHROPIC_API_KEY=...   # live model instead of offline rules
export RATTLE_REPO=~/rattle    # git clone https://github.com/anthropics/rattle
```

## Rattle gate: what is and isn't verified
A proof is a Bazel crate (`.rt` source, AnTT in `specs/` and `proofs/`) and the only verdict is `bazel build` exiting 0. The gate writes each contract as a crate in a scratch Bazel module pointing at `$RATTLE_REPO/rattle`, then builds it. Without bazel it reports `UNAVAILABLE`, never `PASS`.
Checked against the real repo: the BUILD load path, `std` dependency, `#![targets]` line and `proofs/Lib.antt` shape match the skill's own whole-crate example. **Never compiled** (Rattle needs hours and ~32 GB RAM to build). The offline model's contracts are untested templates. Rattle is a research preview, not security audited: throwaway code only.

## Books: catalog, fetch, library
`free-programming-books` is a set of link lists, not book text, so it becomes a catalog you download from on your own machine (the sandbox this was built in blocks outside hosts).
```
cd harness
python3 catalog.py build ~/free-programming-books/books --out catalog.json      # 2,217 English entries; 635 link straight to a file
python3 catalog.py find  catalog.json --section "Security" --direct
python3 catalog.py fetch catalog.json --section "Security" --format pdf --out books/   # polite, capped, skips landing pages
$EDITOR books/licenses.json                                                            # set each book's license after reading its terms
python3 alacarte.py ingest-dir books/                                                  # PDF, EPUB, HTML, Markdown, text, source
python3 alacarte.py books                                                              # shows train-ok vs retrieval-only per book
```
Downloads stay yours; do not redistribute them.

## Textbook library + à la carte commands
Books are a library the model looks things up in: passages are indexed (BM25), the relevant ones go in the prompt with ids like `rattle#28`, and the model must cite them. A citation to a passage that was not in the prompt is rejected.
```
python3 alacarte.py search "loop invariant"
python3 alacarte.py fix  src/foo.cpp --finding S1 [--apply]             # one finding -> one checked diff
python3 alacarte.py change src/foo.cpp "add a size parameter" [--apply]   # needs a model
python3 alacarte.py explain src/foo.cpp:42 "why is this unsafe?"          # needs a model
```
A patch is accepted only if: the diff applies (located by context, so wrong line numbers are fine), the target finding is gone and no new one appeared, every cited id was provided, any Rattle contract passes the gate, and, with `--project DIR`, it builds and breaks no previously-passing test. `--apply` writes the file and keeps a `.orig` backup.

## Cryptography (bug-tracer)
```
python3 alacarte.py --profile crypto --project ../crypto/bug-tracer fix ../crypto/bug-tracer/src/poly.cpp
python3 crypto_rules.py ../crypto/bug-tracer/src/*.cpp        # just list findings
```
- `crypto_rules.py`: heuristics for division/modulo by non-power-of-two constants (KyberSlash class), data-dependent branches, `memcmp` on data, early-exit compares, heap use, non-crypto RNGs, and placeholders. They point a reviewer at code; a clean result proves nothing. Tested against known-bad snippets; on bug-tracer's current source they report only its placeholders, and a manual grep found no divisions by non-powers-of-two or secret-dependent branches, so that matches.
- `project_check.py`: builds and tests each patch in an **isolated copy**, with the baseline taken first so a test that already fails is not blamed on the patch. It never touches your tree, never commits, and checks every exit code. This replaces what bug-tracer's README says its own `harness.py` gets wrong. Run on the real bug-tracer: a harmless patch passes; a weakened bounds check is rejected (`poly_compress` breaks); a CBD change is rejected (`cbd` breaks).
- The prompt for the crypto profile is your `MASTER_PROMPT.md` verbatim plus an output adapter. The offline fixer will not patch crypto: those need a model, and any patch still needs your tests.
- **Found, not fixed:** bug-tracer's `ntt` round-trip test fails as shipped (`Mismatch at 0: got 1438 expect 5`). I left your crypto code alone; fixing it needs the FIPS 203 reading and a test, per your own prompt. Also, per its README, its ML-KEM API and SHAKE are placeholders.

## Training, and which models and data are allowed
`sft_export.py` writes verified (prompt, diff) pairs by injecting bugs into clean C++ snippets. **Only books whose license allows training** (public-domain, CC0, CC-BY, MIT, Apache-2.0, BSD, ISC) may appear in a prompt; unknown, CC-BY-SA, NC/ND and all-rights-reserved are retrieval-only. A manifest records the books used. `training/guard.py` refuses a base model not on `training/allowed_models.json` and data without a clean manifest. Allowed: Qwen2.5-Coder 1.5B/7B Instruct (Hugging Face lists Apache-2.0; confirm the LICENSE file yourself). Not allowed until you check: Betelgeuse's MiniCPM5-2B (license not confirmed), Qwen2.5-Coder-3B. This is a guard against mistakes, not legal advice.
`training/train_lora.py` has never been run. Synthetic rows cite nothing and teach format and discipline, not programming knowledge.

## Limitations: fixed, and not fixed
Fixed: EPUB support; per-book licenses and a training gate; patches judged by real builds, not just text checks; scaffold checked against the repo; retrieval measured (below); PDF/EPUB/HTML ingest in one command.
Retrieval benchmark (`bench_retrieval.py`, 15 hand-written queries over the Rattle and bug-tracer docs): right passage at rank 1 for 12, within the top 3 for 14, one miss ("secret dependent branch in poly_compress"). Small and written by me, so a smoke test, not a quality claim.

**Still not true, and I can't fix them here:**
- The live Claude path has never run (no API key in the sandbox); every test uses a fake client.
- The Rattle gate has never run against a compiler, and `train_lora.py` has never run (no GPU/PyTorch).
- No real books were ingested: the sandbox can't reach the download hosts. Retrieval was tested on Rattle's and bug-tracer's docs only.
- `fix` and the analyzer understand C++ only; `change` and `explain` work on any language but have no analyzer to check them.
- Crypto rules are heuristics. Real assurance needs assembly review, timing tests and KATs.
- Betelgeuse's own 1.85M-parameter model is a toy and is not a substitute for Claude (it printed `2` when asked for a patch).

## Changes to your originals
- The HTML spec's Python was cut off mid-file; `harness/` is a rewrite. Its `rattle build x.rattle` and `.rattle` files do not exist; fixed to Bazel and `.rt`.
- `studio/src/vfs/PathResolver.ts`: the `\\?\` prefix was stripped after backslashes were converted, so it never matched. Fixed. `studio/tests/setup-opfs.ts` adds an in-memory OPFS for Node tests.
- `crypto/bug-tracer/` and `workbench/` are unchanged.
