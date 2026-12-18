import { describe, it, expect } from "vitest";
import { NativeNandBackend } from "../src/backend";
import { PROFILES } from "../src/profiles";
import { DEFAULT_GEOMETRY } from "../src/nand/NandFlash";

describe("NativeNandBackend", () => {
  it("emits init message", async () => {
    const be = new NativeNandBackend();
    const lines: string[] = [];
    be.onSerial((l) => lines.push(l));
    await be.init({
      profile: PROFILES[0]!,
      geometry: DEFAULT_GEOMETRY,
    });
    expect(lines.join("")).toContain("profile=ntlike");
  });
  it("loads a correctly-sized image", async () => {
    const be = new NativeNandBackend();
    await be.init({
      profile: PROFILES[0]!,
      geometry: {
        ...DEFAULT_GEOMETRY,
        pagesPerBlock: 4,
        blocksPerPlane: 4,
      },
    });
    const pages = 16;
    const bytes = new Uint8Array(
      pages * (DEFAULT_GEOMETRY.pageSize + DEFAULT_GEOMETRY.oobSize)
    );
    await be.loadImage(new Blob([bytes]));
    expect(be.nand()?.pageCount).toBe(16);
  });
  it("rejects mismatched image size", async () => {
    const be = new NativeNandBackend();
    await be.init({
      profile: PROFILES[0]!,
      geometry: {
        ...DEFAULT_GEOMETRY,
        pagesPerBlock: 4,
        blocksPerPlane: 4,
      },
    });
    await expect(
      be.loadImage(new Blob([new Uint8Array(10)]))
    ).rejects.toThrow();
  });
});
