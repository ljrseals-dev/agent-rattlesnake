# Browser Faux-Folder Mechanisms

**Brute-search results: every browser mechanism that can (or cannot) fake a folder**

This repository documents the complete survey of browser storage and filesystem APIs usable for creating a *faux folder* — a unified virtual filesystem that lets “warm” software (legacy OS images, FAT-aware tools, path-sensitive emulators) run inside a pure browser sandbox.

No WASM, no QEMU, no COOP/COEP required. All code is pure TypeScript / JavaScript.

## Mechanism Survey

| # | Mechanism | Path semantics | Persistence | Sync I/O | Real OS folder | Verdict |
|---|-----------|----------------|-------------|----------|----------------|---------|
| 1 | **OPFS** (`navigator.storage.getDirectory()`) | hierarchical handles; no path strings — must walk | ✅ persistent, sandboxed | ✅ `createSyncAccessHandle()` (worker only) | ❌ | **best backing store** |
| 2 | **File System Access API** (`showDirectoryPicker()`) | real OS path, user-granted | ✅ real disk | ❌ | ✅ | **bridge to real disk** |
| 3 | IndexedDB | key→blob, no hierarchy | ✅ | ❌ async only | ❌ | fallback / block cache |
| 4 | Cache API | URL-keyed | ✅ | ❌ | ❌ | pairs with Service Worker |
| 5 | **Service Worker** fetch intercept | URL path (`flash.local/...`) | depends | n/a | ❌ | **URL view** for URL-fetching warm software |
| 6 | `<input webkitdirectory>` | real folder, one-way | ❌ | ❌ | ✅ | read bulk import |
| 7 | Drag-drop `getAsFileSystemHandle()` | real folder handle | ✅ | ❌ | ✅ | import and export |
| 8 | File / Blob in memory | none | ❌ | n/a | ❌ | transient staging |
| 9 | Storage Foundation API | low-level | ❌ experimental/deprecated | ✅ | ❌ | **dead** |
| 10 | localStorage | string keys | ✅ | ✅ | ❌ | 5 MB cap, unusable |

### Conclusion

No single mechanism is a complete “faux folder”. The working recipe is **layered**:

```
Consumer views:   emulator core (sectors) │ app code (E:\...) │ browser APIs (handle) │ URL fetch
                          ▲                        ▲                    ▲                  ▲
Layer 2:        Fat32View (sectors↔files)   PathResolver        directoryHandle()   SW /flash-sw.js
                          ▲                        ▲                    ▲                  ▲
Layer 1:                            FauxFolder VFS (canonical path map)
                                                  ▲
Layer 0:                    OPFS  ←—mirror—→  File System Access API (real disk folder)
```

## Quirk-Workaround Matrix (“warm software”)

| Quirk warm software expects | Workaround in FauxFolder |
|-----------------------------|--------------------------|
| Drive letters `C:\` `E:\` `D:\` | mount table `C:→/system`, `E:→/flash`, `D:→/data` |
| Backslash separators | `\ → /` normalization |
| FAT is case-insensitive | lowercase index `Map<lower, actual>` |
| `\\?\` long-path prefix | stripped in canonicalization |
| 8.3 short names | synthesize on write (sidecar `.lfn` map) |
| Reserved DOS names `CON` `NUL` `AUX` `PRN` `COM1`… | redirect to `/flash/__reserved__/<NAME>` |
| `\\.\PhysicalDrive0` / raw sector I/O | `sectorRead()` / `sectorWrite()` over the image file |
| Trailing dots/spaces in names | stripped in canonical, preserved in metadata |
| Timestamp clamped to 1980–2107 | clamp on write |
| Symlinks / junctions | redirect map (OPFS can’t do real symlinks) |
| Folder-only API (`showDirectoryPicker`) | `directoryHandle("/flash")` returns a real `FileSystemDirectoryHandle` |
| URL-fetching software | SW serves `https://flash.local/...` from the same VFS |
| Quota surprise | `navigator.storage.persist()` + `estimate()` surfaced in UI |

## Net Result

```
E:\SYSTEM\CONFIG.SYS
/flash/SYSTEM/CONFIG.SYS
https://flash.local/SYSTEM/CONFIG.SYS
directoryHandle("/flash/SYSTEM").getFileHandle("CONFIG.SYS")
sectorRead("/flash/nand.img", 12345)
```

All of the above reach the **same bytes**.

## Repository Layout

```
browser-faux-folder/
├── README.md                 ← this file
├── docs/
│   ├── MECHANISMS.md         ← full mechanism survey
│   ├── QUIRKS.md             ← expanded quirk matrix
│   └── MASTER-PROMPT.md      ← self-contained master prompt
├── public/
│   └── flash-sw.js           ← Service Worker URL view
├── src/
│   └── vfs/
│       ├── OpfsBackend.ts    ← Layer 0
│       ├── PathResolver.ts   ← Layer 2a
│       ├── FauxFolder.ts     ← Layer 1 (the faux folder)
│       ├── Fat32View.ts      ← Layer 2 filesystem view
│       ├── SectorView.ts     ← raw sector API
│       └── DirectoryHandleBridge.ts
└── package.json
```

## Quick Start (concept)

```ts
import { FauxFolder } from "./src/vfs/FauxFolder";
import { Fat32View } from "./src/vfs/Fat32View";

const vfs = new FauxFolder();

// Persist + report quota
await navigator.storage.persist();
const { quota, usage } = await navigator.storage.estimate();

// Service worker URL bridge
navigator.serviceWorker?.register("/flash-sw.js");

// Drag-drop a real folder → faux folder
document.addEventListener("drop", async (e) => {
  e.preventDefault();
  for (const item of e.dataTransfer!.items) {
    const h = await item.getAsFileSystemHandle?.();
    if (h?.kind === "directory") {
      await vfs.importFromHandle(h as FileSystemDirectoryHandle, "/flash");
    }
  }
});

// Filesystem view of a NAND image
const fat = new Fat32View(vfs, "/flash/nand.img");
console.log("root entries:", await fat.listRoot());
```

## Legal / Security Notes

- Browser sandbox only. No host filesystem access except via explicit user permission (`showDirectoryPicker`, drag-drop, `<input webkitdirectory>`).
- OPFS is sandboxed; `navigator.storage.persist()` is recommended.
- Network is off by default; the Service Worker only answers `flash.local`.
- Users must supply only OS / NAND images they are licensed to use. This project never bundles proprietary binaries.

## Origin

Extracted and refined from the **BrowserOS NAND Emulation Studio** architecture (pure-TypeScript NAND flash + VFS stack). Alias `equal_3` resolves to `ljrseals-dev`.

---

License: MIT
