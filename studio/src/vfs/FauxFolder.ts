import { OpfsBackend } from "./OpfsBackend";
import { PathResolver } from "./PathResolver";

/** Layer 1 — the “faux folder”: one namespace, many views. */
export class FauxFolder {
  readonly opfs = new OpfsBackend();
  readonly paths = new PathResolver();

  constructor() {
    this.paths.mount("C:", "/system");
    this.paths.mount("D:", "/data");
    this.paths.mount("E:", "/flash");
  }

  private segs(p: string): string[] {
    return this.paths.canonical(p).split("/").filter(Boolean);
  }

  async read(path: string): Promise<Uint8Array> {
    return this.opfs.readFile(this.segs(path));
  }

  async write(path: string, data: Uint8Array): Promise<void> {
    const c = this.paths.canonical(path);
    this.paths.index(c);
    await this.opfs.writeFile(c.split("/").filter(Boolean), data);
  }

  async ls(path: string): Promise<string[]> {
    const c = this.paths.canonical(path);
    const names = await this.opfs.list(c.split("/").filter(Boolean));
    for (const n of names) this.paths.index(`${c}/${n}`);
    return names;
  }

  async mkdir(path: string): Promise<void> {
    await this.opfs.ensureDir(this.segs(path));
  }

  async exists(path: string): Promise<boolean> {
    return this.opfs.exists(this.segs(path));
  }

  /** Browser-native directory handle for APIs that require one. */
  directoryHandle(path = "/flash"): Promise<FileSystemDirectoryHandle> {
    return this.opfs.ensureDir(this.segs(path));
  }

  /** Import a real OS folder → VFS (drag-drop or <input webkitdirectory>). */
  async importFromHandle(
    src: FileSystemDirectoryHandle,
    dest = "/flash"
  ): Promise<void> {
    for await (const [name, h] of src.entries()) {
      const target = `${dest}/${name}`;
      if (h.kind === "directory") {
        await this.mkdir(target);
        await this.importFromHandle(h as FileSystemDirectoryHandle, target);
      } else {
        const f = await (h as FileSystemFileHandle).getFile();
        await this.write(target, new Uint8Array(await f.arrayBuffer()));
      }
    }
  }

  /** Export VFS → real OS folder (user picks via showDirectoryPicker). */
  async exportToDirectory(
    dest: FileSystemDirectoryHandle,
    src = "/flash"
  ): Promise<void> {
    for (const name of await this.ls(src)) {
      const path = `${src}/${name}`;
      let data: Uint8Array | null = null;
      try {
        data = await this.read(path);
      } catch {
        /* directory */
      }
      if (data) {
        const fh = await dest.getFileHandle(name, { create: true });
        const w = await fh.createWritable();
        await w.write(data);
        await w.close();
      } else {
        await this.exportToDirectory(
          await dest.getDirectoryHandle(name, { create: true }),
          path
        );
      }
    }
  }

  /** Raw-sector view — for the emulator core / \\.\PhysicalDrive0 code. */
  async sectorRead(
    imagePath: string,
    lba: number,
    count = 1
  ): Promise<Uint8Array> {
    const img = await this.read(imagePath);
    return img.slice(lba * 512, (lba + count) * 512);
  }

  async sectorWrite(
    imagePath: string,
    lba: number,
    data: Uint8Array
  ): Promise<void> {
    const img = await this.read(imagePath);
    img.set(data, lba * 512);
    await this.write(imagePath, img);
  }
}
