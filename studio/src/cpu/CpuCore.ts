export interface CpuState {
  pc: number;
  regs: Uint32Array;
  halted: boolean;
}

export interface CpuCore {
  reset(): void;
  step(): void;
  state(): CpuState;
  halted(): boolean;
}
