/**
 * gold.ts — editorial text for the Gold Overview page.
 *
 * This file is plain data so you can edit wording without touching layout code.
 * Keep statements qualitative or sourced. Hard numbers belong in the database,
 * where they carry an as-of date.
 */

/** A citation shown under a claim. `asOf` is when the figure was published. */
export type SourceLink = { label: string; href: string; asOf?: string };

/** "Why gold" intro, shown above the driver strip (docs/08, "Why gold: the intro"). */
export const GOLD_INTRO: string[] = [
  "Gold has served as money across civilizations for thousands of years, and central banks still hold it as a reserve asset today. It has no issuer, so it can't default or be printed.",
  "Over long periods it has tended to hold its purchasing power, which is why it's called an inflation hedge. It is not a smooth one: the January 1980 high of about $850 an ounce wasn't surpassed until 2008.",
];

export type DriverId = "central-banks" | "deficits" | "geopolitics" | "real-rates";

export type ThesisCard = {
  /** Also the anchor on /gold/why, e.g. /gold/why#real-rates. */
  id: DriverId;
  title: string;
  body: string;
  /** What an investor can monitor to track this driver. */
  watch: string;
};

/** "Why Gold" — the main macro drivers (PLAN.md §4.2). Full sections live on /gold/why. */
export const GOLD_DRIVERS: ThesisCard[] = [
  {
    id: "central-banks",
    title: "Central bank buying",
    body: "Central banks have been steady net buyers in recent years, diversifying reserves away from any single currency. Official-sector demand is price-insensitive and tends to persist.",
    watch: "Monthly official reserves reported to the IMF",
  },
  {
    id: "deficits",
    title: "Deficits and debt",
    body: "Large, persistent government deficits raise questions about the long-run purchasing power of fiat currencies. Gold has no issuer, no credit risk, and can't be printed.",
    watch: "Government debt and deficits as a share of GDP",
  },
  {
    id: "geopolitics",
    title: "Geopolitical risk",
    body: "Gold has historically been sought during conflict, sanctions, and financial stress. Physical metal held in your own custody sits outside the banking system.",
    watch: "Sanctions activity, shipping choke points, reserve diversification",
  },
  {
    id: "real-rates",
    title: "Real interest rates",
    body: "Gold pays no yield, so its opportunity cost falls when inflation-adjusted (real) rates fall. Rising real rates and a strong US dollar are the classic headwinds.",
    watch: "US 10-year TIPS yield, US dollar index (DXY)",
  },
];

/* ---------------------------------------------------------------------------
 * Geopolitics (editorial, reviewed quarterly). Every hard number carries a source.
 * Poland and China "proof" cards pull their tonnes live from the reserves table.
 * ------------------------------------------------------------------------- */

export const GEOPOLITICS_REVIEWED_ON = "2026-10-09";

export type GeopoliticsChannel = {
  title: string;
  body: string;
  sources: SourceLink[];
};

export const GOLD_GEOPOLITICS: GeopoliticsChannel[] = [
  {
    title: "Weaponization of the dollar",
    body: "After Russia invaded Ukraine in 2022, Western governments immobilized about $300 billion of Russian central bank assets. Reserves held as foreign bonds and deposits can be frozen by the countries that issue or hold them; gold stored at home can't.",
    sources: [
      {
        label: "REPO Task Force joint statement (G7, EU, Australia)",
        href: "https://www.gov.uk/government/publications/russian-elites-proxies-and-oligarchs-task-force-joint-statement--2/russian-elites-proxies-and-oligarchs-task-force-joint-statement",
        asOf: "June 2022",
      },
    ],
  },
  {
    title: "Choke points and energy inflation",
    body: "About a fifth of the world's oil consumption passes through the Strait of Hormuz, and Red Sea attacks have rerouted shipping around Africa. Disruptions raise energy prices, which feed inflation, a classic support for gold.",
    sources: [
      {
        label: "U.S. EIA: The Strait of Hormuz is the world's most important oil transit chokepoint",
        href: "https://www.eia.gov/todayinenergy/detail.php?id=65504",
        asOf: "2025",
      },
      {
        label: "U.S. EIA: Short-Term Energy Outlook, energy security (chokepoint flows)",
        href: "https://www.eia.gov/outlooks/steo/report/energysecurity/article.php",
        asOf: "May 2026",
      },
    ],
  },
  {
    title: "De-dollarization",
    body: "74% of central banks surveyed expect the US dollar's share of global reserves to be lower in five years, and a record 45% plan to increase their own gold holdings over the next year.",
    sources: [
      {
        label: "World Gold Council, Central Bank Gold Reserves Survey 2026",
        href: "https://www.gold.org/goldhub/research/central-bank-gold-reserves-survey-2026",
        asOf: "June 2026",
      },
    ],
  },
];

