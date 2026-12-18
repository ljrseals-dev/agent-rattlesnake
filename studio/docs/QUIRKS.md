# Quirk-Workaround Matrix for Warm Software

Legacy and “warm” software (OS images, installers, FAT tools, embedded firmware viewers) make many assumptions that pure browser storage violates. This matrix lists every common assumption and the concrete workaround implemented in the FauxFolder stack.

| Quirk | Warm software expects | Workaround | Location |
|-------|-----------------------|------------|----------|
| Drive letters | `C:`, `D:`, `E:` | Mount table | `PathResolver.mount` |
| Backslash paths | `\` separators | Normalize to `/` | `PathResolver.canonical` |
| Case-insensitive FAT | `Config.sys` ≡ `CONFIG.SYS` | Lowercase index map | `PathResolver.caseIndex` |
| `\\?\` long-path prefix | Windows extended path | Stripped | `PathResolver.canonical` |
| 8.3 short names | `HELLO~1.TXT` | `shortName` field on `DirEntry` | `Fat32View` |
| Reserved DOS names | `CON`, `NUL`, `AUX`, `PRN`, `COM1`–`COM9`, `LPT1`–`LPT9` | Redirect to `/__reserved__/NAME` | `PathResolver` |
| Trailing dots / spaces | FAT allows them in metadata but not in paths | Stripped on canonical path | `PathResolver` |
| `\\.\PhysicalDrive0` | Raw sector device | `SectorView` / `sectorRead`/`sectorWrite` | `FauxFolder` / `SectorView` |
| Directory-only APIs | `showDirectoryPicker` consumers | `directoryHandle("/flash")` returns real handle | `DirectoryHandleBridge` / `FauxFolder` |
| URL-fetching code | `fetch("https://…")` | Service Worker on `flash.local` | `public/flash-sw.js` |
| Timestamp clamp | FAT 1980–2107 | Clamp on write (future writer path) | `Fat32View` |
| Symlinks / junctions | Real links | Redirect map (OPFS has none) | `PathResolver` (future) |
| Quota surprise | Unlimited storage | `navigator.storage.persist()` + `estimate()` in UI | App layer |
| Large image writes | Fast sequential write | `createSyncAccessHandle` in Worker | `opfs-sync.worker.ts` |
| Media range requests | HTTP Range header | Handled in SW | `flash-sw.js` |
| Sparse writes | Partial page updates | Full-image rewrite today; position-write future | `OpfsBackend` |
| Snapshot size explosion | Cheap checkpoints | IndexedDB blob storage | `IdbCatalog` |
| Bad-block table lost | Survives reload | Stored inside `NandFlash.snapshot()` | NAND layer |
| ECC verification | Checked reads | `readPageChecked` | NAND layer |
| Wear-leveling visibility | Erase counters | `stats()` exposes min/max | NAND layer |
| Profile repo missing | Hard failure | `validateProfile()` HTTP HEAD | profiles |

## Practical examples

```ts
// All of these resolve to the same OPFS location
vfs.read("E:\\SYSTEM\\CONFIG.SYS");
vfs.read("/flash/SYSTEM/CONFIG.SYS");
vfs.read("e:/system/config.sys");          // after index()

// Reserved name
vfs.canonical("E:\\CON");                  // → "/flash/__reserved__/CON"

// Raw sectors for emulator core
await vfs.sectorRead("/flash/nand.img", 0, 8);   // first 4 KiB
```
