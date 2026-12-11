/**
 * Royalty detail — `/gold/royalties/[ticker]`
 * Same shell as companies detail: header, tabs, metric cards, portfolio, sources.
 */

import Link from "next/link";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { HubPageHeader } from "@/components/brand/HubPageHeader";
import { RoyaltyDetailTabs } from "@/components/royalties/RoyaltyDetailTabs";
import { ROYALTY_CONCEPTS, ROYALTIES_HOW_IT_WORKS } from "@/content/gold-royalties";
import {
  getRoyaltyProfile,
  listRoyaltySymbols,
  parseRoyaltyTab,
  type RoyaltyScreenerRow,
} from "@/lib/data/gold-royalties";
import {
  EMPTY,
  formatCompactPrice,
  formatNumber,
  formatPercent,
  formatPrice,
} from "@/lib/format";

type PageProps = {
  params: Promise<{ ticker: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export async function generateStaticParams() {
  return listRoyaltySymbols().map((ticker) => ({ ticker }));
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const symbol = decodeURIComponent((await params).ticker);
  const profile = await getRoyaltyProfile(symbol);
  if (!profile) return { title: "Royalty company" };
  return {
    title: `${profile.ticker} — ${profile.name}`,
    description: `${profile.name}: royalty portfolio, GEOs, valuation multiples, and beginner notes.`,
  };
}

export default async function RoyaltyDetailPage({ params, searchParams }: PageProps) {
  const symbol = decodeURIComponent((await params).ticker);
  const tab = parseRoyaltyTab((await searchParams).tab);
  const profile = await getRoyaltyProfile(symbol);
  if (!profile) notFound();

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-10">
      <div className="space-y-4">
        <p className="text-sm">
          <Link href="/gold/royalties" className="text-muted hover:text-accent-fg">
            ← Royalties
          </Link>
          {" · "}
          <Link href="/gold/companies" className="text-muted hover:text-accent-fg">
            Companies
          </Link>
        </p>
        <HubPageHeader
          slug="gold"
          eyebrow={`Royalty & streaming · ${profile.exchange}`}
          title={`${profile.ticker} — ${profile.name}`}
          intro={
            <p>
              {profile.livePrice != null && (
                <>
                  {formatPrice(profile.livePrice, profile.currency)}{" "}
                  <span className="text-muted">({formatPercent(profile.liveChangePct)})</span>
                </>
              )}
              {" · "}
              <a
                href={profile.website}
                target="_blank"
                rel="noopener"
                className="underline underline-offset-2 hover:text-accent-fg"
              >
                Company website
              </a>
            </p>
          }
        />
        {profile.comparabilityNote && (
          <p
            role="note"
            className="rounded-md border border-border bg-zinc-50 px-4 py-3 text-sm text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
          >
            {profile.comparabilityNote}
          </p>
        )}
        <RoyaltyDetailTabs symbol={profile.symbol} current={tab} />
      </div>

      {tab === "overview" && <OverviewPanel profile={profile} />}
      {tab === "valuation" && <ValuationPanel profile={profile} />}
      {tab === "portfolio" && <PortfolioPanel profile={profile} />}
      {tab === "learn" && <LearnPanel />}
      {tab === "sources" && <SourcesPanel profile={profile} />}
    </div>
  );
}

function OverviewPanel({ profile }: { profile: RoyaltyScreenerRow }) {
  return (
    <div className="space-y-8">
      <p className="max-w-3xl text-sm text-muted">{profile.summary}</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label={profile.geoLabel}
          value={formatNumber(profile.geoSoldFy2025, 0)}
          hint="FY2025"
          emphasize
        />
        <MetricCard
          label="Cash cost / GEO"
          value={
            profile.cashCostPerGeo != null ? formatPrice(profile.cashCostPerGeo, "USD", 0) : EMPTY
          }
          hint={profile.cashCostNote}
        />
        <MetricCard
          label="FY2025 revenue"
          value={`$${formatNumber(profile.revenueFy2025Musd, 0)}M`}
        />
        <MetricCard
          label="Market cap"
          value={formatCompactPrice(profile.liveMarketCap, profile.currency)}
        />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <InfoBlock title="Where the royalties sit" body={profile.regions} />
        <InfoBlock title="Where income comes from" body={profile.incomeSources} />
        <InfoBlock title="Who runs the mines" body={profile.operatorsNote} />
        <InfoBlock title="Commodity & geography mix" body={profile.geoCommodityMix} />
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <MetricCard
          label="Dividend yield"
          value={
            profile.dividendYieldPct != null ? `${formatNumber(profile.dividendYieldPct, 2)}%` : EMPTY
          }
          emphasize
        />
        <InfoBlock title="Asset concentration" body={profile.concentration} />
        <InfoBlock title="Growth pipeline" body={profile.growthPipeline} />
      </div>
    </div>
  );
}

function ValuationPanel({ profile }: { profile: RoyaltyScreenerRow }) {
  return (
    <div className="space-y-6">
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="min-w-full text-sm">
          <thead className="bg-surface text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th className="px-4 py-3">Metric</th>
              <th className="px-4 py-3 text-right">Value</th>
              <th className="px-4 py-3">Note</th>
            </tr>
          </thead>
          <tbody>
            <ValRow
              label="P/NAV @ close"
              value={
                (profile.livePnavClose ?? profile.pnavSpot) != null
                  ? `${formatNumber(profile.livePnavClose ?? profile.pnavSpot, 2)}x`
                  : EMPTY
              }
              note={
                profile.liveNavCloseMusd != null
                  ? `NAV $${formatNumber(profile.liveNavCloseMusd, 0)}M @ gold $${formatNumber(profile.liveGoldCloseUsd, 0)}. ${profile.pnavNote}`
                  : profile.pnavNote
              }
            />
            <ValRow
              label="P/NAV @ 3y avg"
              value={
                (profile.livePnavBaseline ?? profile.pnav3y) != null
                  ? `${formatNumber(profile.livePnavBaseline ?? profile.pnav3y, 2)}x`
                  : EMPTY
              }
              note={
                profile.liveNavBaselineMusd != null
                  ? `NAV $${formatNumber(profile.liveNavBaselineMusd, 0)}M @ 3y gold $${formatNumber(profile.liveGoldBaselineUsd, 0)}. Same GEO × cash-cost proxy as producers.`
                  : "Same GEO × cash-cost proxy as producers when NAV is computed."
              }
            />
            <ValRow
              label="EV / EBITDA"
              value={profile.evEbitda != null ? `${formatNumber(profile.evEbitda, 1)}x` : EMPTY}
              note="Trailing market multiple (~Nov 2026 snapshot)."
            />
            <ValRow
              label="Price / FCF"
              value={profile.pFcf != null ? `${formatNumber(profile.pFcf, 1)}x` : EMPTY}
              note={profile.pFcfNote ?? "Trailing."}
            />
            <ValRow
              label="Margin / GEO"
              value={
                profile.marginPerGeo != null ? formatPrice(profile.marginPerGeo, "USD", 0) : EMPTY
              }
              note={profile.marginNote}
            />
            <ValRow
              label="Depletion / revenue"
              value={formatPercent(profile.depletionToRevenue * 100)}
              note={`Depletion $${formatNumber(profile.depletionFy2025Musd, 1)}M`}
            />
            <ValRow
              label="Depletion / book"
              value={
                profile.depletionToBook != null ? formatPercent(profile.depletionToBook * 100) : EMPTY
              }
              note={
                profile.royaltyBookMusd != null
                  ? `Book $${formatNumber(profile.royaltyBookMusd, 0)}M`
                  : "Single royalty/stream book line not loaded."
              }
            />
            <ValRow
              label="Portfolio life (acct.)"
              value={
                profile.portfolioLifeYears != null
                  ? `${formatNumber(profile.portfolioLifeYears, 1)} yr`
                  : EMPTY
              }
              note={profile.portfolioLifeNote}
            />
            <ValRow
              label="Net debt / EV"
              value={
                profile.netDebtToEv != null ? formatPercent(profile.netDebtToEv * 100) : EMPTY
              }
              note={profile.netDebtNote}
            />
            <ValRow
              label="Enterprise value"
              value={
                profile.enterpriseValueUsd != null
                  ? formatCompactPrice(profile.enterpriseValueUsd, "USD")
                  : EMPTY
              }
              note="Snapshot; live mkt cap may differ."
            />
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted">
        Dual P/NAV uses ResourceBook royalty_proxy_v1 (GEO → production, cash cost/GEO → AISC, synthetic
        reserve life where noted). Market multiples are educational snapshots — prefer filings for GEOs
        and costs.
      </p>
    </div>
  );
}

function PortfolioPanel({ profile }: { profile: RoyaltyScreenerRow }) {
  return (
    <div className="space-y-6">
      <InfoBlock title="Portfolio overview" body={profile.incomeSources} />
      <ul className="grid gap-4 lg:grid-cols-2">
        {profile.assets.map((asset) => (
          <li key={`${asset.name}-${asset.region}`} className="rounded-lg border border-border bg-surface p-4">
            <h3 className="font-semibold text-zinc-900 dark:text-zinc-50">{asset.name}</h3>
            <p className="mt-1 text-xs text-muted">
              {asset.region} · {asset.commodity} · {asset.interest}
            </p>
            <p className="mt-2 text-sm text-muted">
              Operator: <span className="text-zinc-800 dark:text-zinc-200">{asset.operator}</span>
            </p>
          </li>
        ))}
      </ul>
      <p className="text-sm text-muted">
        Illustrative cornerstone interests — not a complete asset register. Operators run the mines;
        the royalty company collects contracted payments.
      </p>
    </div>
  );
}

function LearnPanel() {
  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-border bg-surface p-4">
        <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50">
          {ROYALTIES_HOW_IT_WORKS.title}
        </h2>
        <p className="mt-2 text-sm text-muted">{ROYALTIES_HOW_IT_WORKS.body}</p>
      </div>
      <dl className="grid gap-4 sm:grid-cols-2">
        {ROYALTY_CONCEPTS.map((concept) => (
          <div key={concept.id} className="rounded-lg border border-border bg-surface p-4">
            <dt className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">{concept.term}</dt>
            <dd className="mt-2 text-sm text-muted">{concept.plain}</dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-muted">
        New here? Start with royalty vs stream, then GEO, then cash cost / GEO. EV/EBITDA and P/FCF are
        cross-checks; street models still build asset-by-asset NAV.
      </p>
    </div>
  );
}

function SourcesPanel({ profile }: { profile: RoyaltyScreenerRow }) {
  return (
    <ul className="space-y-3">
      {profile.sources.map((source) => (
        <li key={source.label} className="rounded-lg border border-border bg-surface p-4 text-sm">
          {source.href ? (
            <a
              href={source.href}
              target="_blank"
              rel="noopener"
              className="font-medium underline underline-offset-2 hover:text-accent-fg"
            >
              {source.label}
            </a>
          ) : (
            <span className="font-medium">{source.label}</span>
          )}
          <p className="mt-1 text-muted">FY2025 results / annual disclosure compiled for ResourceBook.</p>
        </li>
      ))}
      <li className="rounded-lg border border-border bg-surface p-4 text-sm text-muted">
        Market multiples: StockAnalysis / S&P Global snapshot ~Nov 25–26 2026. Live price/mkt cap from
        Yahoo via ResourceBook when the ticker is seeded.
      </li>
    </ul>
  );
}

function MetricCard({
  label,
  value,
  hint,
  emphasize,
}: {
  label: string;
  value: string;
  hint?: string;
  emphasize?: boolean;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p
        className={`mt-1 font-semibold tabular-nums text-zinc-900 dark:text-zinc-50 ${
          emphasize ? "text-2xl" : "text-lg"
        }`}
      >
        {value}
      </p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

function InfoBlock({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">{title}</h2>
      <p className="mt-2 text-sm text-muted">{body}</p>
    </div>
  );
}

function ValRow({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <tr className="border-t border-border">
      <td className="px-4 py-3 font-medium">{label}</td>
      <td className="px-4 py-3 text-right tabular-nums font-medium">{value}</td>
      <td className="px-4 py-3 text-muted">{note}</td>
    </tr>
  );
}
