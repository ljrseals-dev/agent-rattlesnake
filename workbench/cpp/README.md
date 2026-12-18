# C++23 Agent Debug Telemetry Workbench

CLI counterpart to the browser WYSIWYG workbench. Same philosophy, same master-prompt schema, same Observe → Assert → Diff → Verify → Commit → Re-log loop, implemented in modern C++23.

## Requirements

- GCC 13+ or Clang 16+ (for `std::format`, `std::expected`, ranges)
- C++23 mode

## Build

```bash
g++ -std=c++23 -O2 agent_debugger.cpp -o agent_debugger
# or
clang++ -std=c++23 -O2 agent_debugger.cpp -o agent_debugger
```

## Run

```bash
./agent_debugger
```

What you will see:

1. Telemetry stream (timestamped events)
2. Findings manifest (~8 findings on the buggy sample, severity-sorted)
3. One mechanical fix applied automatically (unmatched brace)
4. Re-analysis after the fix
5. Full master correction prompt printed to stdout
6. Clean-reference check confirming zero findings on the corrected source

## Project files the analyzer trusts

Embedded in `make_project()`:

- `state.hpp` — provides `State`, `save_state`, `load_state`
- `config.hpp` — provides `kMaxUsers`, `kTimeoutMs`

Any `#include "..."` that does not match these paths is flagged as a hallucination.

## Extending

- Edit the `kBuggySource` / `kCleanSource` constants to test your own code.
- Expand `make_project()` with additional headers and the symbols they export.
- Swap the heuristic detectors for a real parser while keeping the same `Finding` schema and master-prompt generator.
