import type { MetadataRoute } from "next";

const BASE = "https://policy-pulse-ai-theta.vercel.app";

/** Last content edit; bump this when marketing copy or FAQ changes. */
const LAST_MODIFIED = new Date("2026-12-16T00:00:00Z");

export default function sitemap(): MetadataRoute.Sitemap {
  const last = LAST_MODIFIED.toISOString();
  return [
    {
      url: `${BASE}/`,
      lastModified: last,
      changeFrequency: "monthly",
      priority: 1,
    },
  ];
}
