import { FauxFolder } from "./FauxFolder";

/**
 * Wrap FauxFolder path as a real FileSystemDirectoryHandle so APIs that
 * require one (showDirectoryPicker consumers, OPFS-style helpers) work.
 * Uses OPFS directly: OPFS handles are already FileSystemDirectoryHandles.
 */
export class DirectoryHandleBridge {
  constructor(private vfs: FauxFolder) {}

  async handleFor(path = "/flash"): Promise<FileSystemDirectoryHandle> {
    return this.vfs.directoryHandle(path);
  }

  async asFileHandle(path: string): Promise<FileSystemFileHandle | null> {
    try {
      const segs = this.vfs.paths.canonical(path).split("/").filter(Boolean);
      const name = segs[segs.length - 1];
      if (!name) return null;
      const dir = await this.vfs.directoryHandle(
        "/" + segs.slice(0, -1).join("/")
      );
      return dir.getFileHandle(name);
    } catch {
      return null;
    }
  }
}
