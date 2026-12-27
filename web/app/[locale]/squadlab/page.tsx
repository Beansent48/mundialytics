import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { SquadLab } from "@/components/squadlab/squad-lab";
import { api } from "@/lib/api";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "squadlab" });
  return { title: t("title"), description: t("lead") };
}

// Asked again every minute: an engine that was still warming up when the page was
// built left the "warming up" card there for good.
export const revalidate = 60;

export default async function SquadLabPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("squadlab");

  // A cheap health probe: if the engine is still warming up (fitting on tens of
  // thousands of matches at boot), show the offline card instead of a pool that
  // will 503. The squad pool itself is fetched client-side once the user starts.
  let offline = false;
  try {
    await api.competitions();
  } catch {
    offline = true;
  }

  return (
    <div className="mx-auto max-w-[1000px] px-5 py-12 sm:px-7 sm:py-16">
      <header className="max-w-2xl">
        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-brand">
          {t("eyebrow")}
        </p>
        <h1 className="font-display mt-3 text-[2.2rem] leading-[1.1] sm:text-[2.9rem]">
          {t("title")}
        </h1>
        <p className="mt-4 text-[0.97rem] leading-relaxed text-muted">{t("lead")}</p>
      </header>

      {offline ? (
        <div className="mt-12 rounded-[14px] border border-border bg-surface px-6 py-12 text-center">
          <p className="text-[1rem] font-semibold">{t("offlineTitle")}</p>
          <p className="mx-auto mt-2 max-w-md text-[0.87rem] text-muted">
            {t("offlineBody")}
          </p>
        </div>
      ) : (
        <div className="mt-12">
          <SquadLab />
        </div>
      )}
    </div>
  );
}
