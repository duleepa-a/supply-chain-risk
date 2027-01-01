"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { ProgressTimeline } from "@/components/progress-timeline";
import { errorText, postJson, send } from "@/lib/client";
import { readLines } from "@/lib/stream";
import type { ProgressEvent } from "@/lib/types";

/** Start an investigation and watch the agents work. */
export function InvestigationForm() {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setEvents([]);
    setError("");
    setRunning(true);
    try {
      const response = await send(
        `/investigations/stream?mode=${form.get("mode")}`,
        postJson({
          kind: form.get("kind"),
          company: form.get("company"),
          duration_days: Number(form.get("duration_days")),
          as_of: form.get("as_of"),
          description: form.get("description"),
        }),
      );
      await readLines<ProgressEvent>(response, (item) =>
        setEvents((current) => [...current, item]),
      );
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setRunning(false);
    }
  }

  const last = events.at(-1);

  return (
    <>
      <form className="card row" onSubmit={submit}>
        <label>
          What failed
          <select name="kind">
            <option value="supplier">Supplier</option>
            <option value="port">Port</option>
          </select>
        </label>
        <label>
          Name
          <input name="company" defaultValue="Eastcliff Substrates" minLength={2} required />
        </label>
        <label>
          Expected days
          <input name="duration_days" type="number" defaultValue={21} min={1} max={365} required />
        </label>
        <label>
          As of
          <input name="as_of" type="date" defaultValue="2024-04-03" required />
        </label>
        <label>
          Mode
          <select name="mode">
            <option value="multi_agent">Multi-agent</option>
            <option value="single_agent">Single agent (fewer requests)</option>
          </select>
        </label>
        <label style={{ flex: "1 1 100%" }}>
          What was reported (optional)
          <input name="description" maxLength={1000} />
        </label>
        <button className="primary" disabled={running}>
          {running ? "Investigating…" : "Investigate"}
        </button>
      </form>

      {error && <p className="bad" role="alert">{error}</p>}
      {(running || events.length > 0) && <ProgressTimeline events={events} running={running} />}
      {last?.type === "done" && (
        <p>
          <Link href={`/investigations/${last.id}`}>Open the report and decide →</Link>
        </p>
      )}
    </>
  );
}
