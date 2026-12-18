import { useEffect, useMemo, useRef, useState } from "react";
import {
  PROFILES,
  repoUrl,
  validateProfile,
  type OsProfile,
} from "./profiles";
import { NativeNandBackend } from "./backend";
import { DEFAULT_GEOMETRY } from "./nand/NandFlash";
import { FauxFolder } from "./vfs/FauxFolder";
import { IdbCatalog } from "./storage/IdbCatalog";
import { SnapshotManager } from "./storage/SnapshotManager";
import { ProfilePicker } from "./ui/ProfilePicker";
import { SerialConsole } from "./ui/SerialConsole";
import { NandInspector } from "./ui/NandInspector";
import { Toolbar } from "./ui/Toolbar";

export function App() {
  const [profileId, setProfileId] = useState(PROFILES[0]!.id);
  const [serial, setSerial] = useState<string>("");
  const [running, setRunning] = useState(false);
  const [nandTick, setNandTick] = useState(0);
  const backendRef = useRef<NativeNandBackend>();
  const vfs = useMemo(() => new FauxFolder(), []);
  const idb = useMemo(() => new IdbCatalog(), []);
  const snaps = useMemo(() => new SnapshotManager(idb), [idb]);

  useEffect(() => {
    backendRef.current = new NativeNandBackend();
    backendRef.current.onSerial((line) => setSerial((s) => s + line));
    return () => backendRef.current?.dispose();
  }, []);

  const profile: OsProfile = PROFILES.find((p) => p.id === profileId)!;

  const onBoot = async (file: File) => {
    const be = backendRef.current!;
    await be.init({ profile, geometry: DEFAULT_GEOMETRY });
    await be.loadImage(file);
    await be.start();
    setRunning(true);
    setNandTick((n) => n + 1);
  };

  const onPause = async () => {
    await backendRef.current?.pause();
    setRunning(false);
  };
  const onStep = async () => {
    await backendRef.current?.step();
    setNandTick((n) => n + 1);
  };
  const onReset = async () => {
    await backendRef.current?.reset();
  };

  // Silence unused warnings for vfs/snaps (available for future UI hooks)
  void vfs;
  void snaps;

  return (
    <div style={{ fontFamily: "system-ui", padding: 16 }}>
      <h1>BrowserOS NAND Emulation Studio</h1>
      <ProfilePicker
        profiles={PROFILES}
        value={profileId}
        onChange={setProfileId}
        repoUrl={repoUrl(profile)}
        validate={validateProfile}
      />
      <Toolbar
        running={running}
        onBoot={onBoot}
        onPause={onPause}
        onStep={onStep}
        onReset={onReset}
      />
      <NandInspector nand={backendRef.current?.nand()} tick={nandTick} />
      <SerialConsole text={serial} />
    </div>
  );
}
