import { FauxFolder } from "./FauxFolder";

/** Raw-sector view over a NAND image file in the VFS. */
export class SectorView {
  constructor(
    private vfs: FauxFolder,
    private imagePath: string,
    public readonly sectorSize = 512
  ) {}

  async read(lba: number, count = 1): Promise<Uint8Array> {
    const img = await this.vfs.read(this.imagePath);
    return img.slice(lba * this.sectorSize, (lba + count) * this.sectorSize);
  }

  async write(lba: number, data: Uint8Array): Promise<void> {
    const img = await this.vfs.read(this.imagePath);
    img.set(data, lba * this.sectorSize);
    await this.vfs.write(this.imagePath, img);
  }

  async size(): Promise<number> {
    return (await this.vfs.read(this.imagePath)).byteLength;
  }
}
