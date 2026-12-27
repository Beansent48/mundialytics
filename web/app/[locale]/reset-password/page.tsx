import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { ResetPasswordForm } from "@/components/account/password-forms";
import { Link } from "@/i18n/navigation";

// Read per request: the token arrives in the query.
export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "auth" });
  return { title: t("reset.title"), robots: { index: false }, referrer: "no-referrer" };
}

export default async function ResetPasswordPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ token?: string | string[] }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("auth");
  const { token } = await searchParams;
  const usable = typeof token === "string" && token.length > 0;

  return (
    <div className="mx-auto w-full max-w-sm px-5 py-16 sm:px-0 sm:py-24">
      <h1 className="font-display text-[1.9rem] leading-tight">{t("reset.title")}</h1>
      <p className="mt-2.5 text-[0.88rem] leading-relaxed text-muted">
        {t(usable ? "reset.lead" : "reset.unavailable")}
      </p>
      {usable ? <ResetPasswordForm token={token} /> : (
        <Link href="/forgot-password" className="mt-5 inline-block font-medium text-brand hover:underline">
          {t("forgot.title")}
        </Link>
      )}
    </div>
  );
}
