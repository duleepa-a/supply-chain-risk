import type { Passage } from "@/lib/types";

/** One citable piece of a document. */
export function PassageCard({ passage }: { passage: Passage }) {
  return (
    <article className="card">
      <strong>{passage.title}</strong> <span className="muted">› {passage.section}</span>
      <p>{passage.content}</p>
      <span className="muted">
        {passage.citation_id} · {passage.label}
      </span>
    </article>
  );
}
