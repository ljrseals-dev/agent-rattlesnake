import { computeEcc, verifyEcc } from "./Ecc";

export interface NandGeometry {
  pageSize: number; // 2048 typical
  oobSize: number; // 64 typical
  pagesPerBlock: number; // 64 typical
  blocksPerPlane: number; // 2048 typical
  planes: number; // 1
}

export const DEFAULT_GEOMETRY: NandGeometry = {
  pageSize: 2048,
  oobSize: 64,
  pagesPerBlock: 64,
  blocksPerPlane: 2048,
  planes: 1,
};

export type NandResult = { ok: true } | { ok: false; error: string };

export interface NandStats {
  pageCount: number;
  blockCount: number;
  badBlocks: number[];
  eraseCountMax: number;
  eraseCountMin: number;
}

/**
 * ONFI-style NAND flash device.
 * Backing store is one contiguous ArrayBuffer, persistable to OPFS or IndexedDB.
 * Layout: [main area | OOB area]
 */
export class NandFlash {
  readonly geo: NandGeometry;
  private data: Uint8Array;
  private oob: Uint8Array;
  private erased: Uint8Array;
  private eraseCount: Uint32Array;
  private badBlock: Uint8Array;
  private eccStore: Uint8Array;

  constructor(geo: NandGeometry = DEFAULT_GEOMETRY, backing?: ArrayBuffer) {
    this.geo = geo;
    const pages = geo.pagesPerBlock * geo.blocksPerPlane * geo.planes;
    const mainBytes = pages * geo.pageSize;
    const oobBytes = pages * geo.oobSize;

    if (backing && backing.byteLength === mainBytes + oobBytes) {
      const view = new Uint8Array(backing);
      this.data = view.subarray(0, mainBytes);
      this.oob = view.subarray(mainBytes, mainBytes + oobBytes);
    } else {
      const buf = new ArrayBuffer(mainBytes + oobBytes);
      const view = new Uint8Array(buf);
      this.data = view.subarray(0, mainBytes);
      this.oob = view.subarray(mainBytes);
      this.data.fill(0xff);
      this.oob.fill(0xff);
    }

    this.erased = new Uint8Array(pages).fill(1);
    this.eraseCount = new Uint32Array(geo.blocksPerPlane * geo.planes);
    this.badBlock = new Uint8Array(geo.blocksPerPlane * geo.planes);
    this.eccStore = new Uint8Array(Math.ceil(geo.pageSize / 256) * 3 * pages);
  }

  get pageCount() {
    return this.geo.pagesPerBlock * this.geo.blocksPerPlane * this.geo.planes;
  }
  get blockCount() {
    return this.geo.blocksPerPlane * this.geo.planes;
  }

  private pageOffset(page: number) {
    return page * this.geo.pageSize;
  }
  private oobOffset(page: number) {
    return page * this.geo.oobSize;
  }
  private eccOffset(page: number) {
    return page * Math.ceil(this.geo.pageSize / 256) * 3;
  }
  private blockOf(page: number) {
    return Math.floor(page / this.geo.pagesPerBlock);
  }

  readPage(page: number): Uint8Array {
    if (page < 0 || page >= this.pageCount)
      throw new Error(`page ${page} out of range`);
    return this.data.slice(
      this.pageOffset(page),
      this.pageOffset(page) + this.geo.pageSize
    );
  }

  readPageChecked(page: number): { data: Uint8Array; eccOk: boolean } {
    const data = this.readPage(page);
    const eccLen = Math.ceil(this.geo.pageSize / 256) * 3;
    const ecc = this.eccStore.slice(
      this.eccOffset(page),
      this.eccOffset(page) + eccLen
    );
    return { data, eccOk: verifyEcc(data, ecc) };
  }

  readOob(page: number): Uint8Array {
    return this.oob.slice(
      this.oobOffset(page),
      this.oobOffset(page) + this.geo.oobSize
    );
  }

  programPage(page: number, bytes: Uint8Array): NandResult {
    if (page < 0 || page >= this.pageCount)
      return { ok: false, error: "page out of range" };
    if (this.badBlock[this.blockOf(page)])
      return { ok: false, error: "bad block" };
    if (bytes.length !== this.geo.pageSize)
      return { ok: false, error: "page size mismatch" };
    const off = this.pageOffset(page);
    for (let i = 0; i < bytes.length; i++) this.data[off + i] &= bytes[i];
    const ecc = computeEcc(this.data.subarray(off, off + this.geo.pageSize));
    this.eccStore.set(ecc, this.eccOffset(page));
    this.erased[page] = 0;
    return { ok: true };
  }

