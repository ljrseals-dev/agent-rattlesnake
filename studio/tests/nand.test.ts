import { describe, it, expect } from "vitest";
import { NandFlash, DEFAULT_GEOMETRY } from "../src/nand/NandFlash";

describe("NandFlash", () => {
  const geo = {
    ...DEFAULT_GEOMETRY,
    pagesPerBlock: 4,
    blocksPerPlane: 8,
    planes: 1,
  };
  it("programs and reads a page", () => {
    const nand = new NandFlash(geo);
    const data = new Uint8Array(geo.pageSize).fill(0x42);
    expect(nand.programPage(0, data).ok).toBe(true);
    expect(nand.readPage(0)[0]).toBe(0x42);
  });
  it("erases a block", () => {
    const nand = new NandFlash(geo);
    nand.programPage(0, new Uint8Array(geo.pageSize).fill(0x42));
    nand.eraseBlock(0);
    expect(nand.readPage(0)[0]).toBe(0xff);
  });
  it("marks bad blocks and refuses ops", () => {
    const nand = new NandFlash(geo);
    nand.markBadBlock(2);
    expect(nand.isBadBlock(2)).toBe(true);
    const r = nand.programPage(
      2 * geo.pagesPerBlock,
      new Uint8Array(geo.pageSize)
    );
    expect(r.ok).toBe(false);
  });
  it("snapshot round-trips", () => {
    const nand = new NandFlash(geo);
    nand.programPage(0, new Uint8Array(geo.pageSize).fill(0x11));
    const snap = nand.snapshot();
    const restored = NandFlash.restore(snap);
    expect(restored.readPage(0)[0]).toBe(0x11);
  });
  it("enforces page size on program", () => {
    const nand = new NandFlash(geo);
    const r = nand.programPage(0, new Uint8Array(10));
    expect(r.ok).toBe(false);
  });
});
