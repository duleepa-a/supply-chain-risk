import type { Row } from "@/lib/types";

/** Format a cell so small costs stay readable. */
function format(value: Row[string]): string {
  if (typeof value === "number" && !Number.isInteger(value)) {
    return value < 1 ? value.toFixed(5) : value.toFixed(0);
  }
  return value === null ? "–" : String(value);
}

/** A titled table with one column per field. */
export function DataTable({ title, rows }: { title: string; rows: Row[] }) {
  const columns = rows.length ? Object.keys(rows[0]) : [];
  return (
    <section className="card scroll">
      <h2>{title}</h2>
      {rows.length === 0 ? (
        <p className="muted">Nothing recorded yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column}>{column.replaceAll("_", " ")}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                {columns.map((column) => (
                  <td key={column}>{format(row[column])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
