import { NandFlash, type NandResult } from "./NandFlash";

export type NandCommand =
  | 0x00 // READ
  | 0x30 // READ confirm
  | 0x80 // PROGRAM
  | 0x10 // PROGRAM confirm
  | 0x60 // ERASE
  | 0xd0 // ERASE confirm
  | 0x70 // READ STATUS
  | 0xff; // RESET

export type NandStatus = 0x80 | 0x40 | 0x20 | 0x01; // ready | fail | ecc | write-protect

/**
 * ONFI-style command/address/data latch engine.
 * Software writes CMD/ADDR/DATA; the controller maps them to NandFlash ops.
 */
export class NandController {
  private cmd?: NandCommand;
  private addr: number[] = [];
  private dataLatch = new Uint8Array(0);
  private dataPos = 0;
  private status: number = 0x80; // ready
  private readBuf?: Uint8Array;

  constructor(private nand: NandFlash) {}

  writeCommand(cmd: number): void {
    this.cmd = cmd as NandCommand;
    this.addr = [];
    this.dataPos = 0;
    this.status = 0x80;
    if (cmd === 0x70) this.status = 0x80;
    if (cmd === 0xff) {
      this.cmd = undefined;
      this.status = 0x80;
    }
  }

  writeAddress(a: number): void {
    this.addr.push(a & 0xff);
  }

  writeData(bytes: Uint8Array): void {
    if (!this.cmd) throw new Error("no command latched");
    if (this.cmd === 0x80) {
      this.dataLatch = new Uint8Array(this.nand.geo.pageSize);
      this.dataPos = 0;
      this.dataLatch.set(bytes);
    }
  }

  readData(count: number): Uint8Array {
    if (!this.readBuf) return new Uint8Array(count);
    const out = this.readBuf.slice(this.dataPos, this.dataPos + count);
    this.dataPos += count;
    return out;
  }

  readStatus(): number {
    return this.status;
  }

  execute(): NandResult {
    switch (this.cmd) {
      case 0x00: {
        // read request — commit address, load read buffer
        const page = this.pageFromAddr();
        if (page === undefined) return { ok: false, error: "no address" };
        this.readBuf = this.nand.readPage(page);
        return { ok: true };
      }
      case 0x30: {
        // read confirm — nothing more to do
        return { ok: true };
      }
      case 0x80: {
        // program request — commit data
        const page = this.pageFromAddr();
        if (page === undefined) return { ok: false, error: "no address" };
        return this.nand.programPage(page, this.dataLatch);
      }
      case 0x10:
        return { ok: true };
      case 0x60: {
        // erase request
        const block = this.blockFromAddr();
        if (block === undefined) return { ok: false, error: "no address" };
        return this.nand.eraseBlock(block);
      }
      case 0xd0:
        return { ok: true };
      default:
        return {
          ok: false,
          error: `unhandled command 0x${(this.cmd ?? 0).toString(16)}`,
        };
    }
  }

  private pageFromAddr(): number | undefined {
    if (this.addr.length < 3) return undefined;
    // 5-byte ONFI address: two column bytes + three row bytes
    if (this.addr.length >= 5) {
      return this.addr[2]! | (this.addr[3]! << 8) | (this.addr[4]! << 16);
    }
    return this.addr[0]! | (this.addr[1]! << 8);
  }

  private blockFromAddr(): number | undefined {
    const p = this.pageFromAddr();
    return p === undefined
      ? undefined
      : Math.floor(p / this.nand.geo.pagesPerBlock);
  }
}
