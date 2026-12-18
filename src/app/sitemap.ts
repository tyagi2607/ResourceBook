import type { MetadataRoute } from "next";
import { COMMODITIES } from "@/lib/commodities";
import { getSiteUrl } from "@/lib/site";

/**
 * Public indexable routes for the Gold Hub MVP.
 * Dynamic ticker pages are omitted until we have a stable production crawl budget.
 */
export default function sitemap(): MetadataRoute.Sitemap {
  const site = getSiteUrl();
  const now = new Date();

  const staticRoutes: MetadataRoute.Sitemap = [
    { url: site, lastModified: now, changeFrequency: "weekly", priority: 1 },
    { url: `${site}/gold`, lastModified: now, changeFrequency: "daily", priority: 0.95 },
    { url: `${site}/gold/why`, lastModified: now, changeFrequency: "weekly", priority: 0.85 },
    { url: `${site}/gold/physical`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${site}/gold/companies`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${site}/gold/companies?tier=royalty`, lastModified: now, changeFrequency: "weekly", priority: 0.85 },
  ];

  const stubRoutes: MetadataRoute.Sitemap = COMMODITIES.filter((c) => c.slug !== "gold").map(
    (commodity) => ({
      url: `${site}/${commodity.slug}`,
      lastModified: now,
      changeFrequency: "monthly" as const,
      priority: 0.4,
    }),
  );

  return [...staticRoutes, ...stubRoutes];
}
