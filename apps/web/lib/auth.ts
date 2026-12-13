/** UI affordances mirror access-contract §3; the API remains the authority. */
export type User = { id: string; display_name: string; office_id: string | null; roles: string[] };
export type Identity = { user: User; auth_mode: "off" | "required" };

const permissions: Record<string, readonly string[]> = {
  "/ask": ["officer", "reviewer", "source_admin"],
  "/simplify": ["officer", "reviewer", "source_admin"],
  "/sources": ["source_admin", "operator"], "/audit": ["operator"], "/rti": ["officer", "reviewer"],
};

export function canOpen(path: string, identity: Identity): boolean {
  if (identity.auth_mode === "off") return true;
  const roles = Object.entries(permissions).find(([prefix]) => path === prefix || path.startsWith(`${prefix}/`))?.[1];
  return !roles || identity.user.roles.some((role) => roles.includes(role));
}

/** Only known internal workspace routes may receive a post-login redirect. */
export function safeReturnPath(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || /[\\\x00-\x20]/.test(value)) return "/dashboard";
  try {
    const url = new URL(value, "https://workspace.invalid");
    const roots = ["/dashboard", "/ask", "/sources", "/simplify", "/audit", "/rti", "/admin", "/docs"];
    if (url.origin !== "https://workspace.invalid" || !roots.includes(url.pathname)) return "/dashboard";
    return `${url.pathname}${url.search}${url.hash}`;
  } catch { return "/dashboard"; }
}

export function loginPath(value: string, expired = false): string {
  return `/login?next=${encodeURIComponent(safeReturnPath(value))}${expired ? "&reason=session_expired" : ""}`;
}
