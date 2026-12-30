import Link from "next/link";
import type { ReactNode } from "react";

import { LogoutButton } from "@/components/logout-button";
import { load } from "@/lib/server";
import type { Profile } from "@/lib/types";

export default async function AppLayout({ children }: { children: ReactNode }) {
  const profile = await load<Profile>("/auth/me");

  return (
    <>
      <header>
        <strong>Supply Chain Risk</strong>
        <nav>
          <Link href="/">Investigations</Link>
          <Link href="/ask">Ask</Link>
          <Link href="/documents">Documents</Link>
          {profile.role === "administrator" && <Link href="/dashboard">Dashboard</Link>}
        </nav>
        <span className="muted">
          {profile.tenant_id} · {profile.role.replaceAll("_", " ")}
        </span>
        <LogoutButton />
      </header>
      <main>{children}</main>
    </>
  );
}
