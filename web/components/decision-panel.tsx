"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { api, errorText, postJson } from "@/lib/client";

/** Approve or reject a report that is waiting. */
export function DecisionPanel({ id }: { id: string }) {
  const router = useRouter();
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function decide(approved: boolean) {
    setBusy(true);
    setError("");
    try {
      await api(`/investigations/${id}/decision`, postJson({ approved, note }));
      router.refresh();
    } catch (failure) {
      setError(errorText(failure));
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <h2>Your decision</h2>
      <div className="row">
        <label style={{ flex: 1 }}>
          Note
          <input value={note} maxLength={1000} onChange={(e) => setNote(e.target.value)} />
        </label>
        <button className="primary" disabled={busy} onClick={() => decide(true)}>
          Approve
        </button>
        <button disabled={busy} onClick={() => decide(false)}>
          Reject
        </button>
      </div>
      {error && <p className="bad" role="alert">{error}</p>}
    </div>
  );
}