/** The one number shown for geopolitics on the /gold driver strip (sourced above). */
export const GEOPOLITICS_HEADLINE = {
  value: "74%",
  caption: "of central banks expect a smaller US dollar share of reserves in 5 years (WGC survey, 2026)",
};

/** Countries highlighted as real-world proof; tonnes come from the reserves table. */
export const GEOPOLITICS_PROOF: { iso3: string; title: string; body: string }[] = [
  {
    iso3: "POL",
    title: "Poland",
    body: "A frontline NATO state on Russia's border, and one of the largest official buyers in recent years. Its central bank presents gold as part of the country's financial security.",
  },
  {
    iso3: "CHN",
    title: "China",
    body: "Reports steady official purchases while its holdings of US Treasuries have trended down, and imports large volumes of bullion for private demand.",
  },
];

/* ---------------------------------------------------------------------------
 * Real rates explainer (numbers in the live strip come from FRED)
 * ------------------------------------------------------------------------- */

export const REAL_RATE_EXAMPLES = [
  {
    nominal: 5.28,
    inflation: 2.36,
    takeaway: "Bonds pay a solid return above inflation, so holding gold (which pays nothing) has a high opportunity cost.",
  },
  {
    nominal: 3.0,
    inflation: 5.0,
    takeaway: "Cash and bonds lose purchasing power, so the opportunity cost of holding gold disappears.",
  },
];

export const LONGTERMTRENDS_LINK: SourceLink = {
  label: "LongtermTrends: Gold vs. (inverted) real 10-year Treasury yield",
  href: "https://www.longtermtrends.com/gold-vs-real-yields/",
};

export type SupplyDemandItem = { label: string; note: string };

/** Light supply/demand preview. A full specialty page comes later. */
export const GOLD_SUPPLY: SupplyDemandItem[] = [
  {
    label: "Mine production",
    note: "Roughly three-quarters of annual supply. Slow to respond: a discovery typically takes a decade or more to become a producing mine.",
  },
  {
    label: "Recycling",
    note: "The flexible part of supply. Scrap selling tends to rise when prices spike.",
  },
];

export const GOLD_DEMAND: SupplyDemandItem[] = [
  {
    label: "Jewelry",
    note: "Historically the largest single category, led by China and India. Price-sensitive.",
  },
  {
    label: "Investment",
    note: "Bars, coins, and physically backed ETFs. The swing factor in most years.",
  },
  {
    label: "Central banks",
    note: "Reserve diversification. A structurally larger buyer than a decade ago.",
  },
  {
    label: "Technology",
    note: "Electronics and dental. Small and stable.",
  },
];

export const GOLD_SUPPLY_DEMAND_SOURCE = {
  label: "World Gold Council — Gold Demand Trends",
  href: "https://www.gold.org/goldhub/research/gold-demand-trends",
};

/* ===========================================================================
 * Physical page (/gold/physical) — docs/10-gold-physical.md
 * ========================================================================= */

export const PHYSICAL_INTRO =
  "Ways to own gold itself rather than mining companies: exchange-traded funds and trusts that hold bullion in a vault for you, or coins and bars bought from a dealer.";

