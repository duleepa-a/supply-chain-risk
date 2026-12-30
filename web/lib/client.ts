/** Calls from the browser, always through this app's own server. */

/** Send a request to the API and return the response, or throw its message. */
export async function send(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/backend${path}`, init);
  if (response.status === 401) {
    window.location.assign("/login");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string" ? body.detail : "Request failed",
    );
  }
  return response;
}

/** Send a request and read the JSON reply. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Build the options for a JSON POST. */
export function postJson(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

/** Return a readable message for anything thrown. */
export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}
