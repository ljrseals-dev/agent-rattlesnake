const DB_NAME = "browseros-nand";
const DB_VER = 1;

interface CatalogRecord {
  id: string;
  name: string;
  profileId: string;
  size: number;
  createdAt: number;
}

export class IdbCatalog {
  private dbPromise?: Promise<IDBDatabase>;

  db(): Promise<IDBDatabase> {
    return (this.dbPromise ??= new Promise((res, rej) => {
      const req = indexedDB.open(DB_NAME, DB_VER);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains("images")) {
          db.createObjectStore("images", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("snapshots")) {
          db.createObjectStore("snapshots", { keyPath: "id" });
        }
      };
      req.onsuccess = () => res(req.result);
      req.onerror = () => rej(req.error);
    }));
  }

  async putImage(rec: CatalogRecord): Promise<void> {
    const db = await this.db();
    await new Promise<void>((res, rej) => {
      const tx = db.transaction("images", "readwrite");
      tx.objectStore("images").put(rec);
      tx.oncomplete = () => res();
      tx.onerror = () => rej(tx.error);
    });
  }

  async listImages(): Promise<CatalogRecord[]> {
    const db = await this.db();
    return new Promise((res, rej) => {
      const tx = db.transaction("images", "readonly");
      const req = tx.objectStore("images").getAll();
      req.onsuccess = () => res(req.result);
      req.onerror = () => rej(req.error);
    });
  }

  async putSnapshot(id: string, buf: ArrayBuffer): Promise<void> {
    const db = await this.db();
    await new Promise<void>((res, rej) => {
      const tx = db.transaction("snapshots", "readwrite");
      tx.objectStore("snapshots").put({ id, buf, createdAt: Date.now() });
      tx.oncomplete = () => res();
      tx.onerror = () => rej(tx.error);
    });
  }

  async getSnapshot(id: string): Promise<ArrayBuffer | null> {
    const db = await this.db();
    return new Promise((res, rej) => {
      const tx = db.transaction("snapshots", "readonly");
      const req = tx.objectStore("snapshots").get(id);
      req.onsuccess = () => res(req.result?.buf ?? null);
      req.onerror = () => rej(req.error);
    });
  }
}
