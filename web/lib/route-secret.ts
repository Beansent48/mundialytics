/**
 * Auth for the operator-only routes (/api/revalidate, /api/seed-achievements).
 *
 * If REVALIDATE_SECRET is set it must match (?secret= or the
 * x-revalidate-secret header), whatever the Host says: the Host header is the
 * client's to write, so a localhost exception that also applied with a secret
 * set would let anyone through by sending `Host: localhost`.
 *
 * With no secret, a production build refuses everything: the only other check
 * would be that same Host header. `next dev` with no secret still accepts a
 * localhost Host, which keeps the local single-operator setup at zero
 * configuration (see README); scripts/run_update.ps1 treats a refusal as a
 * warning, never a failed run.
 */
export function authorizedBySecret(request: Request): boolean {
  const secret = process.env.REVALIDATE_SECRET;
  if (secret) {
    const provided =
      new URL(request.url).searchParams.get("secret") ??
      request.headers.get("x-revalidate-secret");
    return provided === secret;
  }
  if (process.env.NODE_ENV === "production") return false;
  const host = (request.headers.get("host") ?? "").split(":")[0];
  return host === "localhost" || host === "127.0.0.1" || host === "::1" || host === "[::1]";
}
