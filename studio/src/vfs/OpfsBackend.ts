/** Layer 0 — OPFS persistence, path-as-segment-array API. */
export class OpfsBackend {
  private rootPromise?: Promise<FileSystemDirectoryHandle>;

  root(): Promise<FileSystemDirectoryHandle> {
    return (this.rootPromise ??= navigator.storage.getDirectory());
  }

  async ensureDir(segments: string[]): Promise<FileSystemDirectoryHandle> {
    let dir = await this.root();
    for (const s of segments) dir = await dir.getDirectoryHandle(s, { create: true });
    return dir;
  }

  async readFile(segments: string[]): Promise<Uint8Array> {
    const name = segments[segments.length - 1];
    if (!name) throw new Error("empty path");
    const dir = await this.ensureDir(segments.slice(0, -1));
    const fh = await dir.getFileHandle(name);
    return new Uint8Array(await (await fh.getFile()).arrayBuffer());
  }

  async writeFile(segments: string[], data: Uint8Array): Promise<void> {
    const name = segments[segments.length - 1];
    if (!name) throw new Error("empty path");
    const dir = await this.ensureDir(segments.slice(0, -1));
    const fh = await dir.getFileHandle(name, { create: true });
    const w = await fh.createWritable();
    await w.write(data);
    await w.close();
  }

  async list(segments: string[]): Promise<string[]> {
    const dir = await this.ensureDir(segments);
    const out: string[] = [];
    for await (const [name] of dir.entries()) out.push(name);
    return out;
  }

  async remove(segments: string[]): Promise<void> {
    const name = segments[segments.length - 1];
    if (!name) throw new Error("empty path");
    const dir = await this.ensureDir(segments.slice(0, -1));
    await dir.removeEntry(name, { recursive: true });
  }

  async exists(segments: string[]): Promise<boolean> {
    try {
      const name = segments[segments.length - 1];
      if (!name) return false;
      const dir = await this.ensureDir(segments.slice(0, -1));
      await dir.getFileHandle(name);
      return true;
    } catch {
      return false;
    }
  }
}
