import { OutcomeBadge } from "@/components/outcome-badge";
import type { Report } from "@/lib/types";

/** A titled list that is left out when empty. */
function Bullets({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="card">
      <h2>{title}</h2>
      <ul>
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

/** What the code decided, then what the agents reported and saw. */
export function ReportView({ report }: { report: Report }) {
  return (
    <>
      <div className="card">
        <p>
          <OutcomeBadge outcome={report.outcome} />{" "}
          {report.recommended_parts.length > 0 && (
            <b>Recommended: {report.recommended_parts.join(", ")}</b>
          )}
        </p>
        <p className="muted">
          {report.rounds} rounds, {report.model_calls} model calls
        </p>
        {Object.entries(report.stock).map(([component, stock]) => (
          <p key={component}>
            <b>{component}</b>: {stock.days_cover} days of stock, out on {stock.stock_out_date}
            {report.orders_at_risk[component]?.length
              ? `. Orders at risk: ${report.orders_at_risk[component].join(", ")}`
              : ""}
          </p>
        ))}
      </div>

      <Bullets
        title="Shipping plan"
        items={(report.freight ?? []).map(
          (item) =>
            `${item.reference}: ${item.method} via ${item.via}, ${item.transit_days} days, ` +
            `USD ${item.cost_usd.toLocaleString("en-GB")} (${item.id})` +
            (item.gap_days ? `. Stock runs out ${item.gap_days} days before it arrives` : ""),
        )}
      />
      <Bullets
        title="Delay claims that disagree"
        items={report.duration_cases.map(
          (item) =>
            `${item.days} days (${item.sources.join(", ")}): ${item.outcome.replaceAll("_", " ")}`,
        )}
      />
      <Bullets
        title="Rejected replacements"
        items={Object.entries(report.rejected_parts).map(
          ([part, reasons]) => `${part}: ${reasons.join("; ")}`,
        )}
      />

      <div className="card">
        <h2>Agent findings</h2>
        <p className="muted">
          Written by a model. A citation shows a tool was called, not that it supports the
          statement.
        </p>
        <ul>
          {report.findings.map((finding, index) => (
            <li key={index}>
              <span className="badge muted">{finding.agent}</span> {finding.statement}{" "}
              {finding.evidence_ids.map((id) => (
                <a key={id} href={`#evidence-${id}`}>[{id}] </a>
              ))}
            </li>
          ))}
        </ul>
      </div>

      <Bullets title="Still open" items={report.open_questions} />
      <Bullets title="Not assessed" items={report.not_assessed} />

      <div className="card">
        <h2>Evidence</h2>
        {report.evidence.map((item) => (
          <details key={item.id} id={`evidence-${item.id}`}>
            <summary>[{item.id}] {item.call}</summary>
            <pre>{item.result}</pre>
          </details>
        ))}
      </div>
    </>
  );
}
