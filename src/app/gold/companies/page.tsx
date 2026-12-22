/**
 * =============================================================================
 * Gold Companies — `/gold/companies`
 * =============================================================================
 *
 * JOB (PLAN.md §4.4): equities by Lassonde tier + miner ETFs (not physical metal).
 *
 * Tabs live in the URL (`?tier=`), so a filtered view can be bookmarked.
 * Every tab, including Royalty & Streaming, swaps the table on this page.
 * Click a ticker to open the matching detail page.
 *
 * Design: docs/11-gold-companies.md.
 */

import type { Metadata } from "next";
import { HubPageHeader } from "@/components/brand/HubPageHeader";
import { CompanyTable } from "@/components/companies/CompanyTable";
import { MinerEtfTable } from "@/components/companies/MinerEtfTable";
import { TierTabs } from "@/components/companies/TierTabs";
import { RoyaltyTable } from "@/components/royalties/RoyaltyTable";
import { EmptyState, LoadErrorState } from "@/components/ui/EmptyState";
import { PageSection as Section } from "@/components/ui/PageSection";
import { SourceNote } from "@/components/ui/SourceNote";
import { COMPANIES_INTRO, NAV_SCREENER_NOTE, REPORTED_VS_SPOT_NOTE } from "@/content/gold";
import {
  getCompanies,
  getGoldSpotUsd,
  getMinerEtfs,
  parseTier,
  type CompanyTier,
  type ScreenerTab,
} from "@/lib/data/gold-companies";
import { getRefreshTimes } from "@/lib/data/gold-macro";
import { getRoyaltyScreenerRows } from "@/lib/data/gold-royalties";
import { formatDate, formatPrice } from "@/lib/format";

const companiesDescription =
  "Compare gold royalties, producers, developers, explorers, and miner ETFs. Open a producer for mine-level costs and reported-vs-spot margins.";

export const metadata: Metadata = {
  title: "Gold Companies — Equities & Miner ETFs",
  description: companiesDescription,
  openGraph: {
    title: "Gold Companies — Equities & Miner ETFs",
    description: companiesDescription,
  },
};

export default async function GoldCompaniesPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const tier = parseTier(params.tier);
  const [spot, refreshed] = await Promise.all([getGoldSpotUsd(), getRefreshTimes()]);

  return (
    <div className="mx-auto max-w-6xl space-y-10 px-4 py-10">
      <div className="space-y-6">
        <HubPageHeader
          slug="gold"
          eyebrow="Gold hub"
          title="Gold companies"
          intro={<p>{COMPANIES_INTRO}</p>}
        />
        <TierTabs current={tier} />
        {spot && (
          <p className="text-sm text-muted">
            Gold close (GC=F): {formatPrice(spot.price, "USD", 0)} · {formatDate(spot.asOf)}. Used for close
            AISC margins and P/NAV @ close.
          </p>
        )}
      </div>

      {tier === "miner_etf" ? (
        <MinerEtfSection updatedAt={refreshed.yahoo_daily} />
      ) : tier === "royalty" ? (
        <RoyaltySection />
      ) : (
        <EquitySection tier={tier} spotUsd={spot?.price ?? null} updatedAt={refreshed.yahoo_daily} />
      )}
    </div>
  );
}

async function RoyaltySection() {
  const rows = await getRoyaltyScreenerRows();
  return (
    <Section
      title="Royalty & streaming"
      intro="Click a column to sort. Open a ticker for portfolio geography, operators, valuation multiples, and sources. These names use royalty metrics (GEOs, cash cost, P/NAV), so they sit on their own tab."
    >
      {rows.length === 0 ? (
        <EmptyState
          title="No royalty profiles loaded"
          description="Profiles are compiled from company filings. They will appear here once seeded."
        />
      ) : (
        <RoyaltyTable rows={rows} />
      )}
      <SourceNote
        sources={[
          { label: "Royalty fundamentals table, updated from filings when a publish passes its checks" },
          { label: "Yahoo Finance via ResourceBook companies table when available (price, market cap)" },
          {
            label:
              "Market multiples snapshot ~Nov 25–26 2026 (StockAnalysis / S&P Global) for EV/EBITDA, P/FCF, yields",
          },
        ]}
      >
        <p>
          Dual P/NAV uses the same after-tax DCF engine as producers (royalty_proxy_v1): GEO volume × cash
          cost per GEO, synthetic 20-year life where reserves are not filed as Moz. Cash cost / GEO is
          disclosed for Franco-Nevada and Wheaton; Royal Gold and OR use cost-of-sales proxies; Elemental
          seeds near-zero cash cost (royalty-heavy book).
        </p>
      </SourceNote>
    </Section>
  );
}

