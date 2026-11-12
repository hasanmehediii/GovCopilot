import type { NextConfig } from "next";
import { isWebUiOnly } from "./lib/web-security";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // CPU-only local models have measured 115s responses. Keep the rewrite's
  // upstream inactivity budget bounded, but above that observed latency (#23).
  experimental: { proxyTimeout: 180_000 },
  async headers() {
    return [{ source: "/:path*", headers: [
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Referrer-Policy", value: "no-referrer" },
      { key: "X-Content-Type-Options", value: "nosniff" },
    ] }];
  },
  async rewrites() {
    if (isWebUiOnly(process.env)) return [];
    const apiUrl = (process.env.API_URL?.trim() || "http://127.0.0.1:8000").replace(/\/$/, "");
    return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};
export default nextConfig;
