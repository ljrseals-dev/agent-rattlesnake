import { FauxFolder } from "./FauxFolder";

interface BootInfo {
  bps: number;
  spc: number;
  reserved: number;
  fats: number;
  fatSizeSec: number;
  rootCluster: number;
  dataStart: number;
}

export interface DirEntry {
  name: string;
  shortName: string;
  cluster: number;
  size: number;
  isDir: boolean;
  isDeleted: boolean;
  attr: number;
}

/**
 * Read-only FAT32 parser over a NAND image in FauxFolder.
 * Handles short + long names, cluster chains, and directory recursion.
 */
export class Fat32View {
  private cachedImage?: Uint8Array;
  private cachedBoot?: BootInfo;

  constructor(private vfs: FauxFolder, private imagePath: string) {}

  private async image(): Promise<Uint8Array> {
    if (!this.cachedImage) this.cachedImage = await this.vfs.read(this.imagePath);
    return this.cachedImage;
  }

  invalidate(): void {
    this.cachedImage = undefined;
    this.cachedBoot = undefined;
  }

  async boot(): Promise<BootInfo> {
    if (this.cachedBoot) return this.cachedBoot;
    const img = await this.image();
    const dv = new DataView(img.buffer, img.byteOffset, img.byteLength);
    const bps = dv.getUint16(11, true);
    const spc = img[13]!;
    const reserved = dv.getUint16(14, true);
    const fats = img[16]!;
    const fatSizeSec = dv.getUint32(36, true);
    const rootCluster = dv.getUint32(44, true);
    this.cachedBoot = {
      bps,
      spc,
      reserved,
      fats,
      fatSizeSec,
      rootCluster,
      dataStart: reserved + fats * fatSizeSec,
    };
    return this.cachedBoot;
  }

  private clusterOffset(cluster: number, b: BootInfo): number {
    return (b.dataStart + (cluster - 2) * b.spc) * b.bps;
  }

  private async nextCluster(cluster: number, b: BootInfo): Promise<number> {
    const img = await this.image();
    const fatOff = b.reserved * b.bps + cluster * 4;
    const dv = new DataView(img.buffer, img.byteOffset + fatOff, 4);
    return dv.getUint32(0, true) & 0x0fffffff;
  }

  private async readClusterChain(start: number, b: BootInfo): Promise<Uint8Array> {
    const img = await this.image();
    const clusterBytes = b.spc * b.bps;
    const chunks: Uint8Array[] = [];
    let cur = start;
    const seen = new Set<number>();
    while (cur >= 2 && cur < 0x0ffffff8 && !seen.has(cur)) {
      seen.add(cur);
      const off = this.clusterOffset(cur, b);
      chunks.push(img.slice(off, off + clusterBytes));
      cur = await this.nextCluster(cur, b);
    }
    const total = chunks.reduce((n, c) => n + c.length, 0);
    const out = new Uint8Array(total);
    let p = 0;
    for (const c of chunks) {
      out.set(c, p);
      p += c.length;
    }
    return out;
  }

  private decodeShort(ent: Uint8Array): string {
    const base = new TextDecoder().decode(ent.subarray(0, 8)).trimEnd();
    const ext = new TextDecoder().decode(ent.subarray(8, 11)).trimEnd();
    return ext ? `${base}.${ext}` : base;
  }

  private parseEntries(buf: Uint8Array): DirEntry[] {
    const out: DirEntry[] = [];
    let lfnParts: string[] = [];
    for (let i = 0; i < buf.length; i += 32) {
      const ent = buf.subarray(i, i + 32);
      if (ent[0] === 0x00) break;
      const attr = ent[11]!;
      if (attr === 0x0f) {
        // LFN entry — 13 UTF-16 chars
        const chars: number[] = [];
        for (const [s, e] of [
          [1, 11],
          [14, 26],
          [28, 32],
        ] as const) {
          for (let j = s; j < e; j += 2) {
            const code = ent[j]! | (ent[j + 1]! << 8);
            if (code === 0 || code === 0xffff) break;
            chars.push(code);
          }
        }
        lfnParts.unshift(String.fromCharCode(...chars));
        continue;
      }
      const shortName = this.decodeShort(ent);
      const name = lfnParts.length ? lfnParts.join("") : shortName;
      lfnParts = [];
      const clusterHi = (ent[20]! << 8) | ent[21]!;
      const clusterLo = (ent[26]! << 8) | ent[27]!;
      out.push({
        name,
        shortName,
        cluster: (clusterHi << 16) | clusterLo,
        size:
          (ent[28]! |
            (ent[29]! << 8) |
            (ent[30]! << 16) |
            (ent[31]! << 24)) >>>
          0,
        isDir: !!(attr & 0x10),
        isDeleted: ent[0] === 0xe5,
        attr,
      });
    }
    return out;
  }

  async listDir(cluster: number): Promise<DirEntry[]> {
    const b = await this.boot();
    const buf = await this.readClusterChain(cluster, b);
    return this.parseEntries(buf);
  }

  async listRoot(): Promise<DirEntry[]> {
    const b = await this.boot();
    return this.listDir(b.rootCluster);
  }

  async readFile(entry: DirEntry): Promise<Uint8Array> {
    if (entry.isDir) throw new Error("not a file");
    const b = await this.boot();
    const buf = await this.readClusterChain(entry.cluster, b);
    return buf.slice(0, entry.size);
  }

  async walkDir(cluster: number): Promise<{ path: string; entry: DirEntry }[]> {
    const out: { path: string; entry: DirEntry }[] = [];
    const walk = async (c: number, prefix: string) => {
      const entries = await this.listDir(c);
      for (const e of entries) {
        if (e.isDeleted || e.name === "." || e.name === "..") continue;
        const p = prefix ? `${prefix}/${e.name}` : e.name;
        out.push({ path: p, entry: e });
        if (e.isDir && e.cluster >= 2) await walk(e.cluster, p);
      }
    };
    await walk(cluster, "");
    return out;
  }
}
