# Where templates, styles and scripts live

This document is taken directly from the workbench philosophy and the single-file design.

## Browser workbench (`js/index.html`)

Everything is offline, dependency-free, and runs from a single `.html` file.

### Templates (DOM structure)

- `<header>` — title, iteration counter, findings summary, Load sample / Run pipeline buttons
- `<div class="tabs">` — Workbench / Debugging philosophy / Where things live
- `<main>` — three-pane grid
  - Pane 1: Source editor (`#editor`)
  - Pane 2: Telemetry log stream (`#log`)
  - Pane 3: Findings / Correction manifest (`#findings`)
- `<section class="prompt-pane">` — Master correction prompt generator (`#prompt-out`)
- Tab bodies: `#tab-work`, `#tab-philo`, `#tab-where`

Each pane is a plain DOM region; no framework.

### Styles

Everything lives inside the single `<style>` block at the top of the file.

- `:root` CSS variables define the theme (background, panel, border, foreground, severity colors).
- `.finding` + severity modifiers (`.critical`, `.high`, `.medium`, `.low`) style the correction-manifest cards.
- `.badge.hallucination / .sabotage / .incoherence` color the category chips.
- Log rows use `.level-info / .level-warn / .level-error / .level-ok`.

### Scripts

The single `<script>` block at the bottom is split into five named regions:

1. **Telemetry** — browser-side ring-buffer log server  
   (`log`, `subscribe`, `exportAll`, `clear`, max 5000 records)

2. **Lexical helpers**  
   - `strip()` — removes comments and string contents while preserving length so indices still map to original line numbers  
   - `makeLocator()` — index → `{line, col}`  
   - `lineSnippet()`, `esc()`, `escapeRe()`

3. **Detector engine (`analyze`)**  
   - Brackets / incoherence  
   - Imports (hallucination for unresolved, incoherence for dead)  
   - Undefined calls (hallucination)  
   - Duplicate top-level declarations (incoherence)  
   - State-sabotage patterns + timer-leak check  

4. **Correction applicator (`applyFix`)**  
   Only mechanical, reversible fixes are auto-applied:  
   `remove-line`, `remove-char`, `append-closers`

5. **Master prompt generator (`buildMasterPrompt`)**  
   Turns the current findings manifest + source + iteration into a restartable agent prompt.

**Wiring** — `runPipeline()` ties the editor value, the analyzer, the findings renderer, and the telemetry log together.

### Project allow-list

Edit `getAllowlist()` inside the script to match the real files that exist in your project. Relative imports that do not resolve against this list are reported as hallucinations.

## C++23 CLI (`cpp/agent_debugger.cpp`)

Regions (commented in the source):

| Region | Responsibility |
|--------|----------------|
| R1 Telemetry | Ring-buffer log server + JSON export |
| R2 Project files | Placeholder headers + symbol tables (`make_project`) |
| R3 Sources | Embedded buggy + clean C++23 samples |
| R4 Lexical helpers | `strip_code`, `Locator`, `line_snippet`, `trim`, `numbered_source` |
| R5 Analyzer | Hallucination / sabotage / incoherence detectors |
| R6 Apply fix | Mechanical reversible corrections |
| R7 Master prompt | Restartable agent prompt generator |
| R8 Main | Pipeline orchestration + reporting |

The same finding schema and master-prompt laws are used so a human or an agent can switch between the JS and C++ surfaces without re-learning the discipline.
