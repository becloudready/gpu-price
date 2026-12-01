import type { NextConfig } from "next";
import { initOpenNextCloudflareForDev } from "@opennextjs/cloudflare";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  devIndicators: false,
  poweredByHeader: false,
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // HTML is the same for every visitor and changes once a day. Cloudflare only caches HTML when a
      // Cache Rule says so (see docs/DEPLOY.md); these headers tell it how long.
      {
        source: "/((?!data|_next|api).*)",
        headers: [{ key: "Cache-Control", value: "public, max-age=0, s-maxage=600, stale-while-revalidate=3600" }],
      },
    ];
  },
};

export default nextConfig;

// Makes getCloudflareContext() (and .dev.vars bindings) available in `next dev`.
initOpenNextCloudflareForDev();
