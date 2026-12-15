import type { MetadataRoute } from "next";

const BASE = "https://policy-pulse-ai-theta.vercel.app";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        // The employee/HR work areas are authenticated behind a session cookie;
        // they carry their own noindex. Keep them out of index discovery without
        // blocking the public landing page or the AI crawlers that read the docs.
        disallow: ["/admin", "/api/", "/login", "/signup"],
      },
      {
        // Machine-friendly crawling for AI answer engines and search bots.
        userAgent: ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "PerplexityBot", "Google-Extended", "Googlebot", "bingbot"],
        allow: "/",
      },
    ],
    sitemap: `${BASE}/sitemap.xml`,
    host: BASE,
  };
}
