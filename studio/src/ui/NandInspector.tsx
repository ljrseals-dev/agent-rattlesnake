import { useEffect, useState } from "react";
import type { NandFlash } from "../nand/NandFlash";

export function NandInspector({
  nand,
  tick,
}: {
  nand?: NandFlash;
  tick: number;
}) {
  const [stats, setStats] = useState("");
  useEffect(() => {
    if (!nand) {
      setStats("no device");
      return;
    }
    const s = nand.stats();
    setStats(
      `pages=${s.pageCount} blocks=${s.blockCount} bad=[${s.badBlocks
        .slice(0, 8)
        .join(",")}] ` +
        `eraseCount min=${s.eraseCountMin} max=${s.eraseCountMax}`
    );
  }, [nand, tick]);
  return (
    <fieldset>
      <legend>NAND</legend>
      <pre>{stats}</pre>
    </fieldset>
  );
}
