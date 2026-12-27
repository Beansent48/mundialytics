"use client";

import { Menu, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { AccountMenu } from "@/components/ui/account-menu";
import { buttonStyles } from "@/components/ui/button";
import { Wordmark } from "@/components/ui/logo";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { Link, usePathname } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

// Track record sits last on purpose: it is the reference section, the one you
// open to check the model rather than to look at football. SquadLab is play,
// so it goes next to the things you do.
const NAV = [
  { href: "/matchday", key: "matchday" },
  { href: "/leagues", key: "leagues" },
  { href: "/competitions", key: "competitions" },
  { href: "/awards", key: "awards" },
  { href: "/picks", key: "picks" },
  { href: "/squadlab", key: "lab" },
  { href: "/analytics", key: "analytics" },
  { href: "/results", key: "results" },
] as const;

// The bar has no room for one more; the sheet does.
const SHEET = [...NAV, { href: "/ranking", key: "ranking" }] as const;

export function SiteHeader() {
  const t = useTranslations("nav");
  const pathname = usePathname();
  // The menu belongs to the page it was opened on, so navigating closes it
  // without an effect.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;
  const toggle = useRef<HTMLButtonElement>(null);
  // Transparent over the hero, solid once you leave it — the header should not
  // draw a line across a full-bleed opening image.
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpenOn(null);
      toggle.current?.focus();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header
      className={cn(
        "sticky top-0 z-40 transition-[background-color,border-color,backdrop-filter] duration-300",
        scrolled
          ? "border-b border-border bg-bg/80 backdrop-blur-xl"
          : "border-b border-transparent bg-transparent",
      )}
    >
      <div className="mx-auto flex h-16 max-w-[1240px] items-center gap-6 px-5 sm:px-7">
        <Link href="/" className="shrink-0" aria-label="Mundialytics">
          <Wordmark />
        </Link>

        <nav aria-label={t("label")} className="hidden flex-1 items-center gap-1 lg:flex">
          {NAV.map((item) => {
            const active = pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative whitespace-nowrap rounded-lg px-2 py-2 xl:px-3 text-[0.855rem] font-medium transition-colors duration-200",
                  active ? "text-text" : "text-muted hover:text-text",
                )}
              >
                {t(item.key)}
                {active ? (
                  <span className="absolute inset-x-3 -bottom-px h-px bg-brand" />
                ) : null}
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto flex items-center gap-2">
          {/* Hidden from lg to xl: there the full nav is shown, already opens
              with "Matchday", and with this button too the header was 1,056 px
              wide at 1,024 (or "Track record" broke onto two lines). */}
          <Link
            href="/matchday"
            className={cn(buttonStyles("primary", "sm"), "hidden sm:inline-flex lg:hidden xl:inline-flex")}
          >
            {t("openApp")}
          </Link>
          <ThemeToggle />
          <AccountMenu />
          <button
            ref={toggle}
            type="button"
            aria-controls="site-sheet"
            aria-label={open ? t("close") : t("menu")}
            aria-expanded={open}
            onClick={() => setOpenOn(open ? null : pathname)}
            className="flex size-9 items-center justify-center rounded-full border border-border bg-surface text-muted transition-colors hover:text-text lg:hidden"
          >
            {open ? <X className="size-4" /> : <Menu className="size-4" />}
          </button>
        </div>
      </div>

      {/* Mobile sheet: height transition rather than display toggling, so it
          opens and closes instead of blinking. */}
      <div
        id="site-sheet"
        // Closed it is only squashed flat: without this its links still took
        // the focus, eight invisible stops on every page.
        inert={!open}
        className={cn(
          "overflow-y-auto border-border bg-bg-elevated transition-[max-height,opacity] duration-300 ease-[var(--ease-out-quint)] lg:hidden",
          open ? "max-h-[calc(100dvh-4rem)] border-b opacity-100" : "max-h-0 opacity-0",
        )}
      >
        <nav aria-label={t("label")} className="mx-auto flex max-w-[1240px] flex-col gap-0.5 px-4 py-3">
          {SHEET.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              aria-current={pathname.startsWith(item.href) ? "page" : undefined}
              className={cn(
                "rounded-lg px-3 py-2.5 text-[0.9rem] font-medium transition-colors",
                pathname.startsWith(item.href)
                  ? "bg-brand-ghost text-brand"
                  : "text-muted hover:bg-surface-2 hover:text-text",
              )}
            >
              {t(item.key)}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
