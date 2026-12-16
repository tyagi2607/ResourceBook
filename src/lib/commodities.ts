/**
 * =============================================================================
 * commodities.ts — Shared navigation data for ResourceBook
 * =============================================================================
 *
 * WHY THIS FILE EXISTS
 * --------------------
 * Front-end apps often keep "lists of things that drive the UI" in one place,
 * instead of hard-coding the same Gold/Silver/... names in many components.
 *
 * Think of this like a small reference table in a database:
 *   - commodities  -> rows that become the TOP navigation
 *   - goldNavLinks -> rows that become the Gold dropdown menu
 *
 * When we add Uranium pages later, we mostly edit THIS file + add routes,
 * instead of hunting through header components.
 */

/**
 * One commodity hub in the top navigation.
 *
 * - `slug` is used in the URL: /gold, /silver, etc.
 * - `label` is what the user sees in the menu
 * - `status` tells the UI whether to show real pages or a "Coming soon" stub
 */
export type CommodityStatus = "live" | "coming_soon";

export type Commodity = {
  slug: string;
  label: string;
  status: CommodityStatus;
  /** One plain sentence for stub pages — what this hub will help with. */
  stubBlurb: string;
};

/**
 * Top-nav commodities (PLAN.md).
 * Only Gold is "live" for MVP; the rest render stub pages so the menu never 404s.
 */
export const COMMODITIES: Commodity[] = [
  {
    slug: "gold",
    label: "Gold",
    status: "live",
    stubBlurb: "Live now: price, why gold matters, physical metal, and mining companies.",
  },
  {
    slug: "silver",
    label: "Silver",
    status: "coming_soon",
    stubBlurb:
      "Silver mixes precious-metal and industrial demand. This hub will mirror Gold: price, physical metal, and the companies that mine it.",
  },
  {
    slug: "copper",
    label: "Copper",
    status: "coming_soon",
    stubBlurb:
      "Copper underpins power grids and electrification. Expect an overview, physical exposure paths, and producer / developer comps.",
  },
  {
    slug: "uranium",
    label: "Uranium",
    status: "coming_soon",
    stubBlurb:
      "Uranium fuels nuclear power. This hub will explain supply, utilities demand, and the equities along the fuel cycle.",
  },
  {
    slug: "oil",
    label: "Oil",
    status: "coming_soon",
    stubBlurb:
      "Oil still drives transport and industry. We will organize price, physical products, and energy company screeners in one place.",
  },
  {
    slug: "gas",
    label: "Gas",
    status: "coming_soon",
    stubBlurb:
      "Natural gas links power markets and heating. The hub will cover benchmarks, physical exposure, and related equities.",
  },
  {
    slug: "battery-metals",
    label: "Battery Metals",
    status: "coming_soon",
    stubBlurb:
      "Lithium, nickel, cobalt, and related metals for batteries. One hub for the materials story — not just EV headlines.",
  },
];

/**
 * Pages shown when you HOVER (desktop) or expand (mobile) the Gold menu.
 * Clicking the word "Gold" itself still goes to /gold (Overview).
 */
export type NavLink = {
  href: string;
  label: string;
  description: string;
};

/**
 * Gold dropdown labels — short headers only (Review: Gold hub).
 * "Drivers" replaces "Why gold" in the menu; route stays `/gold/why`.
 * "Equities" covers miners and miner ETFs (no brackets).
 */
export const GOLD_NAV_LINKS: NavLink[] = [
  {
    href: "/gold",
    label: "Overview",
    description: "Spot price, chart, narrative drivers, leaderboards",
  },
  {
    href: "/gold/why",
    label: "Drivers",
    description: "Central banks, debt, geopolitics, real rates — with data",
  },
  {
    href: "/gold/physical",
    label: "Physical",
    description: "Own the metal — ETFs/trusts and dealers by CA/US",
  },
  {
    href: "/gold/companies",
    label: "Equities",
    description: "Lassonde curve screener plus miner ETFs",
  },
];

/** Helper: look up a commodity by URL slug (e.g. "silver"). */
export function getCommodityBySlug(slug: string): Commodity | undefined {
  return COMMODITIES.find((c) => c.slug === slug);
}
