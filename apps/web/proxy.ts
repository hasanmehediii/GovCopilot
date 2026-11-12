import { randomBytes } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";
import { contentSecurityPolicy, deploymentWebHosts, isAllowedWebHost, isWebUiOnly } from "./lib/web-security";

export function proxy(request: NextRequest) {
  if (!isAllowedWebHost(request.headers.get("host"), deploymentWebHosts(process.env))) {
    return new NextResponse("Invalid Host header", { status: 400, headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
      "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
      "X-Content-Type-Options": "nosniff",
    } });
  }

  if (isWebUiOnly(process.env) && (request.nextUrl.pathname === "/api" || request.nextUrl.pathname.startsWith("/api/"))) {
    return NextResponse.json({ error: { message: "The backend is not connected to this UI deployment." } }, {
      status: 503,
      headers: { "Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'" },
    });
  }

  const nonce = randomBytes(16).toString("base64");
  const csp = contentSecurityPolicy(nonce, process.env.NODE_ENV === "development");
  const headers = new Headers(request.headers);
  // Replace client-provided values. Next reads the request CSP to nonce its
  // framework/inline hydration scripts; the browser enforces the same response CSP.
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

// Include API rewrites and static assets: an unknown Host must not bypass the
// boundary via a different path. This is not authentication or authorization.
export const config = { matcher: "/:path*" };
