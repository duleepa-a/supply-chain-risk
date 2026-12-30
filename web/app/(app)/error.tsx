"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div className="card">
      <p className="bad">Could not load this page. Check that the API is running.</p>
      <button onClick={reset}>Try again</button>
    </div>
  );
}
