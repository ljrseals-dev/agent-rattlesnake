import { describe, it, expect } from "vitest";
import { PathResolver } from "../src/vfs/PathResolver";

describe("PathResolver", () => {
  const r = new PathResolver();
  r.mount("C:", "/system");
  r.mount("E:", "/flash");

  it("normalizes backslashes", () => {
    expect(r.canonical("E:\\SYSTEM\\CONFIG.SYS")).toBe(
      "/flash/SYSTEM/CONFIG.SYS"
    );
  });
  it("resolves drive letters", () => {
    expect(r.canonical("C:/boot.ini")).toBe("/system/boot.ini");
  });
  it("strips trailing dots and spaces", () => {
    expect(r.canonical("E:/foo. /bar ")).toBe("/flash/foo/bar");
  });
  it("handles \\\\?\\ prefix", () => {
    expect(r.canonical("\\\\?\\E:\\A\\B")).toBe("/flash/A/B");
  });
  it("redirects reserved names", () => {
    expect(r.canonical("E:\\CON")).toBe("/flash/__reserved__/CON");
  });
  it("is case-insensitive when indexed", () => {
    r.index("/flash/System/Config.sys");
    expect(r.canonical("e:/system/config.sys")).toBe(
      "/flash/System/Config.sys"
    );
  });
});
