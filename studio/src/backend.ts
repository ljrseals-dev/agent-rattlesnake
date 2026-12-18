import type { OsProfile } from "./profiles";
import {
  NandFlash,
  DEFAULT_GEOMETRY,
  type NandGeometry,
} from "./nand/NandFlash";
import { loadNandImage } from "./nand/NandImage";
import { NandCpuCore } from "./cpu/NandCpuCore";

export interface EmulatorBackend {
  init(opts: { profile: OsProfile; geometry?: NandGeometry }): Promise<void>;
  loadImage(image: Blob): Promise<void>;
  start(): Promise<void>;
  pause(): Promise<void>;
  step(): Promise<void>;
  reset(): Promise<void>;
  onSerial(cb: (line: string) => void): void;
  nand(): NandFlash | undefined;
  core(): NandCpuCore | undefined;
  dispose(): void;
}

export class NativeNandBackend implements EmulatorBackend {
  private nandDev?: NandFlash;
  private cpu?: NandCpuCore;
  private serialCb?: (line: string) => void;
  private rafId?: number;
  private running = false;

  async init(opts: { profile: OsProfile; geometry?: NandGeometry }) {
    this.nandDev = new NandFlash(opts.geometry ?? DEFAULT_GEOMETRY);
    this.cpu = new NandCpuCore(this.nandDev);
    this.cpu.onOutput((b) => {
      const ch = b === 10 ? "\n" : String.fromCharCode(b);
      this.serialCb?.(ch);
    });
    this.serialCb?.(
      `[init] profile=${opts.profile.id} repo=${opts.profile.repoSlug}`
    );
  }

  async loadImage(image: Blob) {
    if (!this.nandDev) throw new Error("init() first");
    this.nandDev = await loadNandImage(image, this.nandDev.geo);
    this.cpu = new NandCpuCore(this.nandDev);
    this.cpu.onOutput((b) => {
      const ch = b === 10 ? "\n" : String.fromCharCode(b);
      this.serialCb?.(ch);
    });
    this.serialCb?.(
      `[nand] loaded ${image.size} bytes, ${this.nandDev.pageCount} pages`
    );
  }

  async start() {
    if (!this.cpu) throw new Error("no image loaded");
    this.running = true;
    this.serialCb?.("[cpu] boot");
    const tick = () => {
      if (!this.running || !this.cpu) return;
      for (let i = 0; i < 1000 && !this.cpu.halted(); i++) this.cpu.step();
      if (!this.cpu.halted()) {
        this.rafId = requestAnimationFrame(tick);
      } else {
        this.serialCb?.("[cpu] halted");
        this.running = false;
      }
    };
    tick();
  }

  async pause() {
    this.running = false;
    if (this.rafId) cancelAnimationFrame(this.rafId);
  }

  async step() {
    if (!this.cpu) return;
    this.cpu.step();
    const s = this.cpu.state();
    this.serialCb?.(
      `[step] pc=0x${s.pc.toString(16)} r0=0x${s.regs[0]!.toString(16)}`
    );
  }

  async reset() {
    this.cpu?.reset();
    this.serialCb?.("[cpu] reset");
  }

  onSerial(cb: (line: string) => void) {
    this.serialCb = cb;
  }
  nand() {
    return this.nandDev;
  }
  core() {
    return this.cpu;
  }

  dispose() {
    this.running = false;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    this.nandDev = undefined;
    this.cpu = undefined;
  }
}
