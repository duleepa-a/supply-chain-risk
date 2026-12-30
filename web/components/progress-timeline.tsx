import type { ProgressEvent } from "@/lib/types";

/** One step of the run: a plan, an agent's work or a review. */
function Step({ event }: { event: ProgressEvent }) {
  switch (event.type) {
    case "plan":
      return (
        <div>
          <strong>Round {event.round}: orchestrator</strong>
          <ul>
            {event.tasks.map((task) => (
              <li key={task.agent + task.question}>
                <b>{task.agent}</b>: {task.question}
              </li>
            ))}
          </ul>
        </div>
      );
    case "agent":
      return (
        <div>
          <strong>{event.agent}</strong> <span className="muted">{event.question}</span>
          <div className="muted">
            <pre>{event.calls.join("\n") || "no tool calls"}</pre>
          </div>
          <ul>
            {event.findings.map((finding, index) => (
              <li key={index}>{finding}</li>
            ))}
          </ul>
        </div>
      );
    case "review":
      return (
        <div>
          <strong>Review</strong>{" "}
          {event.gaps.length === 0 ? (
            <span className="good">nothing missing</span>
          ) : (
            <span className="warn">
              {event.stalled ? "no progress, stopping" : "still missing"}
            </span>
          )}
          <ul>
            {event.gaps.map((gap) => (
              <li key={gap}>{gap}</li>
            ))}
          </ul>
        </div>
      );
    case "error":
      return <p className="bad">{event.message}</p>;
    case "done":
      return <p className="good">Finished. Waiting for your decision.</p>;
  }
}

/** Show the run as it happens. */
export function ProgressTimeline({
  events,
  running,
}: {
  events: ProgressEvent[];
  running: boolean;
}) {
  return (
    <section aria-live="polite">
      {events.map((event, index) => (
        <div className="card" key={index}>
          <Step event={event} />
        </div>
      ))}
      {running && <p className="muted">Working… the free tier limits how fast agents can go.</p>}
    </section>
  );
}
