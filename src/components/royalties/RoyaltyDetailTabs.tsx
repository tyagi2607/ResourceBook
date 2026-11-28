/**
 * RoyaltyDetailTabs — Overview | Valuation | Portfolio | Learn | Sources.
 */

import Link from "next/link";
import { ROYALTY_DETAIL_TABS } from "@/content/gold-royalties";
import type { RoyaltyDetailTab } from "@/lib/data/gold-royalties";

export function RoyaltyDetailTabs({
  symbol,
  current,
}: {
  symbol: string;
  current: RoyaltyDetailTab;
}) {
  const base = `/gold/royalties/${encodeURIComponent(symbol)}`;

  return (
    <nav aria-label="Royalty company sections" className="flex flex-wrap gap-2 border-b border-border pb-3">
      {ROYALTY_DETAIL_TABS.map((tab) => {
        const active = tab.id === current;
        const href = tab.id === "overview" ? base : `${base}?tab=${tab.id}`;
        return (
          <Link
            key={tab.id}
            href={href}
            scroll={false}
            aria-current={active ? "page" : undefined}
            className={`rounded-full px-3 py-1.5 text-sm font-medium transition ${
              active
                ? "bg-accent-soft text-accent-fg"
                : "text-zinc-600 hover:text-accent-fg dark:text-zinc-400"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
