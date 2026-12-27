import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { RankingBoard } from "@/components/gamification/ranking-board";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "ranking" });
  return { title: t("title"), description: t("lead") };
}

/** Prerendered shell; the table loads in the browser. */
export default async function RankingPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("ranking");

  return (
    <div className="mx-auto max-w-[780px] px-5 py-12 sm:px-7 sm:py-16">
      <header className="mb-8 max-w-2xl">
        <h1 className="font-display text-[2.2rem] leading-[1.1] sm:text-[2.9rem]">{t("title")}</h1>
        <p className="mt-4 text-[0.97rem] leading-relaxed text-muted">{t("lead")}</p>
      </header>
      <RankingBoard />
    </div>
  );
}
