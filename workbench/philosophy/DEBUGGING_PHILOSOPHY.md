# Debugging Philosophy — Layman's Terms

This workbench exists because agentic coding agents waste money when they treat every failure as “the code is broken.” There are three distinct failure modes. Treat them as separate signals.

## 1. Hallucination

**What it is in plain English**  
The code *claims* something exists that does not.

Examples:
- `import { ghost } from './does-not-exist.js'`
- Calling `fetchUserFromAPI()` when nobody defined it
- Using an API from a library that was never installed

**How the workbench detects it**  
- Resolve every relative import against a project file allow-list (`getAllowlist()` in JS, `make_project()` in C++).
- Build a symbol table from declarations + imports + parameters + builtins.
- Any call to a name that is not in the table is a hallucination.

**Why it matters for cost**  
An agent that invents a missing helper will keep inventing more helpers. One clear finding (“line 7 calls undefined symbol X”) stops the cascade.

## 2. State Sabotage

**What it is in plain English**  
The code *works* but quietly damages shared state.

Examples:
- Writing to `window.__APP_STATE__`
- `localStorage.setItem` without permission
- Starting `setInterval` and never clearing it
- Raw `new` without a matching `delete` (C++)
- Unsafe C APIs (`strcpy`, `malloc`, …)

**How the workbench detects it**  
- An explicit list of side-effect patterns (SABOTAGE_PATTERNS in JS, global-mutation + raw-new + unsafe-API detectors in C++).
- Each match is reported with the exact line and a short label.

**Why it matters for cost**  
Side-effect bugs are intermittent and expensive to bisect. Flagging them early keeps the agent from “fixing” symptoms while the poison remains.

## 3. Incoherence

**What it is in plain English**  
The code contradicts itself.

Examples:
- Unbalanced brackets / braces
- Two top-level functions with the same name
- Imported binding that is never used
- Unreachable or dead structure

**How the workbench detects it**  
- Lexical strip that removes comments and string contents while preserving length → indices still map to original line numbers.
- Bracket stack walk.
- Duplicate top-level declaration check.
- Dead-import check (binding appears only once — the import itself).

## The Loop

```
Observe → Assert → Diff → Verify → Commit → Re-log
```

Rules that make the loop economical:

1. No finding without a line number and quoted evidence.
2. No patch without a finding id.
3. One finding → one minimal diff.
4. After every patch the analyzer re-runs.
5. Same finding survives three iterations → escalate.
6. Needed symbol missing from the manifest → ask for evidence instead of inventing it.

## Why this makes the agent more profitable

Blind retries are the expensive part of agentic coding.  
A manifest that says “line 7 calls an undefined function, here is the line” collapses a 30-turn guessing loop into a single targeted patch.  

The master prompt enforces that discipline. Professional-quality output is the by-product. That is what turns an agent from busy into profitable.

## What is still heuristic

- Undefined-symbol check is conservative (may flag dynamically created names).
- Bracket checker skips string/comment content but is not a full parser.
- Duplicate detection uses a top-level indentation heuristic.

These are *reference detectors*. In production swap them for a real parser (TypeScript compiler API, Acorn, tree-sitter, Clang AST) while keeping the same finding schema, telemetry bus, and master prompt. The philosophy stays identical.
