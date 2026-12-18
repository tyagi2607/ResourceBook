/**
 * Gold royalties hub — beginner explainers + curated FY2025 / market snapshot.
 * Royalty screener lives on `/gold/companies?tier=royalty`; detail is `/gold/royalties/[ticker]`.
 */

export const ROYALTIES_INTRO =
  "Royalty and streaming companies finance mines and get paid in metal or cash — without digging, staffing, or running the pit. This page screens the seniors plus Elemental the same way the Companies page screens miners, with plain-language notes for first-time readers.";

export const ROYALTIES_HOW_IT_WORKS = {
  title: "How a royalty company makes money",
  body: "A miner needs cash to build or expand a mine. Instead of (or alongside) a bank loan, they sell a royalty or stream to a specialist. The royalty company pays upfront. Later, when the mine produces, the royalty company receives a cut of revenue or metal — often for the life of the mine — while the miner keeps day-to-day operations. If gold prices rise, those payments usually rise too. If the mine underperforms, the royalty company still has no workers, trucks, or fuel bills of its own.",
};

export const ROYALTY_CONCEPTS: {
  id: string;
  term: string;
  plain: string;
}[] = [
  {
    id: "royalty-vs-stream",
    term: "Royalty vs stream",
    plain:
      "A royalty is usually a percentage of mine revenue or profit (for example a 2% net smelter return) paid in cash, with almost no ongoing cost to the royalty holder. A stream is a contract to buy a share of future metal production at a fixed or capped price per ounce — more like a prepaid metal purchase. Streams often show a “cash cost per GEO”; pure royalties sit near zero ongoing cost.",
  },
  {
    id: "geo",
    term: "GEO (gold equivalent ounce)",
    plain:
      "A reporting unit that converts silver, copper, and other payments into “as if gold” ounces so one portfolio can be compared as a single volume number. Each company uses its own price assumptions — GEO counts are not GAAP and are not perfectly comparable across issuers.",
  },
  {
    id: "geo-sold",
    term: "GEOs sold / earned / produced",
    plain:
      "Sold or earned means ounces tied to revenue in the period. Produced (Wheaton) means attributable metal mined before delivery lag. Franco-Nevada also shows Net GEOs — sold ounces after subtracting cash costs expressed in gold ounces.",
  },
  {
    id: "depletion",
    term: "Depletion",
    plain:
      "Accounting wear-and-tear on the royalty or stream asset on the balance sheet. It is non-cash: cash still came in, but book value of the contract is written down as ounces are delivered. Large depletion can make GAAP earnings look weak even when cash flow is strong.",
  },
  {
    id: "nav",
    term: "NAV and P/NAV",
    plain:
      "Net asset value is a sum-of-parts estimate of what the portfolio of royalties and streams is worth (discounted future cash flows, minus overhead, plus net cash). Price / NAV compares the share price to that estimate. ResourceBook runs the same dual P/NAV as producers (3-year average gold and latest close) using GEOs and cash cost per GEO as the company-proxy inputs.",
  },
  {
    id: "cash-cost-geo",
    term: "Cash cost per GEO",
    plain:
      "For streamers, the ongoing dollars paid to the miner per gold-equivalent ounce sold. Margin per GEO is roughly realized gold price minus that cash cost (before tax and corporate overhead). Royalty-heavy books often disclose a cash margin % instead of a unit cost.",
  },
];

