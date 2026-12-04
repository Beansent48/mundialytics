"use client";

import { Moon, Sun } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { useSession } from "@/lib/auth-client";
import { saveSettings } from "@/lib/settings-client";

const subscribe = () => () => {};
const getSnapshot = () => true;
const getServerSnapshot = () => false;

export function ThemeToggle() {
  const t = useTranslations("theme");
  const { resolvedTheme, setTheme } = useTheme();
  const { data: session } = useSession();
  const mounted = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  if (!mounted) {
    return (
      <div className="size-9 rounded-full border border-border bg-surface" />
    );
  }

  const isDark = resolvedTheme === "dark";

  const toggle = () => {
    const next = isDark ? "light" : "dark";
    setTheme(next);
    if (session) saveSettings({ theme: next });
  };

  return (
    <button
      type="button"
      aria-label={isDark ? t("switchToLight") : t("switchToDark")}
      onClick={toggle}
      className="flex size-9 items-center justify-center rounded-full border border-border bg-surface text-muted transition-colors hover:text-text"
    >
      {isDark ? <Sun className="size-4" /> : <Moon className="size-4" />}
    </button>
  );
}
