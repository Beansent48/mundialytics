"use client";

import { type KeyboardEvent, useRef } from "react";

import { cn } from "@/lib/utils";

/** The ids that tie a tab to its panel; the panel wears them. */
export function panelProps(id: string, key: string) {
  return { role: "tabpanel", id: `${id}-panel-${key}`, "aria-labelledby": `${id}-tab-${key}` } as const;
}

/** Tabs the way a keyboard expects them: one stop, and the arrows to move. */
export function Tabs<T extends string>({ id, label, tabs, value, onChange, text, className }: {
  id: string; label: string; tabs: readonly T[]; value: T;
  onChange: (tab: T) => void; text: (tab: T) => string; className?: string;
}) {
  const list = useRef<HTMLDivElement>(null);

  function onKeyDown(event: KeyboardEvent) {
    const at = tabs.indexOf(value);
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    const next = (to + tabs.length) % tabs.length;
    onChange(tabs[next]);
    (list.current?.children[next] as HTMLElement | undefined)?.focus();
  }

  return (
    <div ref={list} role="tablist" aria-label={label} onKeyDown={onKeyDown}
      className={cn("flex gap-1 border-b border-border", className)}>
      {tabs.map((tab) => (
        <button key={tab} type="button" role="tab" id={`${id}-tab-${tab}`}
          aria-selected={value === tab} aria-controls={value === tab ? `${id}-panel-${tab}` : undefined}
          tabIndex={value === tab ? 0 : -1} onClick={() => onChange(tab)}
          className={cn("relative min-h-11 px-4 text-[0.88rem] font-medium transition-colors",
            value === tab ? "text-text" : "text-muted hover:text-text")}>
          {text(tab)}
          {value === tab ? <span className="absolute inset-x-4 -bottom-px h-0.5 rounded-full bg-brand" /> : null}
        </button>
      ))}
    </div>
  );
}
