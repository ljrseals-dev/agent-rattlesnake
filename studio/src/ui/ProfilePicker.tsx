import { useState } from "react";
import type { OsProfile } from "../profiles";

interface Props {
  profiles: OsProfile[];
  value: string;
  onChange: (id: string) => void;
  repoUrl: string;
  validate: (p: OsProfile) => Promise<{ ok: boolean; error?: string }>;
}

export function ProfilePicker({
  profiles,
  value,
  onChange,
  repoUrl,
  validate,
}: Props) {
  const [status, setStatus] = useState<string>("");
  const p = profiles.find((x) => x.id === value)!;
  return (
    <fieldset>
      <legend>Profile</legend>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {profiles.map((x) => (
          <option key={x.id} value={x.id}>
            {x.name}
          </option>
        ))}
      </select>
      <a href={repoUrl} target="_blank" rel="noreferrer">
        {repoUrl}
      </a>
      <button
        onClick={async () => {
          const r = await validate(p);
          setStatus(r.ok ? "manifest ok" : `error: ${r.error}`);
        }}
      >
        Validate repo
      </button>
      <span>{status}</span>
      <p>{p.notes}</p>
    </fieldset>
  );
}
