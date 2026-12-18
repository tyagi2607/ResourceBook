/**
 * ComingSoonStub — shared body for non-Gold commodity hubs
 *
 * `slug` drives the commodity accent (silver label, copper borders, etc.)
 * via CommodityScope → data-commodity → CSS variables in globals.css.
 *
 * "Explore Gold" is nested in its own gold scope so the CTA stays gold
 * even when you are viewing Silver / Copper / etc.
 */

import Link from "next/link";
import { HubPageHeader } from "@/components/brand/HubPageHeader";
import { CommodityScope } from "@/components/CommodityScope";
import type { CommodityThemeId } from "@/lib/commodity-theme";

const PLANNED_SECTIONS = [
  {
    title: "Overview",
    body: "Live price context, a short thesis, and how the market is organized.",
  },
  {
    title: "Physical",
    body: "Ways to own the commodity itself — funds, trusts, or listed products where they exist.",
  },
  {
    title: "Companies",
    body: "Equities along the risk curve, from producers to earlier-stage names.",
  },
];

type ComingSoonStubProps = {
  title: string;
  slug: CommodityThemeId;
  blurb: string;
};

export function ComingSoonStub({ title, slug, blurb }: ComingSoonStubProps) {
  return (
    <CommodityScope id={slug}>
      <section className="mx-auto max-w-3xl px-4 py-12 sm:py-16">
        <HubPageHeader
          slug={slug}
          eyebrow="Coming soon"
          title={`${title} hub`}
          intro={
            <p className="text-lg">
              {blurb} The Gold hub is live today — start there while we build the rest of the map.
            </p>
          }
        />

        <div className="mt-10 space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-accent-fg">
            Planned for this hub
          </h2>
          <ul className="divide-y divide-border border-y border-border">
            {PLANNED_SECTIONS.map((section) => (
              <li key={section.title} className="py-4">
                <p className="font-medium text-zinc-900 dark:text-zinc-50">{section.title}</p>
                <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">{section.body}</p>
              </li>
            ))}
          </ul>
        </div>

        <div className="mt-10 flex flex-wrap gap-3">
          <CommodityScope id="gold" className="inline-flex">
            <Link
              href="/gold"
              className="rounded-md bg-accent-solid px-4 py-2.5 text-sm font-medium text-white hover:bg-accent-solid-hover"
            >
              Explore Gold
            </Link>
          </CommodityScope>
          <Link
            href="/"
            className="rounded-md border border-zinc-300 px-4 py-2.5 text-sm font-medium text-zinc-800 hover:bg-zinc-50 dark:border-zinc-600 dark:text-zinc-100 dark:hover:bg-zinc-900"
          >
            Back to Home
          </Link>
        </div>

        <p className="mt-8 text-xs text-muted">
          ResourceBook is educational. Nothing here is investment advice.
        </p>
      </section>
    </CommodityScope>
  );
}