export type VehicleStructure = "etf" | "trust" | "receipt";

/** Plain-language explanation of each fund structure (shown as cards above the table). */
export const VEHICLE_STRUCTURES: Record<VehicleStructure, { label: string; body: string }> = {
  etf: {
    label: "ETF",
    body: "Shares backed by gold in a vault. Large traders create and redeem shares every day, which keeps the price very close to the value of the gold behind it. Ordinary investors generally can't swap shares for metal.",
  },
  trust: {
    label: "Physical trust",
    body: "A trust that holds allocated bullion and rarely issues new units, so its price can drift above or below the value of its gold (a premium or discount). Unitholders can redeem for bars, subject to minimum sizes and fees.",
  },
  receipt: {
    label: "Exchange-traded receipt",
    body: "Receipts issued by the Royal Canadian Mint, a federal Crown corporation, for gold it stores. Holders can exchange receipts for Mint bars and coins, subject to minimums and fees.",
  },
};

/**
 * Explains when Premium appears. Ordinary ETFs usually stay near zero; we only
 * store dated issuer NAVs for the Sprott trust and Mint receipts (docs/10).
 */
export const PREMIUM_NOTE =
  "Premium is market price versus the issuer's dated NAV per share — positive means the fund trades above the published gold value, negative means below. We show it for the Sprott Physical Gold Trust and the Mint gold receipts, where the gap can persist. Ordinary ETFs usually stay near zero because large traders arbitrage them. We do not use undated Yahoo NAVs.";

export const PREMIUM_HISTORY_INTRO =
  "How far the market price has sat above or below each fund's published gold value (NAV). Useful for the Sprott trust and Mint receipts; ordinary ETFs are omitted because their gap is usually tiny.";

/** Hover hints for the fund table's column headers. */
export const VEHICLE_COLUMN_HINTS = {
  fee: "Annual expense ratio: the share of your holding the fund charges each year.",
  assets: "Total assets held by the fund, in its trading currency.",
  traded: "Average value of shares traded per day over the last 30 sessions. Higher means easier to buy and sell at a tight price.",
  redeem: "Whether ordinary unitholders can exchange units for physical metal.",
  premium: "Market price versus the issuer's dated NAV per share. Positive = premium; negative = discount.",
};

export const DEALER_NOTE =
  "A short, curated list, not endorsements, and no affiliate links. Dealers charge a premium over the gold price when you buy and pay below it when you sell back; storage and insurance are up to you unless the dealer offers them.";

/* ===========================================================================
 * Companies page (/gold/companies) — docs/11-gold-companies.md
 * ========================================================================= */

export const COMPANIES_INTRO =
  "Gold equities along the Lassonde curve — royalties, producers, developers, and explorers — plus miner ETFs for sector exposure. Royalty & streaming use a dedicated comps table; producers open to mines, dual P/NAV, and reported-vs-spot costs.";

export const REPORTED_VS_SPOT_NOTE =
  "Companies report AISC and often illustrate margins or NAV at a planning gold price. We store that assumption. Spot margin uses our latest gold futures close; assumption margin uses the company's price. We do not re-run a full NAV at spot yet.";

export const TIER_TABS: { id: string; label: string; href: string }[] = [
  { id: "all", label: "All", href: "/gold/companies" },
  { id: "royalty", label: "Royalty & Streaming", href: "/gold/royalties" },
  { id: "producer", label: "Producers", href: "/gold/companies?tier=producer" },
  { id: "developer", label: "Developers", href: "/gold/companies?tier=developer" },
  { id: "explorer", label: "Explorers", href: "/gold/companies?tier=explorer" },
  { id: "miner_etf", label: "Miner ETFs", href: "/gold/companies?tier=miner_etf" },
];

export const DETAIL_TABS: { id: string; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "valuation", label: "Valuation" },
  { id: "mines", label: "Mines" },
  { id: "management", label: "Management" },
  { id: "sources", label: "Sources" },
];

