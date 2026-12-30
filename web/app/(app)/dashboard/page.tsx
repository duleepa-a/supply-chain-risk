import { DataTable } from "@/components/data-table";
import { load } from "@/lib/server";
import type { Metrics, Profile } from "@/lib/types";

export default async function DashboardPage() {
  const profile = await load<Profile>("/auth/me");
  if (profile.role !== "administrator") {
    return <p className="warn">Only administrators see usage figures.</p>;
  }
  const data = await load<Metrics>("/metrics");
  const rate = data.cache_hit_rate;

  return (
    <>
      <h1>Usage</h1>
      <p>
        <b>${data.total_cost_usd.toFixed(4)}</b> at list price · cache hit rate{" "}
        <b>{rate === null ? "n/a" : `${Math.round(rate * 100)}%`}</b>
      </p>
      <p className="muted">
        The free tier charges nothing. Replayed calls are left out of cost and latency. The
        wrong-hit rate needs labelled questions, so the cache evaluation measures it.
      </p>
      <DataTable title="Questions" rows={data.answers} />
      <DataTable title="By agent and model" rows={data.by_purpose} />
      <DataTable title="By request and investigation" rows={data.by_request} />
    </>
  );
}
