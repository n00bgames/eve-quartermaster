import type { EqmCharacter } from "../../types/characters";

const prefix = "#fw-retire?";
const pendingKey = "eqm:fw:pending";
export type FwRequest = { pilot: string; at: number };

export function parseCommander(hash: string, now: number): FwRequest | null {
  if (!hash.startsWith(prefix) || hash.length > 1024 || /%(?![0-9a-f]{2})/i.test(hash)) return null;
  const params = new URLSearchParams(hash.slice(prefix.length));
  const pilot = params.get("pilot")?.trim();
  const raw = params.get("at");
  if ([...params].length !== 2 || !pilot || pilot.length > 64 || /[\p{Cc}\p{Cf}\uFFFD]/u.test(pilot) ||
      !raw || !/^\d{13}$/.test(raw)) return null;
  const at = Number(raw);
  if (at > now || now - at > 600000) return null;
  return {pilot, at};
}

// Fragments stay out of HTTP requests. Keep a short-lived request across an SSO
// redirect in this tab only, then consume it once the user is signed in.
export function receiveCommander(): string {
  const hash = window.location.hash;
  if (hash.startsWith(prefix)) {
    window.history.replaceState(window.history.state, "", window.location.pathname + window.location.search);
    try {
      sessionStorage.removeItem(pendingKey);
      if (parseCommander(hash, Date.now())) sessionStorage.setItem(pendingKey, hash);
    } catch { /* In-memory confirmation still works without a redirect. */ }
    return hash.length <= 1024 ? hash : prefix;
  }
  try {
    const pending = sessionStorage.getItem(pendingKey);
    if (pending && parseCommander(pending, Date.now())) return pending;
    sessionStorage.removeItem(pendingKey);
  } catch { /* Browser storage is optional. */ }
  return "";
}

export function consumeCommander() {
  try { sessionStorage.removeItem(pendingKey); } catch { /* Nothing persisted. */ }
}

export function ownedPilot(roster: EqmCharacter[], userId: number, name: string) {
  const matches = roster.filter(pilot => pilot.owner_user_id === userId && pilot.can_view_detail &&
    pilot.character_id && pilot.character_id > 0 && pilot.name.trim().toLowerCase() === name.toLowerCase());
  return matches.length === 1 ? matches[0] : null;
}
