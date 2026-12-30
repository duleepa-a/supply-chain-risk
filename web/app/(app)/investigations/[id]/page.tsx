import { DecisionPanel } from "@/components/decision-panel";
import { NoteList } from "@/components/note-list";
import { ReportView } from "@/components/report-view";
import { load } from "@/lib/server";
import type { Investigation, Note } from "@/lib/types";

export default async function InvestigationPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const id = encodeURIComponent((await params).id);
  const item = await load<Investigation>(`/investigations/${id}`);
  const notes = await load<Note[]>(`/investigations/${id}/notes`);
  const { disruption, decision } = item.report;

  return (
    <>
      <h1>{disruption?.company ?? item.id}</h1>
      {disruption && (
        <p className="muted">
          {disruption.duration_days} days from {disruption.as_of} · {item.id}
        </p>
      )}
      {item.status === "awaiting_approval" && <DecisionPanel id={item.id} />}
      {decision && (
        <p className={decision.approved ? "good" : "bad"}>
          {decision.approved ? "Approved" : "Rejected"} by {decision.by}
          {decision.note && `: ${decision.note}`}
        </p>
      )}
      <NoteList id={item.id} notes={notes} />
      <ReportView report={item.report} />
    </>
  );
}
