import Link from "next/link";

import { InvestigationForm } from "@/components/investigation-form";
import { OutcomeBadge } from "@/components/outcome-badge";
import { load } from "@/lib/server";
import type { Summary } from "@/lib/types";

export default async function InvestigationsPage() {
  const items = await load<Summary[]>("/investigations");

  return (
    <>
      <h1>Investigations</h1>
      <InvestigationForm />

      <h2>Yours so far</h2>
      {items.length === 0 ? (
        <p className="muted">None yet. Reload after a run to see it here.</p>
      ) : (
        <div className="card scroll">
          <table>
            <thead>
              <tr>
                <th>Company</th>
                <th>Outcome</th>
                <th>Status</th>
                <th>Started</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <Link href={`/investigations/${item.id}`}>{item.company ?? item.id}</Link>
                  </td>
                  <td><OutcomeBadge outcome={item.outcome} /></td>
                  <td>{item.status.replaceAll("_", " ")}</td>
                  <td>{new Date(item.created_at).toLocaleString("en-GB")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
