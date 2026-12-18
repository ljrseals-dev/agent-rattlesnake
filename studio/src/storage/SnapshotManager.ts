import { NandFlash } from "../nand/NandFlash";
import { IdbCatalog } from "./IdbCatalog";

export class SnapshotManager {
  constructor(private idb: IdbCatalog) {}

  async save(nand: NandFlash, name: string): Promise<string> {
    const id = `${name}-${Date.now()}`;
    await this.idb.putSnapshot(id, nand.snapshot());
    return id;
  }

  async load(id: string): Promise<NandFlash | null> {
    const buf = await this.idb.getSnapshot(id);
    return buf ? NandFlash.restore(buf) : null;
  }
}
