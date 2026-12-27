"use client";

import { Loader2, Mail } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Link, getPathname } from "@/i18n/navigation";
import type { Locale } from "@/i18n/routing";
import { attempt } from "@/lib/auth-attempt";
import { authClient } from "@/lib/auth-client";
import { errorKey } from "@/lib/auth-errors";

const inputClass =
  "w-full rounded-[10px] border border-border bg-bg px-3.5 py-2.5 text-[0.95rem] " +
  "placeholder:text-dim focus:border-brand";
const labelClass = "block text-[0.78rem] font-medium text-muted";

function PasswordField({ id, label, value, onChange, current }: {
  id: string; label: string; value: string; onChange: (value: string) => void; current?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <label className={labelClass} htmlFor={id}>{label}</label>
      <input
        id={id} type="password" required minLength={current ? undefined : 8}
        autoComplete={current ? "current-password" : "new-password"}
        value={value} onChange={(e) => onChange(e.target.value)} className={inputClass}
      />
    </div>
  );
}

function Outcome({ error, notice }: { error: string | null; notice: string | null }) {
  return (
    <>
      {error ? <p role="alert" className="text-[0.82rem] text-negative">{error}</p> : null}
      {notice ? (
        <p role="status" className="flex items-start gap-2 text-[0.85rem] text-muted">
          <Mail className="mt-0.5 size-4 shrink-0" />{notice}
        </p>
      ) : null}
    </>
  );
}

/** Ask for a reset link. The answer is the same with or without an account. */
export function ForgotPasswordForm() {
  const t = useTranslations("auth");
  const locale = useLocale() as Locale;
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    const result = await attempt(authClient.requestPasswordReset({
      email,
      redirectTo: getPathname({ href: "/reset-password", locale }),
    }));
    if (result.error) setError(t(`errors.${errorKey(result.error.code)}`));
    else setNotice(t("forgot.sent"));
    setBusy(false);
  }

  return (
    <form onSubmit={submit} className="mt-7 space-y-4">
      <div className="space-y-1.5">
        <label className={labelClass} htmlFor="email">{t("email")}</label>
        <input id="email" type="email" required autoComplete="email" value={email}
          onChange={(e) => setEmail(e.target.value)} className={inputClass} />
      </div>
      <Outcome error={error} notice={notice} />
      <Button type="submit" size="lg" disabled={busy} className="w-full">
        {busy ? <Loader2 className="size-4 animate-spin" /> : null}
        {t("forgot.submit")}
      </Button>
    </form>
  );
}

/** Set a new password with the token from the email. */
export function ResetPasswordForm({ token }: { token: string }) {
  const t = useTranslations("auth");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const result = await attempt(authClient.resetPassword({ newPassword: password, token }));
    if (result.error) setError(t(`errors.${errorKey(result.error.code)}`));
    else setDone(true);
    setBusy(false);
  }

  if (done) {
    return (
      <div className="mt-6" role="status">
        <p className="text-[0.9rem] leading-relaxed text-muted">{t("reset.done")}</p>
        <Link href="/sign-in" className="mt-4 inline-block font-medium text-brand hover:underline">
          {t("signIn")}
        </Link>
      </div>
    );
  }
  return (
    <form onSubmit={submit} className="mt-7 space-y-4">
      <PasswordField id="new-password" label={t("newPassword")} value={password} onChange={setPassword} />
      <p className="text-[0.76rem] text-muted">{t("passwordHint")}</p>
      <Outcome error={error} notice={null} />
      <Button type="submit" size="lg" disabled={busy} className="w-full">
        {busy ? <Loader2 className="size-4 animate-spin" /> : null}
        {t("reset.submit")}
      </Button>
    </form>
  );
}

/** Change it while signed in. Every other session is closed. */
export function ChangePassword() {
  const t = useTranslations("auth");
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const result = await attempt(authClient.changePassword({
      currentPassword: current, newPassword: next, revokeOtherSessions: true,
    }));
    if (result.error) {
      setError(t(result.error.code === "INVALID_PASSWORD"
        ? "errors.wrongPassword" : `errors.${errorKey(result.error.code)}`));
    } else {
      setNotice(t("change.done"));
      setOpen(false);
      setCurrent("");
      setNext("");
    }
    setBusy(false);
  }

  if (!open) {
    return (
      <div className="space-y-3">
        <Button variant="secondary" onClick={() => { setOpen(true); setNotice(null); }}>
          {t("change.title")}
        </Button>
        <Outcome error={null} notice={notice} />
      </div>
    );
  }
  return (
    <form onSubmit={submit} className="max-w-sm space-y-4">
      <PasswordField id="current-password" label={t("currentPassword")} value={current} onChange={setCurrent} current />
      <PasswordField id="changed-password" label={t("newPassword")} value={next} onChange={setNext} />
      <p className="text-[0.76rem] text-muted">{t("change.hint")}</p>
      <Outcome error={error} notice={null} />
      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>{t("change.submit")}</Button>
        <Button type="button" variant="ghost" onClick={() => setOpen(false)}>{t("cancel")}</Button>
      </div>
    </form>
  );
}

/** Send the verification link again. */
export function ResendVerification({ email }: { email: string }) {
  const t = useTranslations("auth");
  const locale = useLocale() as Locale;
  const [state, setState] = useState<"idle" | "busy" | "sent" | "failed">("idle");

  async function resend() {
    setState("busy");
    const result = await attempt(authClient.sendVerificationEmail({
      email, callbackURL: getPathname({ href: "/settings", locale }),
    }));
    setState(result.error ? "failed" : "sent");
  }

  return (
    <button type="button" onClick={resend} disabled={state === "busy" || state === "sent"}
      className="mt-1 block min-h-9 font-medium text-brand hover:underline disabled:no-underline disabled:opacity-70">
      {t(`resend.${state}`)}
    </button>
  );
}
