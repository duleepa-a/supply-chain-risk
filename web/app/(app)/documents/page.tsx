"use client";

import { FormEvent, useState } from "react";

import { PassageCard } from "@/components/passage-card";
import { api, errorText } from "@/lib/client";
import type { Passage } from "@/lib/types";

const CATEGORIES = ["notice", "contract", "audit", "certificate", "engineering_note", "policy"];
const LABELS = ["general", "pricing", "customer"];

export default function DocumentsPage() {
  const [passages, setPassages] = useState<Passage[] | null>(null);
  const [message, setMessage] = useState("");

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = new URLSearchParams({
      question: String(new FormData(event.currentTarget).get("question")),
    });
    try {
      setPassages(await api<Passage[]>(`/search?${query}`));
      setMessage("");
    } catch (failure) {
      setMessage(errorText(failure));
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (!form.get("label")) form.delete("label");
    setMessage("Uploading…");
    try {
      const body = await api<{ document_id: string; label: string }>("/documents", {
        method: "POST",
        body: form,
      });
      setMessage(`Uploaded ${body.document_id} as ${body.label}`);
    } catch (failure) {
      setMessage(errorText(failure));
    }
  }

  return (
    <>
      <h1>Documents</h1>
      <p role="status">{message}</p>
      <form className="card row" onSubmit={search}>
        <label style={{ flex: 1 }}>
          Search
          <input name="question" placeholder="late-delivery terms" minLength={2} required />
        </label>
        <button className="primary">Search</button>
      </form>
      {passages?.length === 0 && <p className="muted">Nothing found.</p>}
      {passages?.map((passage) => (
        <PassageCard key={passage.citation_id} passage={passage} />
      ))}

      <h2>Upload a PDF</h2>
      <p className="warn">
        Upload made-up documents only. Their text is sent to Google&apos;s free Gemini tier,
        which may use and review it.
      </p>
      <form className="card row" onSubmit={upload}>
        <label>
          File
          <input name="file" type="file" accept="application/pdf" required />
        </label>
        <label>
          Title
          <input name="title" minLength={3} required />
        </label>
        <label>
          Category
          <select name="category">
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>{item.replace("_", " ")}</option>
            ))}
          </select>
        </label>
        <label>
          Label
          <select name="label">
            <option value="">none (needs review)</option>
            {LABELS.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>
        <button className="primary">Upload</button>
      </form>
    </>
  );
}
