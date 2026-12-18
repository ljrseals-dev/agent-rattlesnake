/** Minimal in-memory OPFS so FauxFolder/Fat32View tests run under Node. */
class MemFile {
  constructor(public data = new Uint8Array(0)) {}
}
class MemDir {
  kids = new Map<string, MemDir | MemFile>();
  kind = "directory";
  async getDirectoryHandle(name: string, o?: { create?: boolean }) {
    let k = this.kids.get(name);
    if (!k && o?.create) this.kids.set(name, (k = new MemDir()));
    if (!(k instanceof MemDir)) throw new DOMException("NotFound", "NotFoundError");
    return k;
  }
  async getFileHandle(name: string, o?: { create?: boolean }) {
    let k = this.kids.get(name);
    if (!k && o?.create) this.kids.set(name, (k = new MemFile()));
    if (!(k instanceof MemFile)) throw new DOMException("NotFound", "NotFoundError");
    const f = k;
    return {
      kind: "file",
      getFile: async () => new Blob([f.data]),
      createWritable: async () => ({
        write: async (d: Uint8Array) => { f.data = new Uint8Array(d); },
        close: async () => {},
      }),
    };
  }
  async removeEntry(name: string) { this.kids.delete(name); }
  async *entries() { for (const [n, k] of this.kids) yield [n, k]; }
}
const root = new MemDir();
Object.defineProperty(globalThis, "navigator", {
  value: { storage: { getDirectory: async () => root } }, configurable: true,
});
