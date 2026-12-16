/**
 * Site URL and shared SEO copy for ResourceBook.
 *
 * Set NEXT_PUBLIC_SITE_URL in production (e.g. https://resourcebook.app).
 * Without it we fall back to the Vercel URL, then localhost for local SEO previews.
 */

export const SITE_NAME = "ResourceBook";

export const SITE_TAGLINE = "Natural resources, organized for investors";

export const SITE_DESCRIPTION =
  "A clear analytics portal for hard assets. Start with the Gold hub: physical metal ETFs and dealers, mining companies along the risk curve, and plain-language macro drivers.";

export const SITE_DISCLAIMER =
  "ResourceBook is for informational and educational purposes only. Nothing on this site is investment, tax, or legal advice. Do your own research before making financial decisions.";

/** Canonical origin used by metadata, sitemap, and robots. */
export function getSiteUrl(): string {
  const explicit = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (explicit) return explicit.replace(/\/$/, "");

  const vercel = process.env.VERCEL_URL?.trim();
  if (vercel) {
    const host = vercel.replace(/^https?:\/\//, "").replace(/\/$/, "");
    return `https://${host}`;
  }

  return "http://localhost:3000";
}
