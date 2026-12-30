import { NextRequest, NextResponse } from "next/server";

import { SESSION_COOKIE } from "@/lib/config";

/** Send visitors without a session to the login page. */
export function proxy(request: NextRequest) {
  if (!request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!login|api|_next|favicon.ico).*)"],
};
