"use client";

/** End the session and return to the login page. */
export function LogoutButton() {
  async function logout() {
    await fetch("/api/session", { method: "DELETE" });
    window.location.assign("/login");
  }

  return <button onClick={logout}>Log out</button>;
}
