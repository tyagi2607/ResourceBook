/**
 * =============================================================================
 * Gold Royalties — `/gold/royalties`
 * =============================================================================
 *
 * Separate screener from /gold/companies, same layout vocabulary (header, section,
 * sortable table, source note). Includes beginner explainers for the royalty model.
 */

import type { Metadata } from "next";
import Link from "next/link";
import { HubPageHeader } from "@/components/brand/HubPageHeader";
import { RoyaltyTable } from "@/components/royalties/RoyaltyTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageSection as Section } from "@/components/ui/PageSection";
import { SourceNote } from "@/components/ui/SourceNote";
import {
  ROYALTIES_HOW_IT_WORKS,
  ROYALTIES_INTRO,
  ROYALTY_CONCEPTS,
} from "@/content/gold-royalties";
import { getRoyaltyScreenerRows } from "@/lib/data/gold-royalties";

const royaltiesDescription =
  "Compare Franco-Nevada, Wheaton, Royal Gold, OR Royalties, and Elemental. Beginner guide to royalties, streams, GEOs, and valuation metrics.";

export const metadata: Metadata = {
  title: "Gold Royalties — Royalty & Streaming Companies",
  description: royaltiesDescription,
  openGraph: {
    title: "Gold Royalties — Royalty & Streaming Companies",
    description: royaltiesDescription,
  },
};

export default async function GoldRoyaltiesPage() {
  const rows = await getRoyaltyScreenerRows();

  return (
    <div className="mx-auto max-w-6xl space-y-10 px-4 py-10">
      <div className="space-y-6">
        <HubPageHeader
          slug="gold"
          eyebrow="Gold hub"
          title="Gold royalties"
          intro={
            <p>
              {ROYALTIES_INTRO}{" "}
              <Link href="/gold/companies" className="underline underline-offset-2 hover:text-accent-fg">
                Mining companies screener
              </Link>
              .
            </p>
          }
        />
      </div>

      <Section title={ROYALTIES_HOW_IT_WORKS.title} intro={ROYALTIES_HOW_IT_WORKS.body}>
        <dl className="grid gap-4 sm:grid-cols-2">
          {ROYALTY_CONCEPTS.map((concept) => (
            <div
              key={concept.id}
              id={concept.id}
              className="scroll-mt-24 rounded-lg border border-border bg-surface p-4"
            >
              <dt className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">{concept.term}</dt>
              <dd className="mt-2 text-sm text-muted">{concept.plain}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section
        title="Royalty & streaming comps"
        intro="Click a column to sort. Open a ticker for portfolio geography, operators, valuation multiples, and sources. Elemental carries an EMX fair-value step-up flag — book metrics are not fully comparable to the seniors."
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
            { label: "Company FY2025 MD&A / AIF / 10-K / 40-F (GEOs, costs, depletion, books)" },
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
    </div>
  );
}
