"use client";

/**
 * =============================================================================
 * CommodityNav — desktop hover menu + mobile drawer
 * =============================================================================
 *
 * Desktop (md+): commodity pills in a row; Gold opens a simple hover list.
 * Mobile: a "Markets" button opens a full-width panel so seven hubs fit without
 * wrapping into a second sticky header row.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { ChevronDown, Menu, X } from "lucide-react";
import { COMMODITIES, GOLD_NAV_LINKS } from "@/lib/commodities";

export function CommodityNav() {
  const pathname = usePathname();
  const goldRef = useRef<HTMLLIElement>(null);
  const mobilePanelId = useId();

  // Gold dropdown: remember which path it was opened on so navigation closes it.
  const [openedOnPath, setOpenedOnPath] = useState<string | null>(null);
  const goldOpen = openedOnPath === pathname;
  const setGoldOpen = (open: boolean | ((open: boolean) => boolean)) => {
    const next = typeof open === "function" ? open(goldOpen) : open;
    setOpenedOnPath(next ? pathname : null);
  };

  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileGoldOpen, setMobileGoldOpen] = useState(false);

  // Close the Gold dropdown when clicking outside of it.
  useEffect(() => {
    function onPointerDown(event: MouseEvent) {
      if (!goldRef.current?.contains(event.target as Node)) {
        setOpenedOnPath(null);
      }
    }
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, []);

  // Close the mobile panel on route change.
  useEffect(() => {
    setMobileOpen(false);
    setMobileGoldOpen(false);
  }, [pathname]);

  // Lock body scroll while the mobile panel is open.
  useEffect(() => {
    if (!mobileOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [mobileOpen]);

  return (
    <nav aria-label="Commodities" className="min-w-0">
      {/* ---------- Mobile trigger ---------- */}
      <div className="flex items-center md:hidden">
        <button
          type="button"
          className="inline-flex items-center gap-2 rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-sm font-medium text-zinc-800 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
          aria-expanded={mobileOpen}
          aria-controls={mobilePanelId}
          onClick={() => setMobileOpen((open) => !open)}
        >
          {mobileOpen ? <X className="h-4 w-4" aria-hidden /> : <Menu className="h-4 w-4" aria-hidden />}
          Markets
        </button>
      </div>

      {/* ---------- Mobile panel ---------- */}
      {mobileOpen && (
        <div
          id={mobilePanelId}
          className="fixed inset-x-0 top-[3.25rem] bottom-0 z-40 overflow-y-auto border-t border-zinc-200 bg-white px-4 py-4 dark:border-zinc-800 dark:bg-zinc-950 md:hidden"
        >
          <ul className="space-y-1">
            {COMMODITIES.map((commodity) => {
              const isGold = commodity.slug === "gold";
              const isActive =
                pathname === `/${commodity.slug}` ||
                pathname.startsWith(`/${commodity.slug}/`);

              if (isGold) {
                return (
                  <li key={commodity.slug} className="rounded-md border border-border">
                    <div className="flex items-center">
                      <Link
                        href="/gold"
                        data-slug={commodity.slug}
                        data-active={isActive ? "true" : "false"}
                        className={`${navLinkClass(isActive)} flex-1`}
                        onClick={() => setMobileOpen(false)}
                      >
                        {commodity.label}
                        <span className="ml-2 text-xs font-normal text-muted">Live</span>
                      </Link>
                      <button
                        type="button"
                        className="rounded p-2 text-zinc-500"
                        aria-expanded={mobileGoldOpen}
                        aria-label="Gold page menu"
                        onClick={() => setMobileGoldOpen((open) => !open)}
                      >
                        <ChevronDown
                          className={`h-4 w-4 transition ${mobileGoldOpen ? "rotate-180" : ""}`}
                        />
                      </button>
                    </div>
                    {mobileGoldOpen && (
                      <ul className="border-t border-border px-2 py-2">
                        {GOLD_NAV_LINKS.map((link) => (
                          <li key={link.href}>
                            <Link
                              href={link.href}
                              className="block rounded-md px-3 py-2.5 text-sm font-medium text-zinc-900 hover:bg-zinc-50 dark:text-zinc-100 dark:hover:bg-zinc-900"
                              onClick={() => setMobileOpen(false)}
                            >
                              {link.label}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )}
                  </li>
                );
              }

              return (
                <li key={commodity.slug}>
                  <Link
                    href={`/${commodity.slug}`}
                    data-slug={commodity.slug}
                    data-active={isActive ? "true" : "false"}
                    className={`${navLinkClass(isActive)} block w-full`}
                    onClick={() => setMobileOpen(false)}
                  >
                    {commodity.label}
                    <span className="ml-2 text-xs font-normal text-muted">Soon</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* ---------- Desktop row ---------- */}
      <ul className="hidden items-center gap-1 md:flex md:gap-2">
        {COMMODITIES.map((commodity) => {
          const isGold = commodity.slug === "gold";
          const isActive =
            pathname === `/${commodity.slug}` ||
            pathname.startsWith(`/${commodity.slug}/`);

          if (isGold) {
            return (
              <li
                key={commodity.slug}
                ref={goldRef}
                className="relative"
                onMouseEnter={() => setGoldOpen(true)}
                onMouseLeave={() => setGoldOpen(false)}
              >
                <div className="flex items-center">
                  <Link
                    href="/gold"
                    data-slug={commodity.slug}
                    data-active={isActive ? "true" : "false"}
                    className={navLinkClass(isActive)}
                  >
                    {commodity.label}
                  </Link>
                  <button
                    type="button"
                    className="ml-0.5 rounded p-1 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
                    aria-expanded={goldOpen}
                    aria-controls="gold-submenu"
                    aria-label="Gold page menu"
                    onClick={() => setGoldOpen((open) => !open)}
                  >
                    <ChevronDown className="h-3.5 w-3.5" />
                  </button>
                </div>

                {goldOpen && (
                  <ul
                    id="gold-submenu"
                    className="absolute left-0 top-full z-40 mt-0 min-w-[16rem] rounded-md border border-zinc-200 bg-white py-2 shadow-lg dark:border-zinc-700 dark:bg-zinc-900"
                  >
                    {GOLD_NAV_LINKS.map((link) => (
                      <li key={link.href}>
                        <Link
                          href={link.href}
                          className="block px-3 py-2 text-sm font-medium text-zinc-900 hover:bg-zinc-50 dark:text-zinc-100 dark:hover:bg-zinc-800"
                          onClick={() => setGoldOpen(false)}
                        >
                          {link.label}
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            );
          }

          return (
            <li key={commodity.slug}>
              <Link
                href={`/${commodity.slug}`}
                data-slug={commodity.slug}
                data-active={isActive ? "true" : "false"}
                className={navLinkClass(isActive)}
              >
                {commodity.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/**
 * Base pill styles. When active, .commodity-nav-pill[data-active=true] in
 * globals.css applies that commodity’s soft fill + foreground color.
 */
function navLinkClass(active: boolean): string {
  return [
    "commodity-nav-pill rounded-md px-2 py-1.5 text-sm font-medium transition",
    active
      ? ""
      : "text-zinc-700 hover:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800",
  ].join(" ");
}
