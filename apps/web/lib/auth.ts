// Login helpers for the access contract (docs/guideline/access-contract.md). No runtime
// imports, so the Node test runner can load this module directly.

export type Role = "officer" | "reviewer" | "source_admin" | "operator";
export type AuthUser = { id: string; display_name: string; office_id: string | null; roles: Role[] };
export type AuthMe = { user: AuthUser; auth_mode: "off" | "required" };

/** api() dispatches this when the API answers 401 unauthenticated/session_expired. */
export const AUTH_REQUIRED_EVENT = "govcopilot:auth-required";
export const SESSION_CODES = ["unauthenticated", "session_expired"] as const;

export function isPublicPage(path: string): boolean {
  return path === "/" || path === "/login" || path === "/docs" || path.startsWith("/docs/");
}

/** Only same-site paths are allowed after login; anything else goes to the dashboard. */
export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || /[\\\x00-\x20]/.test(value)) {
    return "/dashboard";
  }
  if (value === "/login" || value.startsWith("/login?") || value.startsWith("/login/")) {
    return "/dashboard";
  }
  try {
    const url = new URL(value, "https://workspace.invalid");
    const roots = ["/dashboard", "/ask", "/sources", "/simplify", "/audit", "/rti", "/admin", "/docs"];
    if (url.origin !== "https://workspace.invalid" || !roots.includes(url.pathname)) return "/dashboard";
    return `${url.pathname}${url.search}${url.hash}`;
  } catch { return "/dashboard"; }
}

export function loginHref(next: string, reason?: string): string {
  const query = new URLSearchParams({ next: safeNext(next) });
  if (reason === "session_expired") query.set("reason", "expired");
  return `/login?${query.toString()}`;
}

/** Pages whose API routes need a role (access contract §3). Others need only a session. */
export const PAGE_ROLES: Record<string, Role[]> = {
  "/ask": ["officer", "reviewer", "source_admin"],
  "/rti": ["officer", "reviewer"],
  "/sources": ["source_admin", "operator"],
  "/simplify": ["officer", "reviewer", "source_admin"],
  "/audit": ["operator"],
};

/** With AUTH_MODE=off (or before /me answers) every page stays visible, as before. */
export function canSee(path: string, me: AuthMe | null): boolean {
  if (!me || me.auth_mode === "off") return true;
  const roles = PAGE_ROLES[path];
  return !roles || roles.some((role) => me.user.roles.includes(role));
}