export const ROYALTY_METRIC_HINTS: Record<string, string> = {
  pnavBaseline: "Share price ÷ estimated NAV at a 3-year average gold deck (when modeled).",
  pnavClose: "Share price ÷ estimated NAV at the latest gold close (when modeled).",
  evEbitda: "Enterprise value ÷ trailing EBITDA — cash-earnings multiple.",
  pFcf: "Market cap ÷ free cash flow. Stream purchases can make FCF negative even when operations are healthy.",
  geoSold: "FY2025 gold-equivalent ounces sold or earned (issuer definition).",
  cashCostGeo: "Ongoing cash cost per GEO sold, when disclosed.",
  marginGeo: "Cash operating margin per GEO, or implied from cash margin %.",
  depletionRev: "FY depletion (or D&D) ÷ FY revenue.",
  depletionBv: "FY depletion ÷ year-end royalty/stream book value (rough accounting life).",
  portfolioLife: "Rough remaining life: book ÷ depletion, or disclosed reserve life where noted.",
  divYield: "Trailing / indicated dividend yield.",
  netDebtEv: "Net debt ÷ enterprise value. Negative means net cash.",
  concentration: "How dependent revenue or GEOs are on top assets.",
  growth: "Near-term GEO or revenue growth narrative from guidance.",
  mix: "Commodity and region mix of the portfolio.",
};

export type RoyaltySymbol = "FNV" | "WPM" | "RGLD" | "OR" | "ELE";

export type RoyaltyAsset = {
  name: string;
  region: string;
  commodity: string;
  interest: string;
  operator: string;
};

export type RoyaltyProfile = {
  symbol: RoyaltySymbol;
  ticker: string;
  name: string;
  exchange: string;
  website: string;
  summary: string;
  regions: string;
  incomeSources: string;
  operatorsNote: string;
  comparabilityNote?: string;
  /** Curated market snapshot (USD), ~Nov 2026 — overwritten by live quote when available. */
  priceUsd: number | null;
  marketCapUsd: number | null;
  enterpriseValueUsd: number | null;
  pnavSpot: number | null;
  pnav3y: number | null;
  pnavNote: string;
  evEbitda: number | null;
  pFcf: number | null;
  pFcfNote?: string;
  geoSoldFy2025: number;
  geoLabel: string;
  cashCostPerGeo: number | null;
  cashCostNote: string;
  marginPerGeo: number | null;
  marginNote: string;
  revenueFy2025Musd: number;
  depletionFy2025Musd: number;
  royaltyBookMusd: number | null;
  depletionToRevenue: number;
  depletionToBook: number | null;
  portfolioLifeYears: number | null;
  portfolioLifeNote: string;
  dividendYieldPct: number | null;
  netDebtToEv: number | null;
  netDebtNote: string;
  concentration: string;
  growthPipeline: string;
  geoCommodityMix: string;
  assets: RoyaltyAsset[];
  sources: { label: string; href?: string }[];
};

