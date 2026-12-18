import { NandFlash } from "../nand/NandFlash";
import { CpuCore, CpuState } from "./CpuCore";

/**
 * Minimal pure-TypeScript interpreter. Fetches from NAND-backed memory.
 * Opcode set below is a demo ISA; replace switch for real target.
 *
 *  0x00  HLT
 *  0x01  INC r0
 *  0x02  DEC r0
 *  0x03  MOV imm8 -> r0       (next byte)
 *  0x04  JMP abs16            (next two bytes)
 *  0x05  JZ  abs16
 *  0x06  OUT r0 (serial)
 */
export class NandCpuCore implements CpuCore {
  readonly regs = new Uint32Array(16);
  pc = 0;
  private _halted = false;
  private outputCb?: (byte: number) => void;

  constructor(private nand: NandFlash, private startPage = 0) {}

  onOutput(cb: (byte: number) => void) {
    this.outputCb = cb;
  }
  halted() {
    return this._halted;
  }

  reset(): void {
    this.regs.fill(0);
    this.pc = 0;
    this._halted = false;
  }

  private readByte(addr: number): number {
    const page = this.startPage + Math.floor(addr / this.nand.geo.pageSize);
    const col = addr % this.nand.geo.pageSize;
    return this.nand.readPage(page)[col]!;
  }

  private writeByte(addr: number, val: number): void {
    const page = this.startPage + Math.floor(addr / this.nand.geo.pageSize);
    const col = addr % this.nand.geo.pageSize;
    const p = this.nand.readPage(page);
    p[col] = val;
    this.nand.programPage(page, p);
  }

  readMem32(addr: number): number {
    return (
      (this.readByte(addr) |
        (this.readByte(addr + 1) << 8) |
        (this.readByte(addr + 2) << 16) |
        (this.readByte(addr + 3) << 24)) >>>
      0
    );
  }

  writeMem32(addr: number, val: number): void {
    this.writeByte(addr, val & 0xff);
    this.writeByte(addr + 1, (val >>> 8) & 0xff);
    this.writeByte(addr + 2, (val >>> 16) & 0xff);
    this.writeByte(addr + 3, (val >>> 24) & 0xff);
  }

  step(): void {
    if (this._halted) return;
    const op = this.readByte(this.pc);
    this.pc = (this.pc + 1) >>> 0;

    switch (op) {
      case 0x00:
        this._halted = true;
        break;
      case 0x01:
        this.regs[0] = (this.regs[0]! + 1) >>> 0;
        break;
      case 0x02:
        this.regs[0] = (this.regs[0]! - 1) >>> 0;
        break;
      case 0x03: {
        const imm = this.readByte(this.pc);
        this.pc = (this.pc + 1) >>> 0;
        this.regs[0] = imm;
        break;
      }
      case 0x04: {
        const lo = this.readByte(this.pc);
        const hi = this.readByte(this.pc + 1);
        this.pc = (lo | (hi << 8)) >>> 0;
        break;
      }
      case 0x05: {
        const lo = this.readByte(this.pc);
        const hi = this.readByte(this.pc + 1);
        this.pc = (this.pc + 2) >>> 0;
        if (this.regs[0] === 0) this.pc = (lo | (hi << 8)) >>> 0;
        break;
      }
      case 0x06: {
        this.outputCb?.(this.regs[0]! & 0xff);
        break;
      }
      default:
        break; // NOP
    }
  }

  state(): CpuState {
    return { pc: this.pc, regs: this.regs.slice(), halted: this._halted };
  }
}
