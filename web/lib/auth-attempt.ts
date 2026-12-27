type Answer = { error: { code?: string; status?: number } | null };

/**
 * An auth call that always answers. With the network down the client throws
 * instead of returning its `error`, and the button that was waiting for it kept
 * spinning until the page was reloaded.
 */
export async function attempt<T extends Answer>(call: Promise<T>): Promise<T | { data: null; error: { code: string } }> {
  try {
    const answer = await call;
    if (answer.error && !answer.error.code && answer.error.status === 429) {
      return { data: null, error: { code: "TOO_MANY_REQUESTS" } };
    }
    return answer;
  } catch {
    return { data: null, error: { code: "OFFLINE" } };
  }
}
