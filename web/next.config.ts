import type { NextConfig } from "next";

// Where this server finds the API. Read at build time; the browser never sees it.
const API_URL = (process.env.API_URL ?? "http://127.0.0.1:8011").replace(/\/$/, "");

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  experimental: {
    // Reading a long document or waiting for a model can take more than the default 30 s.
    proxyTimeout: 180_000,
    // Next cuts proxied bodies off at 10 MB, which leaves a larger upload hanging. The
    // API enforces the real limit; this only has to be above it.
    proxyClientMaxBodySize: `${Number(process.env.MAX_UPLOAD_MB || 20) + 2}mb`,
  },
  // The browser only talks to this origin, so the session cookie is first-party and
  // no API token is shipped to it.
  rewrites: async () => [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }],
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "same-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    },
  ],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
