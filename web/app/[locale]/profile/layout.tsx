import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "profile" });
  return { title: t("signedOutTitle"), robots: { index: false } };
}

export default function ProfileLayout({ children }: { children: React.ReactNode }) {
  return children;
}
