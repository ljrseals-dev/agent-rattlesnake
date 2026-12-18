import { useRef } from "react";

interface Props {
  running: boolean;
  onBoot: (file: File) => void;
  onPause: () => void;
  onStep: () => void;
  onReset: () => void;
}

export function Toolbar({ running, onBoot, onPause, onStep, onReset }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <fieldset>
      <legend>Controls</legend>
      <input
        ref={inputRef}
        type="file"
        accept=".nand,.bin,.img,.raw"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onBoot(f);
        }}
      />
      <button onClick={onPause} disabled={!running}>
        Pause
      </button>
      <button onClick={onStep}>Step</button>
      <button onClick={onReset}>Reset</button>
    </fieldset>
  );
}
