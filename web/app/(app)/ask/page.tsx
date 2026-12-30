"use client";

import { FormEvent, useState } from "react";

import { PassageCard } from "@/components/passage-card";
import { api, errorText, postJson } from "@/lib/client";
import type { Answer, Passage } from "@/lib/types";

export default function AskPage() {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [sources, setSources] = useState<Passage[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = String(new FormData(event.currentTarget).get("question"));
    setBusy(true);
    setError("");
    setAnswer(null);
    setSources([]);
    try {
      const reply = await api<Answer>("/ask", postJson({ question }));
      setAnswer(reply);
      const ids = new Set(reply.citations.map((citation) => citation.split("#")[0]));
      const documents = await Promise.all(
        [...ids].map((id) => api<Passage[]>(`/documents/${id}`)),
      );
      setSources(documents.flat().filter((p) => reply.citations.includes(p.citation_id)));
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Ask your documents</h1>
      <form className="card row" onSubmit={submit}>
        <label style={{ flex: 1 }}>
          Question
          <input name="question" placeholder="What is Kestrel's lead time?" minLength={3} maxLength={500} required />
        </label>
        <button className="primary" disabled={busy}>{busy ? "Thinking…" : "Ask"}</button>
      </form>
      {error && <p className="bad" role="alert">{error}</p>}
      {answer && (
        <div className="card">
          <p>{answer.answer}</p>
          <span className="badge muted">cache: {answer.cache.replaceAll("_", " ")}</span>{" "}
          {answer.tier && <span className="badge muted">{answer.tier} model</span>}{" "}
          {answer.escalated && <span className="badge warn">escalated</span>}
        </div>
      )}
      {sources.map((passage) => (
        <PassageCard key={passage.citation_id} passage={passage} />
      ))}
    </>
  );
}
