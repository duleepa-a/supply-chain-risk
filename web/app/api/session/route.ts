import { cookies } from "next/headers";

import { API_URL, SESSION_COOKIE } from "@/lib/config";
import { isSameOrigin } from "@/lib/origin";

/** Exchange a password for a token kept in a cookie scripts cannot read. */
export async function POST(request: Request) {
  if (!isSameOrigin(request)) return new Response(null, { status: 403 });

  const response = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    body: new URLSearchParams(await request.text()),
  }).catch(() => null);
  if (!response) {
    return Response.json({ detail: "The API is not running" }, { status: 502 });
  }
  if (!response.ok) {
    return Response.json(await response.json(), { status: response.status });
  }

  const { access_token } = await response.json();
  (await cookies()).set(SESSION_COOKIE, access_token, {
    httpOnly: true,
    sameSite: "strict",
    secure: new URL(request.url).protocol === "https:",
    path: "/",
  });
  return new Response(null, { status: 204 });
}

/** Log out. */
export async function DELETE(request: Request) {
  if (!isSameOrigin(request)) return new Response(null, { status: 403 });
  (await cookies()).delete(SESSION_COOKIE);
  return new Response(null, { status: 204 });
}