  eraseBlock(block: number): NandResult {
    if (block < 0 || block >= this.blockCount)
      return { ok: false, error: "block out of range" };
    if (this.badBlock[block]) return { ok: false, error: "bad block" };
    const firstPage = block * this.geo.pagesPerBlock;
    this.data.fill(
      0xff,
      this.pageOffset(firstPage),
      this.pageOffset(firstPage + this.geo.pagesPerBlock)
    );
    this.oob.fill(
      0xff,
      this.oobOffset(firstPage),
      this.oobOffset(firstPage + this.geo.pagesPerBlock)
    );
    this.erased.fill(1, firstPage, firstPage + this.geo.pagesPerBlock);
    this.eraseCount[block]++;
    return { ok: true };
  }

  isBadBlock(block: number): boolean {
    return !!this.badBlock[block];
  }

  markBadBlock(block: number): void {
    this.badBlock[block] = 1;
    this.oob[this.oobOffset(block * this.geo.pagesPerBlock)] = 0x00;
  }

  readBadBlockTable(): number[] {
    const out: number[] = [];
    for (let b = 0; b < this.blockCount; b++) if (this.badBlock[b]) out.push(b);
    return out;
  }

  eraseCounts(): Uint32Array {
    return this.eraseCount.slice();
  }

  stats(): NandStats {
    let min = Infinity,
      max = -Infinity;
    for (const c of this.eraseCount) {
      if (c < min) min = c;
      if (c > max) max = c;
    }
    return {
      pageCount: this.pageCount,
      blockCount: this.blockCount,
      badBlocks: this.readBadBlockTable(),
      eraseCountMax: max === -Infinity ? 0 : max,
      eraseCountMin: min === Infinity ? 0 : min,
    };
  }

  snapshot(): ArrayBuffer {
    const meta = {
      geo: this.geo,
      badBlock: Array.from(this.badBlock),
      eraseCount: Array.from(this.eraseCount),
      erased: Array.from(this.erased),
      eccLen: this.eccStore.byteLength,
    };
    const metaBytes = new TextEncoder().encode(JSON.stringify(meta));
    const mainBytes = this.data.byteLength;
    const oobBytes = this.oob.byteLength;
    const eccBytes = this.eccStore.byteLength;
    const buf = new ArrayBuffer(
      4 + metaBytes.length + mainBytes + oobBytes + eccBytes
    );
    const dv = new DataView(buf);
    dv.setUint32(0, metaBytes.length, true);
    const v = new Uint8Array(buf);
    v.set(metaBytes, 4);
    v.set(this.data, 4 + metaBytes.length);
    v.set(this.oob, 4 + metaBytes.length + mainBytes);
    v.set(this.eccStore, 4 + metaBytes.length + mainBytes + oobBytes);
    return buf;
  }

  static restore(buf: ArrayBuffer): NandFlash {
    const dv = new DataView(buf);
    const metaLen = dv.getUint32(0, true);
    const meta = JSON.parse(
      new TextDecoder().decode(new Uint8Array(buf, 4, metaLen))
    );
    const geo: NandGeometry = meta.geo;
    const mainBytes =
      geo.pagesPerBlock * geo.blocksPerPlane * geo.planes * geo.pageSize;
    const oobBytes =
      geo.pagesPerBlock * geo.blocksPerPlane * geo.planes * geo.oobSize;
    const mainOff = 4 + metaLen;
    const oobOff = mainOff + mainBytes;
    const eccOff = oobOff + oobBytes;
    const nand = new NandFlash(geo);
    nand.data.set(new Uint8Array(buf, mainOff, mainBytes));
    nand.oob.set(new Uint8Array(buf, oobOff, oobBytes));
    nand.eccStore.set(
      new Uint8Array(buf, eccOff, nand.eccStore.byteLength)
    );
    nand.badBlock.set(meta.badBlock);
    nand.eraseCount.set(meta.eraseCount);
    nand.erased.set(meta.erased);
    return nand;
  }
}
