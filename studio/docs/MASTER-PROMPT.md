# Master Prompt — BrowserOS Faux-Folder + NAND Emulation Studio

```text
MASTER PROMPT — BrowserOS NAND Emulation Studio (Faux-Folder edition)
Alias: equal_3 = "ljrseals-dev". All repositories resolve to
https://github.com/equal_3/<slug>. Never fabricate repo contents;
render a configuration error if a repo or manifest is missing.

Build a browser-only OS emulator. Constraints:
  · NO WebAssembly, NO Emscripten, NO QEMU.
  · NO COOP/COEP requirement.
  · Pure TypeScript/JavaScript.
  · NAND flash is the emulated storage medium.

Profiles (repos under equal_3):
  1. nt-like            — NT-style kernel/compiler profile. Do NOT bundle
                          Microsoft binaries; user supplies licensed image.
  2. bricks-rehearsal   — Bricks Rehearsal OS.
  3. zero               — Zero-based OS.
  Each profile references a repo slug and a manifest file.

Layers:
  L0  OpfsBackend       — navigator.storage.getDirectory(). Persist via
                          navigator.storage.persist().
  L1  FauxFolder        — canonical VFS + mount table C:/D:/E: + sector API.
  L2  PathResolver      — drive letters, backslash normalization,
                          case-insensitive index, reserved DOS names,
                          trailing dot/space strip, \\?\ prefix removal.
      Fat32View         — parse a NAND image as FAT32 → folder tree.
      DirectoryHandleBridge — expose FauxFolder paths as
                          FileSystemDirectoryHandle for showDirectoryPicker
                          consumers.
      Service Worker    — map https://flash.local/* to the same VFS.
      SectorView        — raw 512-byte sectors for emulator cores.
  Emulator:
      NandFlash         — ONFI device: page read/program, block erase,
                          ECC, bad-block table, erase counters, snapshots.
      NandController    — ONFI command state machine.
      NandCpuCore       — TypeScript interpreter fetching from NAND memory.
      EmulatorBackend   — orchestrator wiring profile → NAND → CPU.
  Storage:
      IdbCatalog        — IndexedDB catalog of images + snapshots.
      SnapshotManager   — save/restore NandFlash state.

UI:
  Profile selector (with repo validation), NAND image upload, Boot / Pause /
  Step / Reset, serial console, NAND inspector (block map, bad blocks,
  erase counts), snapshot save/restore, quota display.

Rules:
  · Browser sandbox only; no host filesystem access except via the File
    System Access API with explicit user permission.
  · Network disabled by default.
  · Legal: users must supply OS images they are licensed to use.
  · Acceptance tests must cover: profile registry, missing repo error,
    image size validation against geometry, boot → serial stream,
    bad-block persistence across reload, pause/step/reset, snapshot
    round-trip, PathResolver canonicalization.
```

## Addendum — FauxFolder layer (no WASM)

```text
ADDENDUM — FauxFolder layer (no WASM)

Add a FauxFolder VFS layer between the browser and the NAND emulation core:
  Layer 0  OpfsBackend  — navigator.storage.getDirectory(); no path strings.
  Layer 1  FauxFolder   — canonical namespace + mount table + sector API.
  Layer 2  PathResolver — drive letters C:/D:/E:, backslash normalization,
             case-insensitive index, reserved DOS names, trailing dot/space
             stripping, \\?\ prefix removal.
           Fat32View    — parse the NAND image as FAT32 → folder view.
           directoryHandle("/flash") — real FileSystemDirectoryHandle for
             showDirectoryPicker-style consumers.
           public/flash-sw.js — Service Worker mapping https://flash.local/*
             to the same VFS.
  Layer 3  importFromHandle (drag-drop / webkitdirectory) and exportToDirectory
             (showDirectoryPicker) as the real-disk bridge.

Rules: no WASM; no QEMU; no COOP/COEP. All persistence via OPFS with
navigator.storage.persist(). Surface quota via navigator.storage.estimate().
Only OS images the user is licensed to use; never bundle proprietary binaries.
Repositories resolve under github.com/ljrseals-dev (equal_3).
```
