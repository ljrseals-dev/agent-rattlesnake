/**
 * Sync OPFS access for hot paths (e.g. large image writes).
 * Must run in a Worker: createSyncAccessHandle is worker-only.
 */
self.onmessage = async (e) => {
  const { id, op, path, data } = e.data;
  try {
    const root = await navigator.storage.getDirectory();
    const segs = (path as string).split("/").filter(Boolean);
    const name = segs.pop()!;
    let dir = root;
    for (const s of segs) dir = await dir.getDirectoryHandle(s, { create: true });
    const fh = await dir.getFileHandle(name, { create: true });
    const sync = await fh.createSyncAccessHandle();
    let result: unknown = null;
    if (op === "write") {
      const buf = data as Uint8Array;
      sync.truncate(0);
      sync.write(buf, { at: 0 });
      sync.flush();
      result = { written: buf.byteLength };
    } else if (op === "read") {
      const size = sync.getSize();
      const buf = new Uint8Array(size);
      sync.read(buf, { at: 0 });
      result = buf;
    }
    sync.close();
    (self as DedicatedWorkerGlobalScope).postMessage({ id, ok: true, result });
  } catch (err) {
    (self as DedicatedWorkerGlobalScope).postMessage({
      id,
      ok: false,
      error: String(err),
    });
  }
};
export {};
