/** Simple Hamming-style 8-bit ECC over 256-byte sectors. Replace with BCH for production. */
export function computeEcc(data: Uint8Array): Uint8Array {
  const ecc = new Uint8Array(Math.ceil(data.length / 256) * 3);
  for (let s = 0, e = 0; s < data.length; s += 256, e += 3) {
    let p0 = 0, p1 = 0, p2 = 0;
    for (let i = 0; i < 256 && s + i < data.length; i++) {
      const b = data[s + i];
      if (b & 1) p0 ^= i + 1;
      if (b & 2) p1 ^= i + 1;
      p2 ^= b;
    }
    ecc[e] = p0;
    ecc[e + 1] = p1;
    ecc[e + 2] = p2;
  }
  return ecc;
}

export function verifyEcc(data: Uint8Array, ecc: Uint8Array): boolean {
  const c = computeEcc(data);
  if (c.length !== ecc.length) return false;
  for (let i = 0; i < c.length; i++) if (c[i] !== ecc[i]) return false;
  return true;
}