/** FY2025 operating metrics + ~Nov 25–26 2026 market multiples (StockAnalysis / filings). */
export const ROYALTY_PROFILES: RoyaltyProfile[] = [
  {
    symbol: "FNV",
    ticker: "FNV",
    name: "Franco-Nevada Corporation",
    exchange: "NYSE",
    website: "https://www.franco-nevada.com/",
    summary:
      "Largest diversified royalty and streaming senior. Precious metals plus a Diversified book (energy and iron ore). Debt-free culture; GEOs sold and Net GEOs disclosed.",
    regions: "Americas-heavy (South America, Canada, U.S.), with Rest of World precious and energy assets.",
    incomeSources:
      "Mix of streams and royalties on gold/silver/PGMs, plus Diversified revenue from U.S. energy and iron ore (e.g. LIORC). FY2025: 519k GEOs sold; ~90% precious in recent mix.",
    operatorsNote:
      "Payments depend on third-party operators (e.g. Antamina, Candelaria, Guadalupe-Palmarejo). Franco-Nevada does not operate the mines.",
    priceUsd: 244.76,
    marketCapUsd: 47.18e9,
    enterpriseValueUsd: 45.95e9,
    pnavSpot: null,
    pnav3y: null,
    pnavNote: "Street P/NAV often ~2–3x for FNV; live dual NAV from royalty_proxy_v1 when computed.",
    evEbitda: 21.3,
    pFcf: 40.7,
    geoSoldFy2025: 519106,
    geoLabel: "GEOs sold",
    cashCostPerGeo: 325,
    cashCostNote: "Disclosed Cash Costs / GEO sold.",
    marginPerGeo: null,
    marginNote: "Adj. EBITDA margin 90.9% FY2025; Net GEOs 469,819 after cash costs.",
    revenueFy2025Musd: 1822.8,
    depletionFy2025Musd: 306.7,
    royaltyBookMusd: 6043.1,
    depletionToRevenue: 306.7 / 1822.8,
    depletionToBook: 306.7 / 6043.1,
    portfolioLifeYears: 6043.1 / 306.7,
    portfolioLifeNote: "Accounting life ≈ book ÷ D&D (~19.7y). Not reserve life.",
    dividendYieldPct: 0.72,
    netDebtToEv: -0.027,
    netDebtNote: "Net cash (EV below market cap).",
    concentration: "Diversified across many assets; Cobre Panamá still a known optionality/risk.",
    growthPipeline: "2026 GEO guidance 510–570k; five-year outlook higher if assets ramp; no Cobre Panamá in base case.",
    geoCommodityMix: "Precious metals dominant; Diversified ~10% of GEO guidance mix (energy, iron ore).",
    assets: [
      {
        name: "Candelaria stream / related",
        region: "Chile",
        commodity: "Gold / copper by-product framing",
        interest: "Precious metals stream",
        operator: "Lundin Mining",
      },
      {
        name: "Antamina",
        region: "Peru",
        commodity: "Silver (GEO)",
        interest: "Royalty / stream interest",
        operator: "Glencore / Teck / others (JV)",
      },
      {
        name: "Guadalupe-Palmarejo",
        region: "Mexico",
        commodity: "Gold",
        interest: "Stream",
        operator: "Coeur Mining",
      },
      {
        name: "U.S. Energy portfolio",
        region: "United States",
        commodity: "Oil & gas",
        interest: "Royalty / WI style Diversified",
        operator: "Various E&P operators",
      },
    ],
    sources: [
      { label: "FNV FY2025 MD&A / 40-F AIF", href: "https://www.franco-nevada.com/" },
    ],
  },
  {
    symbol: "WPM",
    ticker: "WPM",
    name: "Wheaton Precious Metals Corp.",
    exchange: "NYSE",
    website: "https://www.wheatonpm.com/",
    summary:
      "Premier pure-play precious metals streamer. Buys metal from mines at a fixed/low ongoing cost; reports GEOs produced and sold, plus PBND delivery lag.",
    regions: "Global streams with large South American weight (e.g. Salobo, Antamina, Peñasquito regionally).",
    incomeSources:
      "Almost entirely streams: gold, silver, palladium, cobalt. FY2025 revenue ~62% gold / 36% silver.",
    operatorsNote:
      "Counterparties include Vale (Salobo), Glencore/partners (Antamina), Newmont (Peñasquito), and others. Wheaton does not operate mines.",
    priceUsd: 122.6,
    marketCapUsd: 55.56e9,
    enterpriseValueUsd: 57.02e9,
    pnavSpot: null,
    pnav3y: null,
    pnavNote: "Street often values WPM on NAV + cash-flow blend; live dual NAV from royalty_proxy_v1 when computed.",
    evEbitda: 19.5,
    pFcf: null,
    pFcfNote: "Vendor FCF negative when large stream acquisitions count as capex; use P/OCF (~20x) instead.",
    geoSoldFy2025: 651311,
    geoLabel: "GEOs sold (produced 689,864)",
    cashCostPerGeo: 514,
    cashCostNote: "Disclosed average cash costs / GEO.",
    marginPerGeo: 3040,
    marginNote: "Disclosed cash operating margin / GEO sold FY2025.",
    revenueFy2025Musd: 2314.6,
    depletionFy2025Musd: 303.9,
    royaltyBookMusd: 7397.1,
    depletionToRevenue: 303.9 / 2314.6,
    depletionToBook: 303.9 / 7397.1,
    portfolioLifeYears: 7397.1 / 303.9,
    portfolioLifeNote: "Accounting life ≈ mineral stream interests ÷ depletion (~24.3y).",
    dividendYieldPct: 0.64,
    netDebtToEv: 0.026,
    netDebtNote: "Modest net debt vs EV after growth financing.",
    concentration: "Salobo and other cornerstone streams drive a large share of ounces.",
    growthPipeline: "2026 production guidance 860–940k GEOs; long-term outlook toward ~1.2M GEOs by 2030.",
    geoCommodityMix: "Gold and silver dominate; small Pd and cobalt.",
    assets: [
      {
        name: "Salobo",
        region: "Brazil",
        commodity: "Gold",
        interest: "Gold stream",
        operator: "Vale",
      },
      {
        name: "Antamina",
        region: "Peru",
        commodity: "Silver",
        interest: "Silver stream",
        operator: "Antamina JV",
      },
      {
        name: "Peñasquito",
        region: "Mexico",
        commodity: "Silver",
        interest: "Silver stream",
        operator: "Newmont",
      },
      {
        name: "Constancia",
        region: "Peru",
        commodity: "Gold / silver",
        interest: "Stream",
        operator: "Hudbay",
      },
    ],
    sources: [
      { label: "WPM FY2025 results / AIF", href: "https://www.wheatonpm.com/" },
    ],
  },
  {
    symbol: "RGLD",
    ticker: "RGLD",
    name: "Royal Gold Inc.",
    exchange: "NASDAQ",
    website: "https://www.royalgold.com/",
    summary:
      "U.S.-listed senior with streams and royalties. FY2025 included Sandstorm/Horizon portfolio addition and Kansanshi stream contribution.",
    regions: "Diversified Americas and international principal properties.",
    incomeSources:
      "FY2025 revenue ~78% gold / 12% silver / 7% copper; stream vs royalty revenue roughly two-thirds / one-third.",
    operatorsNote:
      "Operators include Barrick (Cortez / Pueblo Viejo region), IAMGOLD (Côté), First Quantum (Kansanshi), and others.",
    priceUsd: 241.28,
    marketCapUsd: 20.4e9,
    enterpriseValueUsd: 20.36e9,
    pnavSpot: null,
    pnav3y: null,
    pnavNote: "Often screens cheaper on P/NAV vs FNV/WPM; live dual NAV from royalty_proxy_v1 when computed.",
    evEbitda: 14.0,
    pFcf: 17.5,
    geoSoldFy2025: 300300,
    geoLabel: "GEOs sold",
    cashCostPerGeo: 436,
    cashCostNote: "Not disclosed as cash cost/GEO. Proxy: COS ex-DD&A ÷ GEOs (~$436).",
    marginPerGeo: null,
    marginNote: "Adj. EBITDA margin 82% FY2025.",
    revenueFy2025Musd: 1030.5,
    depletionFy2025Musd: 177.1,
    royaltyBookMusd: null,
    depletionToRevenue: 177.1 / 1030.5,
    depletionToBook: null,
    portfolioLifeYears: null,
    portfolioLifeNote: "Stream/royalty gross book not pulled as a single line here; DD&A $177M FY2025.",
    dividendYieldPct: 0.87,
    netDebtToEv: 0.002,
    netDebtNote: "YE2025 cash ~$234M, debt ~$895M — watch net debt as deals digest.",
    concentration: "Principal properties list is long; Sandstorm/Horizon assets added late 2025.",
    growthPipeline: "Integration of acquired portfolios + operator expansions (e.g. Côté, Kansanshi).",
    geoCommodityMix: "Gold-led with silver and copper GEOs.",
    assets: [
      {
        name: "Mount Milligan / principal streams",
        region: "Canada / multi",
        commodity: "Gold / copper",
        interest: "Stream",
        operator: "Centerra and others",
      },
      {
        name: "Pueblo Viejo",
        region: "Dominican Republic",
        commodity: "Gold",
        interest: "Stream / royalty interests",
        operator: "Barrick / Newmont",
      },
      {
        name: "Kansanshi",
        region: "Zambia",
        commodity: "Gold",
        interest: "Gold stream",
        operator: "First Quantum",
      },
      {
        name: "Côté Gold",
        region: "Canada",
        commodity: "Gold",
        interest: "Royalty",
        operator: "IAMGOLD",
      },
    ],
    sources: [
      { label: "RGLD FY2025 10-K / earnings release", href: "https://www.royalgold.com/" },
    ],
  },
  {
    symbol: "OR",
    ticker: "OR",
    name: "OR Royalties Inc.",
    exchange: "NYSE",
    website: "https://www.orroyalties.com/",
    summary:
      "Formerly Osisko Gold Royalties. Royalty-weighted precious book anchored by Canadian Malartic; very high cash margins.",
    regions: "Canada-centered with South America and other international royalties/streams.",
    incomeSources:
      "FY2025: 80.8k GEOs earned; royalties ~$177M revenue vs streams ~$100M; ~95% precious GEOs.",
    operatorsNote:
      "Largest GEO contributor Canadian Malartic Complex (Agnico Eagle). Other operators include Mantos (Capstone), CSA (Harmony), and others.",
    priceUsd: 32.97,
    marketCapUsd: 6.13e9,
    enterpriseValueUsd: 6.29e9,
    pnavSpot: null,
    pnav3y: null,
    pnavNote: "Mid-tier P/NAV usually below FNV/WPM; live dual NAV from royalty_proxy_v1 when computed.",
    evEbitda: 18.1,
    pFcf: 19.4,
    geoSoldFy2025: 80775,
    geoLabel: "GEOs earned",
    cashCostPerGeo: 113,
    cashCostNote: "Not disclosed as cash cost/GEO. Proxy: COS ÷ GEOs (~$113).",
    marginPerGeo: null,
    marginNote: "Cash margin 96.7% of revenue FY2025.",
    revenueFy2025Musd: 277.4,
    depletionFy2025Musd: 35.8,
    royaltyBookMusd: null,
    depletionToRevenue: 35.8 / 277.4,
    depletionToBook: null,
    portfolioLifeYears: null,
    portfolioLifeNote: "Use asset R&R for life; depletion $35.8M on high-margin royalty book.",
    dividendYieldPct: 0.76,
    netDebtToEv: 0.025,
    netDebtNote: "YE2025 debt-free with cash; later TTM may show modest net debt.",
    concentration: "Top 10 assets ~90% of GEOs; Canadian Malartic alone ~32k GEOs.",
    growthPipeline: "2026 GEO guidance 80–90k; 2030 outlook 120–135k GEOs.",
    geoCommodityMix: "~65% gold GEOs / ~30% silver AuEq / rest copper & other (FY2025).",
    assets: [
      {
        name: "Canadian Malartic Complex",
        region: "Québec, Canada",
        commodity: "Gold",
        interest: "NSR royalty",
        operator: "Agnico Eagle",
      },
      {
        name: "Mantos Blancos",
        region: "Chile",
        commodity: "Silver",
        interest: "Silver stream",
        operator: "Capstone Copper",
      },
      {
        name: "Éléonore",
        region: "Québec, Canada",
        commodity: "Gold",
        interest: "Royalty",
        operator: "Newmont",
      },
      {
        name: "CSA",
        region: "Australia",
        commodity: "Silver / copper",
        interest: "Streams",
        operator: "Harmony",
      },
    ],
    sources: [
      { label: "OR FY2025 MD&A / AIF", href: "https://www.orroyalties.com/" },
    ],
  },
  {
    symbol: "ELE",
    ticker: "ELE",
    name: "Elemental Royalty Corporation",
    exchange: "NASDAQ",
    website: "https://www.elementalroyalty.com/",
    summary:
      "Mid-tier royalty company after the Nov 2025 EMX merger. Royalty-heavy with royalty-generation DNA; copper via Caserones. Smaller scale than the seniors.",
    regions: "Australia, West Africa, Türkiye, U.S., Chile (Caserones), Serbia (Timok), plus EMX generative footprint.",
    incomeSources:
      "Producing royalties (Bonikro, Karlawinda, Korali-Sud, etc.) plus EMX assets from mid-Nov 2025. Reports GEOs sold and revenue + attributable Caserones.",
    operatorsNote:
      "Operators include Capricorn (Karlawinda), Allied / partners (Korali-Sud), Lundin (Caserones via SLM), and EMX counterparties. Elemental does not operate mines.",
    comparabilityNote:
      "Not fully comparable to seniors on book-value metrics: EMX royalty interests were stepped up to ~$490M fair value from ~$48M EMX book (~10×), which inflates royalty book and depresses P/B and book÷depletion life.",
    priceUsd: 12.6,
    marketCapUsd: 0.96e9,
    enterpriseValueUsd: 0.926e9,
    pnavSpot: null,
    pnav3y: null,
    pnavNote: "No official filed NAV. Company IR has cited ~1.2x P/NAV; third parties vary. Use EV/EBITDA and P/B with care.",
    evEbitda: 18.3,
    pFcf: 18.0,
    geoSoldFy2025: 14285,
    geoLabel: "GEOs sold",
    cashCostPerGeo: null,
    cashCostNote: "Not disclosed — royalty-heavy book with negligible ongoing metal purchase costs.",
    marginPerGeo: null,
    marginNote: "No margin/GEO. Watch adj. EBITDA ($34.9M FY2025) and G&A ($16.5M).",
    revenueFy2025Musd: 43.6,
    depletionFy2025Musd: 16.3,
    royaltyBookMusd: 808.7,
    depletionToRevenue: 16.3 / 43.6,
    depletionToBook: 16.3 / 808.7,
    portfolioLifeYears: 808.7 / 16.3,
    portfolioLifeNote: "~50y accounting life is misleading post EMX fair-value step-up.",
    dividendYieldPct: 0.71,
    netDebtToEv: -0.036,
    netDebtNote: "YE2025 net cash; revolver undrawn.",
    concentration: "Bonikro, Karlawinda, Korali-Sud were key pre-EMX; EMX adds Timok, Leeville, Gediktepe, etc.",
    growthPipeline: "2026 GEO guidance 17–21k; EMX full-year contribution and generative royalties.",
    geoCommodityMix: "Gold-led royalties with material copper exposure via Caserones / Timok.",
    assets: [
      {
        name: "Karlawinda",
        region: "Australia",
        commodity: "Gold",
        interest: "Royalty",
        operator: "Capricorn Metals",
      },
      {
        name: "Bonikro",
        region: "Côte d’Ivoire",
        commodity: "Gold",
        interest: "Royalty",
        operator: "Allied Gold / partners",
      },
      {
        name: "Caserones",
        region: "Chile",
        commodity: "Copper",
        interest: "Effective NSR via SLM California",
        operator: "Lundin Mining",
      },
      {
        name: "Timok",
        region: "Serbia",
        commodity: "Copper / gold",
        interest: "Royalty (EMX)",
        operator: "Zijin",
      },
    ],
    sources: [
      { label: "ELE FY2025 MD&A / AIF / 40-F", href: "https://www.elementalroyalty.com/" },
    ],
  },
];

export const ROYALTY_DETAIL_TABS: { id: string; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "valuation", label: "Valuation" },
  { id: "portfolio", label: "Portfolio" },
  { id: "learn", label: "Learn" },
  { id: "sources", label: "Sources" },
];
