import type { Metadata } from "next";
import { Inter, Instrument_Serif } from "next/font/google";
import { NextIntlClientProvider, hasLocale } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";

import { FavoritesSync } from "@/components/account/favorites-sync";
import { SettingsSync } from "@/components/account/settings-sync";
import { RewardToasts } from "@/components/gamification/reward-toasts";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { ThemeProvider } from "@/components/theme-provider";
import { routing } from "@/i18n/routing";

import "../globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

// Display face only — used at headline sizes, where a serif reads as editorial
// authority rather than as an admin panel. Never below ~24px.
const instrumentSerif = Instrument_Serif({
  variable: "--font-instrument-serif",
  subsets: ["latin"],
  weight: "400",
  display: "swap",
});

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "landing" });
  const brand = await getTranslations({ locale, namespace: "brand" });

  return {
    title: {
      default: `${brand("name")} — ${brand("tagline")}`,
      template: `%s · ${brand("name")}`,
    },
    description: t("sub"),
    openGraph: {
      title: `${brand("name")} — ${brand("tagline")}`,
      description: t("sub"),
      type: "website",
      locale,
    },
    // Public but quiet, which is the user's decision for the first deployment
    // (2026-11-02): the link can be shown to anybody, and a search engine does
    // not find it on its own. `app/robots.ts` says the same thing in the file
    // crawlers read first; this is the half that survives a direct link.
    // SITE_INDEXABLE=1 flips both.
    robots: process.env.SITE_INDEXABLE === "1" ? undefined : { index: false, follow: false },
  };
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }
  // Opts this branch into static rendering; without it every page becomes
  // dynamic the moment a translation is read.
  setRequestLocale(locale);
  const t = await getTranslations({ locale, namespace: "nav" });

  return (
    <html
      lang={locale}
      // next-themes writes the class before paint; suppress the mismatch the
      // server necessarily has about which theme the visitor prefers.
      suppressHydrationWarning
      className={`${inter.variable} ${instrumentSerif.variable} h-full`}
    >
      <body className="flex min-h-full flex-col bg-bg text-text">
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          <NextIntlClientProvider>
            {/* Render nothing. They bring a signed-in person's saved
                favourites and preferences down to this device, once per
                sign-in, and they live here because "once" is the requirement:
                the hooks they feed are used by many components at a time. */}
            <FavoritesSync />
            <SettingsSync />
            <a href="#main"
              className="fixed left-3 top-3 z-[70] -translate-y-20 rounded-[10px] bg-brand px-4 py-2.5 text-[0.88rem] font-medium text-brand-contrast focus:translate-y-0">
              {t("skip")}
            </a>
            <SiteHeader />
            <main id="main" tabIndex={-1} className="overflow-x-clip flex-1 outline-none">{children}</main>
            <SiteFooter />
            <RewardToasts />
          </NextIntlClientProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
