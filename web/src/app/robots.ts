import type { MetadataRoute } from "next";

const BASE = "https://policy-pulse-ai-theta.vercel.app";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        // Sign-in pages stay crawlable so crawlers can read their noindex tag;
        // a robots.txt block would hide that tag and leave bare URLs indexed.
        disallow: ["/api/"],
      },
      {
        // Machine-friendly crawling for AI answer engines and search bots.
        userAgent: ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "PerplexityBot", "Google-Extended", "Googlebot", "bingbot"],
        allow: "/",
        disallow: ["/api/"],
      },
    ],
    sitemap: `${BASE}/sitemap.xml`,
    host: BASE,
  };
}
