import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Suspense } from "react";

import { Duels } from "@/components/squadlab/duels";
import { Link } from "@/i18n/navigation";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "squadlab.duel" });
  return { title: t("title"), description: t("teaser") };
}

/** Prerendered shell; which room, if any, is in the query and read in the browser. */
export default async function DuelsPage({ params }: Props) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("squadlab.duel");
  return (
    <div className="mx-auto max-w-[1000px] overflow-x-clip px-5 py-10 sm:px-7 sm:py-14">
      <Link href="/squadlab" className="text-[0.83rem] text-muted hover:text-text">← {t("back")}</Link>
      <h1 className="font-display mt-4 text-[2rem] leading-[1.1] sm:text-[2.6rem]">{t("title")}</h1>
      <Suspense>
        <Duels />
      </Suspense>
    </div>
  );
}