/** Assets tab label by Lassonde tier (URL id stays `mines`). */
export const ASSETS_TAB_LABEL: Record<string, string> = {
  royalty: "Portfolio",
  producer: "Mines",
  developer: "Project",
  explorer: "Properties",
};

export const ROLE_LABELS: Record<string, string> = {
  ceo: "Chief Executive Officer",
  cfo: "Chief Financial Officer",
  coo: "Chief Operating Officer",
  other: "Other",
};

export const SOURCE_KIND_LABELS: Record<string, string> = {
  aif: "AIF / 40-F",
  reserves: "Reserves & resources",
  presentation: "Corporate presentation",
  mda: "MD&A / results",
  other: "Other",
};

export const MINE_STATUS_LABELS: Record<string, string> = {
  operating: "Operating",
  construction: "Construction",
  development: "Development",
  care_maintenance: "Care & maintenance",
};

export const COMPANY_COLUMN_HINTS = {
  aisc: "All-in sustaining cost per ounce, as reported (company consolidated).",
  spotMargin: "Latest gold futures close minus reported AISC.",
  assumptionMargin: "Company planning gold price minus reported AISC.",
  reserves: "Proven and probable gold reserves, million ounces.",
  production: "Annual attributable production, thousand ounces.",
  reserveLife: "P&P reserves ÷ annual production.",
  nav: "Computed NAV (million USD): sum of mine NPVs after flat 30% tax + cash − debt.",
  pnavBaseline: "Market cap ÷ NAV at the trailing 3-year average gold close (GC=F).",
  pnavClose: "Market cap ÷ NAV at yesterday's gold futures close. After-tax mine DCF at 5%.",
  studyNpv: "Filed technical-report after-tax NPV (usually at 5%), at the study gold price.",
  studyGold: "Gold price assumed in the filed study NPV.",
  evOzPp: "Enterprise value ÷ P&P gold ounces. Cross-check for developers.",
  evOzMi: "Enterprise value ÷ Measured + Indicated gold ounces. Primary explorer screen.",
  resourcesMi: "Measured + Indicated gold resources, million ounces.",
  resourcesInf: "Inferred gold resources, million ounces (lower confidence).",
  runway: "Months of cash at recent burn — explorers need runway to the next catalyst.",
};

/** Stage haircuts for optional risked P/NAV (educational; headline stays unrisked). */
export const DEVELOPER_STAGE_RISK: Record<string, number> = {
  PEA: 0.3,
  PFS: 0.5,
  FS: 0.7,
  Construction: 0.85,
};

export const NAV_SCREENER_NOTE =
  "Baseline = trailing 3-year average GC=F close. Close = latest daily gold close. NAV = sum of mine NPVs (5% discount, flat 30% tax) + cash − debt. Peer producers without mine breakouts use a company-level proxy (marked Provisional). Developers use the same dual decks from study production and AISC, minus remaining initial capex.";

export const VALUATION_METHOD_NOTE =
  "Simple producing-asset DCF: after-tax cash flow = (gold − AISC) × production × (1 − 30% tax), flat over reserve life, discounted at 5%. No sustaining capex, closure, inflation, or country tax table yet. Mine AISC blanks use company consolidated AISC.";

export const DEVELOPER_VALUATION_NOTE =
  "ResourceBook dual P/NAV rebuilds study ounces and costs at our 3-year average and close gold decks (same 5% / 30% tax math as producers), then subtracts remaining initial capex. The filed study NPV is shown for reference at the study gold price. Risked P/NAV applies a stage haircut (PEA 0.3 / PFS 0.5 / FS 0.7 / Construction 0.85) — optional context, not the headline.";

export const EXPLORER_VALUATION_NOTE =
  "Explorers are screened on EV per Measured + Indicated ounce, cash, and runway — not a producing-asset DCF. Inferred ounces are shown separately and are not in the primary EV/oz multiple.";
