/**
 * RoyaltyTable — screener for the Royalty & Streaming tab on /gold/companies.
 */

import { DataTable, type Column, type Row } from "@/components/ui/DataTable";
import { ROYALTY_METRIC_HINTS } from "@/content/gold-royalties";
import type { RoyaltyScreenerRow } from "@/lib/data/gold-royalties";
import { EMPTY, formatCompactPrice, formatNumber, formatPercent, formatPrice } from "@/lib/format";

function formatMultiple(value: number | null, digits = 1): string {
  return value != null ? `${formatNumber(value, digits)}x` : EMPTY;
}

export function RoyaltyTable({ rows }: { rows: RoyaltyScreenerRow[] }) {
  const hasDualNav = rows.some((r) => r.livePnavClose != null || r.livePnavBaseline != null);

  const columns: Column[] = [
    { key: "ticker", label: "Ticker" },
    ...(hasDualNav
      ? [
          {
            key: "pnavBaseline",
            label: "P/NAV @ 3y",
            align: "right" as const,
            hint: ROYALTY_METRIC_HINTS.pnavBaseline,
          },
          {
            key: "pnavClose",
            label: "P/NAV @ close",
            align: "right" as const,
            hint: ROYALTY_METRIC_HINTS.pnavClose,
          },
        ]
      : []),
    {
      key: "evEbitda",
      label: "EV/EBITDA",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.evEbitda,
    },
    {
      key: "pFcf",
      label: "P/FCF",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.pFcf,
    },
    {
      key: "geoSold",
      label: "GEO (FY25)",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.geoSold,
    },
    {
      key: "cashCost",
      label: "Cash cost/GEO",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.cashCostGeo,
    },
    {
      key: "depletionRev",
      label: "Depl./rev",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.depletionRev,
    },
    {
      key: "life",
      label: "Acct. life",
      align: "right",
      hint: ROYALTY_METRIC_HINTS.portfolioLife,
    },
    { key: "price", label: "Price", align: "right" },
    { key: "change", label: "1 day", align: "right" },
    { key: "mcap", label: "Market cap", align: "right" },
    { key: "mix", label: "Focus" },
  ];

  const tableRows: Row[] = rows.map((row) => ({
    id: row.symbol,
    cells: {
      ticker: {
        text: row.ticker,
        sub: row.comparabilityNote ? `${row.name} · step-up flag` : row.name,
        href: `/gold/royalties/${encodeURIComponent(row.symbol)}`,
        sort: row.ticker,
      },
      pnavBaseline: {
        text: formatMultiple(row.livePnavBaseline ?? row.pnav3y, 2),
        sort: row.livePnavBaseline ?? row.pnav3y,
      },
      pnavClose: {
        text: formatMultiple(row.livePnavClose ?? row.pnavSpot, 2),
        sort: row.livePnavClose ?? row.pnavSpot,
      },
      evEbitda: { text: formatMultiple(row.evEbitda), sort: row.evEbitda },
      pFcf: {
        text: formatMultiple(row.pFcf),
        sub: row.pFcf == null ? row.pFcfNote : undefined,
        sort: row.pFcf,
      },
      geoSold: {
        text: formatNumber(row.geoSoldFy2025, 0),
        sub: row.geoLabel,
        sort: row.geoSoldFy2025,
      },
      cashCost: {
        text: row.cashCostPerGeo != null ? formatPrice(row.cashCostPerGeo, "USD", 0) : EMPTY,
        sub: row.cashCostPerGeo == null ? "Not disclosed" : undefined,
        sort: row.cashCostPerGeo,
      },
      depletionRev: {
        text: formatPercent(row.depletionToRevenue * 100),
        sort: row.depletionToRevenue,
      },
      life: {
        text: row.portfolioLifeYears != null ? `${formatNumber(row.portfolioLifeYears, 0)} yr` : EMPTY,
        sub: row.symbol === "ELE" ? "EMX step-up" : undefined,
        sort: row.portfolioLifeYears,
      },
      price: {
        text: formatPrice(row.livePrice, row.currency),
        sort: row.livePrice,
      },
      change: {
        text: formatPercent(row.liveChangePct),
        sort: row.liveChangePct,
        tone:
          row.liveChangePct == null || row.liveChangePct === 0
            ? undefined
            : row.liveChangePct > 0
              ? "up"
              : "down",
      },
      mcap: {
        text: formatCompactPrice(row.liveMarketCap, row.currency),
        sort: row.liveMarketCap,
      },
      mix: {
        text: row.regions.split(",")[0] ?? row.regions,
        sub: row.geoCommodityMix.slice(0, 48) + (row.geoCommodityMix.length > 48 ? "…" : ""),
        sort: row.regions,
      },
    },
  }));

  return (
    <DataTable
      columns={columns}
      rows={tableRows}
      defaultSort={{
        key: hasDualNav ? "pnavClose" : "mcap",
        direction: hasDualNav ? "asc" : "desc",
      }}
      caption="Gold royalty and streaming companies"
    />
  );
}
