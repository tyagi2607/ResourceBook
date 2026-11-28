/**
 * gold-royalties.ts — curated royalty profiles + optional live Yahoo quotes from companies.
 */

import {
  ROYALTY_PROFILES,
  type RoyaltyProfile,
  type RoyaltySymbol,
} from "@/content/gold-royalties";
import { rowsOf, safely } from "./query-helpers";

export type RoyaltyDetailTab = "overview" | "valuation" | "portfolio" | "learn" | "sources";

const DETAIL_TABS = new Set<RoyaltyDetailTab>([
  "overview",
  "valuation",
  "portfolio",
  "learn",
  "sources",
]);

export function parseRoyaltyTab(raw: string | string[] | undefined): RoyaltyDetailTab {
  const value = Array.isArray(raw) ? raw[0] : raw;
  if (value && DETAIL_TABS.has(value as RoyaltyDetailTab)) return value as RoyaltyDetailTab;
  return "overview";
}

export type RoyaltyScreenerRow = RoyaltyProfile & {
  livePrice: number | null;
  liveChangePct: number | null;
  liveMarketCap: number | null;
  currency: string;
};

type LiveQuote = {
  price: number | null;
  changePct: number | null;
  marketCap: number | null;
  currency: string;
};

async function liveQuotesBySymbol(): Promise<Map<string, LiveQuote>> {
  const map = new Map<string, LiveQuote>();
  const rows = await safely("royalty live quotes", async (supabase) =>
    rowsOf(
      await supabase
        .from("companies")
        .select("symbol, market_price, change_pct, market_cap, currency")
        .in("symbol", ["FNV", "WPM", "RGLD", "OR", "ELE"])
        .eq("is_active", true),
    ),
  );
  if (!rows) return map;
  for (const row of rows) {
    map.set(String(row.symbol), {
      price: row.market_price != null ? Number(row.market_price) : null,
      changePct: row.change_pct != null ? Number(row.change_pct) : null,
      marketCap: row.market_cap != null ? Number(row.market_cap) : null,
      currency: (row.currency as string) ?? "USD",
    });
  }
  return map;
}

export async function getRoyaltyScreenerRows(): Promise<RoyaltyScreenerRow[]> {
  const quotes = await liveQuotesBySymbol();
  return ROYALTY_PROFILES.map((profile) => {
    const live = quotes.get(profile.symbol);
    return {
      ...profile,
      livePrice: live?.price ?? profile.priceUsd,
      liveChangePct: live?.changePct ?? null,
      liveMarketCap: live?.marketCap ?? profile.marketCapUsd,
      currency: live?.currency ?? "USD",
    };
  });
}

export async function getRoyaltyProfile(symbol: string): Promise<RoyaltyScreenerRow | null> {
  const key = symbol.trim().toUpperCase() as RoyaltySymbol;
  const rows = await getRoyaltyScreenerRows();
  return rows.find((row) => row.symbol === key) ?? null;
}

export function listRoyaltySymbols(): RoyaltySymbol[] {
  return ROYALTY_PROFILES.map((p) => p.symbol);
}
