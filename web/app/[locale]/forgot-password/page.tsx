import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";

import { ForgotPasswordForm } from "@/components/account/password-forms";
import { Link } from "@/i18n/navigation";
import { canSendMail } from "@/lib/auth-config";
// Read per request: whether mail works is runtime configuration.
export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "auth" });
  return { title: t("forgot.title"), robots: { index: false }, referrer: "no-referrer" };
}

export default async function ForgotPasswordPage({
  params,

}: {
  params: Promise<{ locale: string }>;

}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("auth");
  const usable = canSendMail();

  return (
    <div className="mx-auto w-full max-w-sm px-5 py-16 sm:px-0 sm:py-24">
      <h1 className="font-display text-[1.9rem] leading-tight">{t("forgot.title")}</h1>
      <p className="mt-2.5 text-[0.88rem] leading-relaxed text-muted">
        {t(usable ? "forgot.lead" : "forgot.unavailable")}
      </p>
      {usable ? <ForgotPasswordForm /> : null}
      <p className="mt-6 text-center text-[0.84rem] text-muted">
        <Link href="/sign-in" className="font-medium text-brand hover:underline">{t("signIn")}</Link>
      </p>
    </div>
  );
}
