import { describe, it, expect } from "vitest";
import { FauxFolder } from "../src/vfs/FauxFolder";
import { Fat32View } from "../src/vfs/Fat32View";

/** Build a minimal in-memory FAT32 image for testing. */
function buildFat32Image(): Uint8Array {
  const bps = 512,
    spc = 1,
    reserved = 32,
    fats = 1,
    fatSizeSec = 4;
  const totalSectors = 64;
  const img = new Uint8Array(totalSectors * bps);
  const dv = new DataView(img.buffer);
  dv.setUint16(11, bps, true);
  img[13] = spc;
  dv.setUint16(14, reserved, true);
  img[16] = fats;
  dv.setUint32(36, fatSizeSec, true);
  dv.setUint32(44, 2, true); // root cluster = 2
  // root dir entry
  const rootOff = (reserved + fats * fatSizeSec) * bps;
  const ent = img.subarray(rootOff, rootOff + 32);
  ent.set(new TextEncoder().encode("HELLO   TXT"), 0);
  ent[11] = 0x20;
  ent[26] = 3;
  ent[27] = 0; // cluster 3
  const sz = 5;
  ent[28] = sz & 0xff;
  return img;
}

describe("Fat32View", () => {
  it("parses root directory entries", async () => {
    const vfs = new FauxFolder();
    const img = buildFat32Image();
    await vfs.write("/flash/test.img", img);
    const fat = new Fat32View(vfs, "/flash/test.img");
    const entries = await fat.listRoot();
    expect(entries.length).toBe(1);
    expect(entries[0]!.name).toBe("HELLO.TXT");
  });
});