async function EquitySection({
  tier,
  spotUsd,
  updatedAt,
}: {
  tier: ScreenerTab;
  spotUsd: number | null;
  updatedAt?: string;
}) {
  const equityTier = tier === "all" ? null : (tier as CompanyTier);
  const companies = await getCompanies(equityTier, spotUsd);

  // All + Producers show cost/reserve columns (blanks sort last for non-producers on All).
  const showProducerMetrics = tier === "all" || tier === "producer";
  const showDeveloperMetrics = tier === "developer";
  const showExplorerMetrics = tier === "explorer";

  return (
    <Section
      title={tier === "all" ? "Equities" : "Companies"}
      intro={
        tier === "all" ? (
          <>
            Click a column to sort. All shows producers, developers, and explorers. Royalty &amp;
            streaming names use different metrics, so they have their own tab. Use Developers /
            Explorers for study P/NAV and EV/oz screens.
          </>
        ) : tier === "developer" ? (
          "Dual P/NAV at ResourceBook gold decks, filed study NPV for reference, and EV per P&P ounce. Open a ticker for the full valuation bridge."
        ) : tier === "explorer" ? (
          "Explorers screen on EV per Measured + Indicated ounce, cash runway, and the latest assay note — not a producing-asset NAV."
        ) : (
          "Click a column to sort. Open a ticker for dual P/NAV, mines, and sources. Peer fundamentals marked provisional until Gemini/filings replace them."
        )
      }
    >
      {companies === null ? (
        <LoadErrorState what="Company data" />
      ) : companies.length === 0 ? (
        <EmptyState
          title="No companies in this tier yet"
          description="Try another tab, or check back after the next seed update."
        />
      ) : (
        <CompanyTable
          companies={companies}
          showTier={tier === "all"}
          showProducerMetrics={showProducerMetrics}
          showDeveloperMetrics={showDeveloperMetrics}
          showExplorerMetrics={showExplorerMetrics}
        />
      )}
      <SourceNote
        sources={[
          { label: "Yahoo Finance (prices, market cap, GC=F; delayed)" },
          {
            label:
              "Company filings and IR materials, compiled by ResourceBook (AISC, reserves, production). Verify with the issuer",
          },
          { label: "ResourceBook mine DCF (NAV / P/NAV at 3y avg and close)" },
        ]}
        updatedAt={updatedAt}
      >
        <p>{NAV_SCREENER_NOTE}</p>
        <p className="mt-2">{REPORTED_VS_SPOT_NOTE}</p>
      </SourceNote>
    </Section>
  );
}

async function MinerEtfSection({ updatedAt }: { updatedAt?: string }) {
  const funds = await getMinerEtfs();
  return (
    <Section
      title="Miner ETFs"
      intro="Funds that hold mining shares (sector beta), not physical gold. Physical-metal ETFs live on the Physical page."
    >
      {funds === null ? (
        <LoadErrorState what="Miner ETF data" />
      ) : funds.length === 0 ? (
        <EmptyState
          title="No miner ETFs listed yet"
          description="Physical-metal funds live on the Physical page; miner ETFs will show here when seeded."
        />
      ) : (
        <MinerEtfTable funds={funds} />
      )}
      <SourceNote
        sources={[
          { label: "Yahoo Finance (prices, fund assets; delayed)" },
          { label: "Issuer websites, compiled by ResourceBook (fees, holdings summary)" },
        ]}
        updatedAt={updatedAt}
      />
    </Section>
  );
}
