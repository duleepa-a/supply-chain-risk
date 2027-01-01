/** Shapes returned by the API. */

export type Profile = {
  email: string;
  tenant_id: string;
  role: string;
  labels: string[];
};

export type Summary = {
  id: string;
  status: string;
  company: string | null;
  outcome: string | null;
  created_at: string;
};

export type Finding = {
  agent: string;
  kind: string;
  statement: string;
  evidence_ids: string[];
};

export type Evidence = { id: string; call: string; result: string };

export type Report = {
  disruption?: { kind?: string; company: string; duration_days: number; as_of: string };
  outcome: string;
  recommended_parts: string[];
  freight?: {
    id: string;
    reference: string;
    method: string;
    via: string;
    transit_days: number;
    cost_usd: number;
    gap_days: number | null;
  }[];
  duration_cases: {
    days: number;
    outcome: string;
    recommended_parts: string[];
    sources: string[];
  }[];
  rejected_parts: Record<string, string[]>;
  affected_parts: Record<string, string>;
  stock: Record<string, { days_cover: number; stock_out_date: string }>;
  orders_at_risk: Record<string, string[]>;
  findings: Finding[];
  open_questions: string[];
  not_assessed: string[];
  evidence: Evidence[];
  rounds: number;
  model_calls: number;
  decision?: { approved: boolean; note: string; by: string };
};

export type Investigation = { id: string; status: string; report: Report };

export type Note = { id: number; note: string; status: string };

export type ProgressEvent =
  | {
      type: "plan";
      round: number;
      tasks: { agent: string; question: string }[];
    }
  | {
      type: "agent";
      agent: string;
      question: string;
      calls: string[];
      findings: string[];
    }
  | { type: "review"; gaps: string[]; stalled: boolean }
  | { type: "done"; id: string }
  | { type: "error"; message: string };

export type Passage = {
  citation_id: string;
  document_id: string;
  title: string;
  section: string;
  content: string;
  label: string;
};

export type Answer = {
  answered: boolean;
  answer: string;
  citations: string[];
  cache: "hit" | "miss" | "not_cacheable";
  tier: string | null;
  escalated: boolean;
};

export type Row = Record<string, string | number | boolean | null>;

export type Metrics = {
  total_cost_usd: number;
  cache_hit_rate: number | null;
  answers: Row[];
  by_purpose: Row[];
  by_request: Row[];
};
