"use client";

import { useRouter } from "next/navigation";

import { api, postJson } from "@/lib/client";
import type { Note } from "@/lib/types";

/** Notes a model proposed. Only a person can accept them. */
export function NoteList({ id, notes }: { id: string; notes: Note[] }) {
  const router = useRouter();

  async function decide(note: number, approved: boolean) {
    await api(`/investigations/${id}/notes/${note}/decision`, postJson({ approved }));
    router.refresh();
  }

  if (notes.length === 0) return null;
  return (
    <div className="card">
      <h2>Proposed notes</h2>
      {notes.map((item) => (
        <div className="row" key={item.id}>
          <span style={{ flex: 1 }}>{item.note}</span>
          <span className="badge muted">{item.status}</span>
          {item.status === "pending" && (
            <>
              <button onClick={() => decide(item.id, true)}>Accept</button>
              <button onClick={() => decide(item.id, false)}>Discard</button>
            </>
          )}
        </div>
      ))}
    </div>
  );
}
