/**
 * Site Home — `/`
 *
 * PLAN.md: brand-first first viewport, then thesis sections.
 * Review: Gold hub — coin brand mark in the hero; plain copy for non-miners.
 */

import Link from "next/link";
import type { Metadata } from "next";
import { HubMark } from "@/components/brand/HubMark";
import { SITE_DESCRIPTION, SITE_NAME, SITE_TAGLINE } from "@/lib/site";

export const metadata: Metadata = {
  title: {
    absolute: `${SITE_NAME} — ${SITE_TAGLINE}`,
  },
  description: SITE_DESCRIPTION,
  openGraph: {
    title: `${SITE_NAME} — ${SITE_TAGLINE}`,
    description: SITE_DESCRIPTION,
  },
};

export default function HomePage() {
  return (
    <div>
      {/* ---------- First viewport: brand coin + name + one CTA ---------- */}
      <section className="relative overflow-hidden border-b border-border">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 home-hero-atmosphere"
        />
        <div className="relative mx-auto flex min-h-[min(78vh,44rem)] max-w-6xl flex-col justify-center px-4 py-16 sm:py-20">
          <div className="home-fade-up flex items-center gap-3 sm:gap-4">
            <HubMark slug="gold" size={72} />
            <p className="text-2xl font-semibold tracking-tight text-zinc-900 sm:text-3xl dark:text-zinc-50">
              {SITE_NAME}
            </p>
          </div>
          <h1 className="home-fade-up home-fade-up-delay-1 mt-6 max-w-2xl text-4xl font-semibold tracking-tight text-zinc-900 sm:text-5xl dark:text-zinc-50">
            {SITE_TAGLINE}
          </h1>
          <p className="home-fade-up home-fade-up-delay-2 mt-5 max-w-xl text-lg text-zinc-600 dark:text-zinc-400">
            Hard assets are hard to research. Filings portals and ticker pages
            scatter the story. ResourceBook puts commodity hubs in one place —
            starting with Gold.
          </p>
          <div className="home-fade-up home-fade-up-delay-3 mt-8 flex flex-wrap gap-3">
            <Link
              href="/gold"
              className="rounded-md bg-accent-solid px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-solid-hover"
            >
              Explore Gold
            </Link>
            <a
              href="#how-we-organize"
              className="rounded-md border border-zinc-300 px-5 py-2.5 text-sm font-semibold text-zinc-800 hover:bg-zinc-50 dark:border-zinc-600 dark:text-zinc-100 dark:hover:bg-zinc-900"
            >
              How we organize the market
            </a>
          </div>
        </div>
      </section>

      {/* ---------- Why own natural resources ---------- */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:py-16">
        <h2 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-50">
          Why own natural resources
        </h2>
        <p className="mt-3 max-w-2xl text-zinc-600 dark:text-zinc-400">
          Resources are cyclical and capital-intensive — and they sit under the
          real economy. ResourceBook helps you compare paths: own the metal,
          own the miners, or own the companies earlier in the risk curve —
          without wading through filings portals alone.
        </p>
      </section>

      {/* ---------- How we organize ---------- */}
      <section
        id="how-we-organize"
        className="scroll-mt-20 border-y border-border bg-zinc-50 dark:bg-zinc-950"
      >
        <div className="mx-auto max-w-6xl px-4 py-14 sm:py-16">
          <h2 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-50">
            How we organize the market
          </h2>
          <p className="mt-3 max-w-2xl text-zinc-600 dark:text-zinc-400">
            Two axes: a <strong>commodity hub</strong> (Gold, Silver, …) and a{" "}
            <strong>risk curve</strong> from royalties to explorers — plus
            physical metal funds and miner ETFs.
          </p>
          <ol className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {[
              [
                "Royalty & Streaming",
                "They finance mines and collect a cut of production — usually lower operating risk than digging the ore.",
              ],
              [
                "Producers",
                "Operating mines. Watch costs per ounce, margins, and how long reserves last.",
              ],
              [
                "Developers",
                "Projects not producing yet. Studies, budgets, and timelines matter more than yesterday’s cash flow.",
              ],
              [
                "Explorers",
                "Discovery stage. Higher risk: cash runway, drill results, and jurisdiction.",
              ],
            ].map(([title, blurb]) => (
              <li key={title} className="border-t border-border pt-4">
                <h3 className="font-semibold text-zinc-900 dark:text-zinc-50">
                  {title}
                </h3>
                <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
                  {blurb}
                </p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* ---------- What's live ---------- */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:py-16">
        <h2 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-50">
          What&apos;s live now
        </h2>
        <p className="mt-3 max-w-2xl text-zinc-600 dark:text-zinc-400">
          The <strong>Gold</strong> hub is built out: overview, drivers,
          physical metal ETFs and dealers, equities, and royalties. Other
          commodities are in the nav as placeholders so the full product map is
          visible.
        </p>
        <Link
          href="/gold"
          className="mt-6 inline-flex rounded-md bg-accent-solid px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-solid-hover"
        >
          Open Gold Overview
        </Link>
      </section>
    </div>
  );
}
