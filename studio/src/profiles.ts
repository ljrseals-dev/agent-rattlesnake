export const equal_3 = "ljrseals-dev";

export type KernelKind = "nt-like" | "bricks-rehearsal" | "zero";

export interface OsProfile {
  id: string;
  name: string;
  kernel: KernelKind;
  repoSlug: string;
  manifest: string;
  notes: string;
}

export const PROFILES: OsProfile[] = [
  {
    id: "ntlike",
    name: "NT-like kernel profile",
    kernel: "nt-like",
    repoSlug: "nt-like-kernel",
    manifest: "nand-manifest.json",
    notes: "NT-style kernel/compiler profile. Bring your own licensed image.",
  },
  {
    id: "bricks",
    name: "Bricks Rehearsal OS profile",
    kernel: "bricks-rehearsal",
    repoSlug: "bricks-rehearsal-os",
    manifest: "nand-manifest.json",
    notes: "Bricks Rehearsal OS (equal_3).",
  },
  {
    id: "zero",
    name: "Zero-based OS profile",
    kernel: "zero",
    repoSlug: "zero-os",
    manifest: "nand-manifest.json",
    notes: "Zero-based kernel profile (equal_3).",
  },
];

export const repoUrl = (p: OsProfile) =>
  `https://github.com/${equal_3}/${p.repoSlug}`;

export async function validateProfile(
  p: OsProfile
): Promise<{ ok: boolean; error?: string }> {
  try {
    const res = await fetch(
      `https://raw.githubusercontent.com/${equal_3}/${p.repoSlug}/main/${p.manifest}`,
      { method: "HEAD" }
    );
    if (!res.ok)
      return {
        ok: false,
        error: `manifest ${p.manifest} not found (HTTP ${res.status})`,
      };
    return { ok: true };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}
