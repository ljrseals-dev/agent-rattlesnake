# BrowserOS NAND Emulation Studio

Pure TypeScript, browser-native NAND flash + OS emulation studio.  
**No WASM · No QEMU · No COOP/COEP.**

`equal_3` resolves to `ljrseals-dev`.

## Architecture

```
UI (React)  ·  Profile picker · NAND inspector · Serial · Steps
        │                      │                       │
        ▼                      ▼                       ▼
 EmulatorBackend  ◄──  NandController  ◄──►  Fat32View
        │                      │                       │
        ▼                      ▼                       ▼
   NandCpuCore  ────►   NandFlash  ◄─────  FauxFolder (VFS)
                                              │
                    ┌────────────┬────────────┼────────────┐
                    ▼            ▼            ▼            ▼
               OpfsBackend  File System   Service Worker  SectorView
                            Access API    flash.local/*
```

### Layers

| Layer | Component | Role |
|-------|-----------|------|
| L0 | OpfsBackend | Persistent sandboxed storage (`navigator.storage.getDirectory`) |
| L1 | FauxFolder | Canonical VFS + mount table + sector API |
| L2 | PathResolver, Fat32View, DirectoryHandleBridge, SW, SectorView | Path quirks, filesystem view, handle view, URL view, raw sectors |
| Emulator | NandFlash, NandController, NandCpuCore, NativeNandBackend | ONFI device, command engine, pure-TS interpreter, orchestrator |

## Quick start

```bash
npm install
npm run dev
```

1. Open the app.
2. Pick a profile (nt-like / bricks-rehearsal / zero).
3. Upload a NAND image (`.nand` / `.bin` / `.img` / `.raw`) sized to the geometry.
4. Press Boot.

All of these hit the same bytes:

- `E:\X`
- `/flash/X`
- `https://flash.local/X`
- `directoryHandle("/flash").getFileHandle("X")`
- `SectorView("/flash/nand.img").read(lba)`

## Profiles

| ID | Kernel | Repo (under ljrseals-dev) |
|----|--------|---------------------------|
| ntlike | nt-like | nt-like-kernel |
| bricks | bricks-rehearsal | bricks-rehearsal-os |
| zero | zero | zero-os |

Users must supply their own licensed OS / NAND images. No proprietary binaries are bundled.

## Tests

```bash
npm test
```

Covers NAND program/erase/bad-block/snapshot, PathResolver canonicalization, Fat32 root parse, backend init/load validation.

## Legal / security

- Browser sandbox only. Host disk access requires explicit user gesture (`showDirectoryPicker` / drag-drop).
- Network off by default; Service Worker answers only `flash.local`.
- Missing profile repos produce a configuration error — never fabricated data.
- Snapshot storage is user-controlled via IndexedDB.

## License

MIT
