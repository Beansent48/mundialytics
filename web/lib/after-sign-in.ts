/**
 * Where to go once signed in: back to what the person was doing.
 *
 * Kept in the tab and not in the address, so it survives the hop from "sign in"
 * to "create an account" and to Google, and nobody can send a link that signs
 * a person in and drops them on an address of the sender's choosing.
 */
const KEY = "mundialytics.after-sign-in";
const DEFAULT = "/profile";

/** Only a path of this site: "//elsewhere" and "/\elsewhere" are other sites. */
export function ownPath(value: string | null | undefined): string {
  return value && /^\/(?![/\\])/.test(value) ? value : DEFAULT;
}

export function rememberPlace(path: string) {
  try {
    sessionStorage.setItem(KEY, path);
  } catch {
    // Storage can be off; signing in then lands on the profile.
  }
}

export function placeToReturn(): string {
  try {
    return ownPath(sessionStorage.getItem(KEY));
  } catch {
    return DEFAULT;
  }
}

export function forgetPlace() {
  try {
    sessionStorage.removeItem(KEY);
  } catch {}
}
