/** Check the actual Host, never X-Forwarded-Host; remote names must be explicit. */
export function isAllowedWebHost(host: string | null, allowedHosts: readonly string[] = []): boolean {
  if (!host) return false;
  const match = /^([a-z0-9.-]+|\[::1\])(?::([0-9]{1,5}))?$/i.exec(host);
  if (!match || match[0] !== host || (match[2] && (Number(match[2]) < 1 || Number(match[2]) > 65535))) return false;
  const name = match[1].toLowerCase();
  return ["localhost", "127.0.0.1", "[::1]", ...allowedHosts].some((allowed) => allowed.toLowerCase() === name);
}

export function deploymentWebHosts(env: NodeJS.ProcessEnv): string[] {
  const hosts = (env.WEB_ALLOWED_HOSTS ?? "").split(",").map((host) => host.trim()).filter(Boolean);
  if (env.VERCEL === "1") {
    for (const host of [env.VERCEL_URL, env.VERCEL_BRANCH_URL, env.VERCEL_PROJECT_PRODUCTION_URL]) {
      if (host) hosts.push(host);
    }
  }
  return hosts;
}

export function isWebUiOnly(env: NodeJS.ProcessEnv): boolean {
  return env.WEB_UI_ONLY === "true" || (env.VERCEL === "1" && !env.API_URL?.trim());
}

/** No remote scripts/fonts; blob frames support the checked saved-PDF viewer. */
export function contentSecurityPolicy(nonce: string, development: boolean): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${development ? " 'unsafe-eval'" : ""}`,
    `style-src 'self' ${development ? "'unsafe-inline'" : `'nonce-${nonce}'`}`,
    "img-src 'self' blob: data:",
    "font-src 'self'",
    `connect-src 'self'${development ? " ws://localhost:* ws://127.0.0.1:* ws://[::1]:*" : ""}`,
    "frame-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}
