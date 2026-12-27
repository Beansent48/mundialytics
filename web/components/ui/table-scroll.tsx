"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

/**
 * A table that may be wider than the screen.
 *
 * When it is, the box takes the focus so that the arrow keys can scroll it, and
 * says what it holds. When everything fits it is a plain box: a stop that does
 * nothing is one more key press for whoever moves with the keyboard.
 */
export function TableScroll({ label, className, children }: {
  label: string; className?: string; children: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [scrolls, setScrolls] = useState(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const watch = new ResizeObserver(() => setScrolls(el.scrollWidth > el.clientWidth + 1));
    watch.observe(el);
    if (el.firstElementChild) watch.observe(el.firstElementChild);
    return () => watch.disconnect();
  }, []);

  return (
    <div ref={box} className={cn("overflow-x-auto", className)}
      {...(scrolls ? { tabIndex: 0, role: "region", "aria-label": label } : {})}>
      {children}
    </div>
  );
}
