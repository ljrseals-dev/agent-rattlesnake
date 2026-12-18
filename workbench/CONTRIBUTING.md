# Contributing

This project is intentionally small and dependency-free.

## Design invariants (do not break)

1. **Evidence-bound findings** — every finding must carry a line number and a quoted evidence line.
2. **One finding → one minimal diff** — the master prompt and the UI both enforce this.
3. **Mechanical fixes only for auto-apply** — only reversible, purely syntactic fixes (`remove-line`, `remove-char`, `append-closers`) may be applied automatically.
4. **Same schema across languages** — JS and C++ surfaces share the same category names, severity ranks, and master-prompt laws so agents can switch without re-training.
5. **Single-file browser workbench** — `js/index.html` must remain openable with zero build step and zero network dependency.

## Adding detectors

- Prefer adding a new pattern inside the existing `analyze` / `analyze()` functions rather than a new framework.
- Keep the finding object shape stable:
  - `id`, `category`, `severity`, `line`, `col`, `message`, `evidence`, optional `fix` / `fix_kind`.
- After any change, load `examples/broken_sample.js` (or run the C++ CLI) and confirm the expected findings still appear.

## Swapping in a real parser

The current detectors are reference heuristics. A production upgrade path:

1. Replace the body of `analyze` / `analyze()` with calls to a real parser (Acorn, TypeScript compiler API, tree-sitter, Clang AST).
2. Keep the same finding schema and the same telemetry + master-prompt layers.
3. The UI and the agent loop remain unchanged.

## Pull requests

- Keep the browser workbench single-file.
- Keep the C++ binary dependency-free (standard library only).
- Update `examples/` if you change detector behavior.
- Update `philosophy/DEBUGGING_PHILOSOPHY.md` if you change the meaning of a category.
