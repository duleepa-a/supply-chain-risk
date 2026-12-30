/** Calls made while rendering on the server, using the session cookie. */
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";

import { API_URL, SESSION_COOKIE } from "@/lib/config";

/** Fetch JSON from the API as the signed-in user. */
export async function load<T>(path: string): Promise<T> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  const response = await fetch(`${API_URL}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (response.status === 401) redirect("/login");
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return (await response.json()) as T;
}
