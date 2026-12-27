import { redirect } from "@/i18n/navigation";

/**
 * Settings holds everything this page used to repeat. The address stays because
 * the emails already sent point at it, `?error=` included.
 */
export default async function AccountPage({ params, searchParams }: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ error?: string | string[] }>;
}) {
  const { locale } = await params;
  const { error } = await searchParams;
  redirect({ href: error ? { pathname: "/settings", query: { error: "link" } } : "/settings", locale });
}
