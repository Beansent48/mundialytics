"use client";

import { X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";

const listeners = new Set<() => void>();
const PREFIX = "mundialytics:seen:";

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => { listeners.delete(notify); };
}

function seen(id: string): boolean {
  try {
    return window.localStorage.getItem(PREFIX + id) !== null;
  } catch {
    // Without storage the note could never be dismissed for good; leave it out.
    return true;
  }
}

/**
 * Three steps, shown until somebody closes them, once per browser.
 *
 * Rendered as already seen on the server, so returning visitors never get a
 * flash of it; the first visit fades it in after hydration.
 */
export function FirstVisit({ id, steps }: { id: "picks" | "squadlab"; steps: number }) {
  const t = useTranslations("firstVisit");
  const hidden = useSyncExternalStore(subscribe, () => seen(id), () => true);
  if (hidden) return null;

  function dismiss() {
    try { window.localStorage.setItem(PREFIX + id, "1"); } catch { /* seen() hides it. */ }
    listeners.forEach((notify) => notify());
  }

  return (
    <section
      aria-label={t("title")}
      className="relative mb-8 rounded-[14px] border border-brand/40 bg-brand-ghost px-5 py-4 pr-14"
    >
      <h2 className="text-[0.95rem] font-semibold">{t("title")}</h2>
      <ol className="mt-3 grid gap-3 sm:grid-cols-3">
        {Array.from({ length: steps }, (_, i) => (
          <li key={i} className="flex gap-2.5 text-[0.83rem] leading-relaxed text-muted">
            <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-brand text-[0.72rem] font-bold text-brand-contrast">
              {i + 1}
            </span>
            {t(`${id}.${i + 1}`)}
          </li>
        ))}
      </ol>
      <button
        type="button"
        onClick={dismiss}
        aria-label={t("dismiss")}
        className="absolute right-2 top-2 flex size-10 items-center justify-center rounded-full text-muted transition-colors hover:text-text"
      >
        <X className="size-4" />
      </button>
    </section>
  );
}
