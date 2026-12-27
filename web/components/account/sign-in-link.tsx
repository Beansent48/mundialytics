"use client";

import type { ComponentProps } from "react";

import { Link, usePathname } from "@/i18n/navigation";
import { rememberPlace } from "@/lib/after-sign-in";

/** A link to sign in (or up) that brings the person back here, query included:
 *  a duel's invitation is `?code=…`, and it used to be lost on the way. */
export function SignInLink({ href = "/sign-in", onClick, ...props }: Omit<ComponentProps<typeof Link>, "href"> & {
  href?: "/sign-in" | "/sign-up";
}) {
  const pathname = usePathname();
  return (
    <Link href={href} {...props}
      onClick={(event) => {
        onClick?.(event);
        if (!/^\/(sign-|forgot-|reset-)/.test(pathname)) rememberPlace(pathname + window.location.search);
      }} />
  );
}
