# Browser Mechanisms That Can Fake a Folder

Complete brute-search of every storage / filesystem surface available in modern browsers (as of late 2024 / 2025).

## 1. Origin Private File System (OPFS)

```js
const root = await navigator.storage.getDirectory();
```

- Hierarchical `FileSystemDirectoryHandle` / `FileSystemFileHandle`.
- No native path strings — you walk segment by segment.
- Persistent across sessions (when `navigator.storage.persist()` succeeds).
- Sync I/O via `createSyncAccessHandle()` **only inside a Worker**.
- Completely sandboxed; never appears on the host disk.
- **Verdict: best pure-browser backing store.**

## 2. File System Access API

```js
const dir = await window.showDirectoryPicker();
```

- Grants a real OS folder handle after explicit user gesture.
- Can be persisted via IndexedDB (handle is serializable in some browsers).
- Perfect bridge for import / export.
- **Verdict: the only way to touch a real OS folder.**

## 3. IndexedDB

- Key → value (Blob / ArrayBuffer).
- No hierarchy; you must invent one.
- Async only.
- Excellent for catalogs, snapshots, and block caches.
- **Verdict: supporting actor, not a folder.**

## 4. Cache API

- URL-keyed storage.
- Pairs naturally with a Service Worker that intercepts `flash.local/*`.
- **Verdict: URL-view companion.**

## 5. Service Worker + custom origin

```js
// public/flash-sw.js
if (url.hostname === "flash.local") {
  // serve from OPFS
}
```

- Gives any code that does `fetch("https://flash.local/foo")` a real Response.
- Supports Range requests for media.
- **Verdict: essential for URL-fetching warm software.**

## 6. `<input type="file" webkitdirectory>`

- One-shot bulk import of a real folder tree.
- No write-back.
- **Verdict: import path only.**

## 7. Drag-and-drop `getAsFileSystemHandle()`

```js
const handle = await item.getAsFileSystemHandle();
if (handle.kind === "directory") { ... }
```

- Same power as File System Access API, triggered by drop.
- **Verdict: primary import/export UX.**

## 8. In-memory File / Blob

- Transient only.
- Useful for staging before writing into OPFS.
- **Verdict: staging area.**

## 9. Storage Foundation API (experimental)

- Low-level block device.
- Deprecated / never shipped widely.
- **Verdict: dead.**

## 10. localStorage / sessionStorage

- 5 MB string quota.
- No binary, no hierarchy.
- **Verdict: unusable for a filesystem.**

## Layered Architecture (the working solution)

```
Layer 0   OpfsBackend          — pure OPFS, path-as-segment-array
Layer 1   FauxFolder           — canonical VFS + mount table + sector API
Layer 2a  PathResolver         — drive letters, backslashes, case, reserved names
Layer 2b  Fat32View            — parse NAND image → directory tree
Layer 2c  DirectoryHandleBridge— expose real FileSystemDirectoryHandle
Layer 2d  Service Worker       — https://flash.local/* → same VFS
Layer 2e  SectorView           — raw 512-byte LBA access
Bridge    importFromHandle / exportToDirectory  — real OS folder ↔ VFS
```

This stack makes the following all hit the same bytes:

- `E:\SYSTEM\CONFIG.SYS`
- `/flash/SYSTEM/CONFIG.SYS`
- `https://flash.local/SYSTEM/CONFIG.SYS`
- `directoryHandle("/flash").getFileHandle("CONFIG.SYS")`
- `sectorRead("/flash/nand.img", lba)`
