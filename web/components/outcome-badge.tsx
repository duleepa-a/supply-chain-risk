const OUTCOMES: Record<string, [string, string]> = {
  act: ["Act", "bad"],
  monitor: ["Monitor", "good"],
  needs_information: ["Needs information", "warn"],
};

/** Show what an investigation concluded. */
export function OutcomeBadge({ outcome }: { outcome: string | null }) {
  const [text, tone] = OUTCOMES[outcome ?? ""] ?? ["Unknown", "muted"];
  return <span className={`badge ${tone}`}>{text}</span>;
}
