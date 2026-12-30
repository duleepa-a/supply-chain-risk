import { cookies } from "next/headers";

import { API_URL, SESSION_COOKIE } from "@/lib/config";
import { isSameOrigin } from "@/lib/origin";

const ALLOWED = new Set(["ask", "documents", "investigations", "search"]);

type Context = { params: Promise<{ path: string[] }> };

/** Forward a request to the API, adding the token from the cookie. */
async function forward(request: Request, { params }: Context) {
  const { path } = await params;
  const safe = path.every((part) => /^[\w-]+$/.test(part));
  if (!safe || !ALLOWED.has(path[0]) || !isSameOrigin(request)) {
    return new Response(null, { status: 403 });
  }

  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  const headers = new Headers({ Authorization: `Bearer ${token ?? ""}` });
  const type = request.headers.get("content-type");
  if (type) headers.set("content-type", type);

  const url = `${API_URL}/${path.join("/")}${new URL(request.url).search}`;
  const response = await fetch(url, {
    method: request.method,
    headers,
    body: request.method === "GET" ? undefined : await request.arrayBuffer(),
    cache: "no-store",
  }).catch(() => null);
  if (!response) {
    return Response.json({ detail: "The API is not running" }, { status: 502 });
  }
  // The body is passed on as it arrives, so progress shows live.
  return new Response(response.status === 204 ? null : response.body, {
    status: response.status,
    headers: {
      "content-type": response.headers.get("content-type") ?? "application/json",
      "cache-control": "no-store",
    },
  });
}

export const GET = forward;
export const POST = forward;
