import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { DataPrivacy } from "@/components/account/data-privacy";

// The contact address is runtime configuration, not something to bake in.
export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "settings" });
  return { title: t("dataSection") };
}

/** Readable before signing up, which is when it matters. */
export default async function PrivacyPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("settings");

  return (
    <div className="mx-auto max-w-[680px] px-5 py-14 sm:px-7 sm:py-20">
      <h1 className="font-display text-[2rem] leading-tight sm:text-[2.5rem]">
        {t("dataSection")}
      </h1>
      <DataPrivacy heading="h2" />
    </div>
  );
}
