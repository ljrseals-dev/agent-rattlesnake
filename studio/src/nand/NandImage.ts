import { NandFlash, type NandGeometry } from "./NandFlash";

export async function loadNandImage(
  file: Blob,
  geo: NandGeometry
): Promise<NandFlash> {
  const buf = await file.arrayBuffer();
  const pages = geo.pagesPerBlock * geo.blocksPerPlane * geo.planes;
  const expected = pages * (geo.pageSize + geo.oobSize);
  if (buf.byteLength !== expected) {
    throw new Error(
      `NAND image size ${buf.byteLength} != expected ${expected} ` +
        `for geometry page=${geo.pageSize}+oob=${geo.oobSize} × ${pages} pages`
    );
  }
  return new NandFlash(geo, buf);
}
