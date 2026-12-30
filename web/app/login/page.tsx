"use client";

import { FormEvent, useState } from "react";

export default function LoginPage() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const body = new URLSearchParams(
      Object.fromEntries(form) as Record<string, string>,
    );
    const response = await fetch("/api/session", { method: "POST", body });
    if (response.ok) {
      window.location.assign("/");
      return;
    }
    const reply = await response.json().catch(() => null);
    setError(reply?.detail ?? "Could not log in");
    setBusy(false);
  }

  return (
    <main style={{ maxWidth: "24rem", marginTop: "10vh" }}>
      <h1>Supply Chain Risk Intelligence</h1>
      <form className="card" onSubmit={submit} style={{ display: "grid", gap: "0.75rem" }}>
        <label>
          Email
          <input name="username" placeholder="operations_manager@orvane.example" required />
        </label>
        <label>
          Password
          <input name="password" type="password" required />
        </label>
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Log in"}
        </button>
        {error && <p className="bad" role="alert">{error}</p>}
      </form>
    </main>
  );
}
