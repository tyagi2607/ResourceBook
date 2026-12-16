/**
 * gold-royalties.ts — curated royalty profiles + live quotes / dual P/NAV from companies.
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
  /** Live dual P/NAV from companies (royalty_proxy_v1) when computed. */
  livePnavBaseline: number | null;
  livePnavClose: number | null;
  liveNavBaselineMusd: number | null;
  liveNavCloseMusd: number | null;
  liveNavMethod: string | null;
  liveGoldBaselineUsd: number | null;
  liveGoldCloseUsd: number | null;
};

type LiveRoyalty = {
  price: number | null;
  changePct: number | null;
  marketCap: number | null;
  currency: string;
  pnavBaseline: number | null;
  pnavClose: number | null;
  navBaselineMusd: number | null;
  navCloseMusd: number | null;
  navMethod: string | null;
  goldBaselineUsd: number | null;
  goldCloseUsd: number | null;
};

function num(value: unknown): number | null {
  if (value == null || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

type LiveRoyaltyDb = {
  symbol: string;
  market_price: number | null;
  change_pct: number | null;
  market_cap: number | null;
  currency: string | null;
  pnav_baseline: number | null;
  pnav_close: number | null;
  nav_baseline_musd: number | null;
  nav_close_musd: number | null;
  nav_method: string | null;
  gold_baseline_usd: number | null;
  gold_close_usd: number | null;
};

async function liveBySymbol(): Promise<Map<string, LiveRoyalty>> {
  const map = new Map<string, LiveRoyalty>();
  const rows = await safely("royalty live quotes + nav", async (supabase) =>
    rowsOf<LiveRoyaltyDb>(
      // Cast: no generated Database types yet; select string must stay one literal for Postgrest.
      (await supabase
        .from("companies")
        .select(
          "symbol, market_price, change_pct, market_cap, currency, pnav_baseline, pnav_close, nav_baseline_musd, nav_close_musd, nav_method, gold_baseline_usd, gold_close_usd",
        )
        .in("symbol", ["FNV", "WPM", "RGLD", "OR", "ELE"])
        .eq("is_active", true)) as { data: LiveRoyaltyDb[] | null; error: unknown },
    ),
  );
  if (!rows) return map;
  for (const row of rows) {
    map.set(String(row.symbol), {
      price: num(row.market_price),
      changePct: num(row.change_pct),
      marketCap: num(row.market_cap),
      currency: row.currency ?? "USD",
      pnavBaseline: num(row.pnav_baseline),
      pnavClose: num(row.pnav_close),
      navBaselineMusd: num(row.nav_baseline_musd),
      navCloseMusd: num(row.nav_close_musd),
      navMethod: row.nav_method ?? null,
      goldBaselineUsd: num(row.gold_baseline_usd),
      goldCloseUsd: num(row.gold_close_usd),
    });
  }
  return map;
}

function mergeProfile(profile: RoyaltyProfile, live: LiveRoyalty | undefined): RoyaltyScreenerRow {
  const hasLiveNav = live?.pnavClose != null || live?.pnavBaseline != null;
  return {
    ...profile,
    livePrice: live?.price ?? profile.priceUsd,
    liveChangePct: live?.changePct ?? null,
    liveMarketCap: live?.marketCap ?? profile.marketCapUsd,
    currency: live?.currency ?? "USD",
    livePnavBaseline: live?.pnavBaseline ?? null,
    livePnavClose: live?.pnavClose ?? null,
    liveNavBaselineMusd: live?.navBaselineMusd ?? null,
    liveNavCloseMusd: live?.navCloseMusd ?? null,
    liveNavMethod: live?.navMethod ?? null,
    liveGoldBaselineUsd: live?.goldBaselineUsd ?? null,
    liveGoldCloseUsd: live?.goldCloseUsd ?? null,
    // Prefer live dual P/NAV when the NAV job has written royalty_proxy_v1.
    pnavSpot: live?.pnavClose ?? profile.pnavSpot,
    pnav3y: live?.pnavBaseline ?? profile.pnav3y,
    pnavNote: hasLiveNav
      ? `ResourceBook ${live?.navMethod ?? "royalty_proxy_v1"} — GEO × cash cost, after-tax DCF at 5%, dual gold decks.`
      : profile.pnavNote,
  };
}

export async function getRoyaltyScreenerRows(): Promise<RoyaltyScreenerRow[]> {
  const live = await liveBySymbol();
  return ROYALTY_PROFILES.map((profile) => mergeProfile(profile, live.get(profile.symbol)));
}

export async function getRoyaltyProfile(symbol: string): Promise<RoyaltyScreenerRow | null> {
  const key = symbol.trim().toUpperCase() as RoyaltySymbol;
  const rows = await getRoyaltyScreenerRows();
  return rows.find((row) => row.symbol === key) ?? null;
}

export function listRoyaltySymbols(): RoyaltySymbol[] {
  return ROYALTY_PROFILES.map((p) => p.symbol);
}
