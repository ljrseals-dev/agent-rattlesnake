/** Layer 2a — canonicalization + drive-letter mounts + case-insensitive index. */
export class PathResolver {
  private mounts = new Map<string, string>(); // "e" → "/flash"
  private caseIndex = new Map<string, string>(); // lower canonical → actual
  private reserved = new Set([
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
  ]);

  mount(drive: string, prefix: string): void {
    this.mounts.set(drive.replace(/:$/, "").toLowerCase(), prefix.replace(/\/+$/, ""));
  }

  canonical(input: string): string {
    let p = input.replace(/^\\\\\?\\/, "").replace(/\\/g, "/");
    const m = p.match(/^([a-zA-Z]):\/?(.*)$/);
    if (m && m[1]) {
      const prefix = this.mounts.get(m[1].toLowerCase());
      if (prefix) p = `${prefix}/${m[2] ?? ""}`;
    }
    const stack: string[] = [];
    for (const seg of p.split("/")) {
      if (seg === "" || seg === ".") continue;
      if (seg === "..") {
        stack.pop();
        continue;
      }
      const clean = seg.replace(/[ .]+$/, ""); // FAT trailing dots/spaces
      if (!clean) continue;
      stack.push(
        this.reserved.has(clean.toLowerCase())
          ? `__reserved__/${clean.toUpperCase()}`
          : clean
      );
    }
    const canon = "/" + stack.join("/");
    return this.caseIndex.get(canon.toLowerCase()) ?? canon;
  }

  index(path: string): void {
    this.caseIndex.set(path.toLowerCase(), path);
  }
}
