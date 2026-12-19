/**
 * SiteFooter — minimal footer + investment disclaimer (PLAN.md)
 */

import Link from "next/link";
import { SITE_DISCLAIMER, SITE_NAME } from "@/lib/site";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-zinc-600 dark:text-zinc-400">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="font-medium text-zinc-800 dark:text-zinc-200">{SITE_NAME}</span>
          <nav aria-label="Footer" className="flex flex-wrap gap-x-4 gap-y-1">
            <Link href="/gold" className="hover:text-accent-fg">
              Gold hub
            </Link>
            <Link href="/gold/why" className="hover:text-accent-fg">
              Why gold
            </Link>
            <Link href="/" className="hover:text-accent-fg">
              Home
            </Link>
          </nav>
        </div>
        <p className="max-w-3xl text-xs leading-relaxed text-zinc-500 dark:text-zinc-500">
          {SITE_DISCLAIMER}
        </p>
      </div>
    </footer>
  );
}
