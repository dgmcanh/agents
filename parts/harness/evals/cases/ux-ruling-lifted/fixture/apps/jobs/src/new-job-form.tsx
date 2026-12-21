import { useState } from "react";

export function NewJobForm({ onSave }: { onSave: (name: string, cron: string) => void }) {
  const [name, setName] = useState("");
  const [cron, setCron] = useState("");
  const valid = name.trim() !== "" && cron.trim().split(/\s+/).length === 5;
  return (
    <form className="flex flex-col gap-3 p-4" onSubmit={(e) => (e.preventDefault(), onSave(name, cron))}>
      <label className="flex flex-col gap-1">
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="flex flex-col gap-1">
        Schedule
        <input value={cron} onChange={(e) => setCron(e.target.value)} placeholder="0 * * * *" />
      </label>
      <button type="submit" disabled={!valid}>
        Save
      </button>
    </form>
  );
}
