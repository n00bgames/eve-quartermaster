export type Retirement = { at: number; source: "manual" | "prompt" | "commander"; faction?: string };
export const timerKey = (userId: number, pilotId: number) => `eqm:fw:v1:${userId}:${pilotId}`;
export const cooldownMs = 24 * 60 * 60 * 1000;

export function eveInput(ms: number) {
  return new Date(ms).toISOString().slice(0, 19);
}

export function parseEveTime(input: string, now: number): number {
  const seconds = input.length === 16 ? input + ":00" : input;
  const at = Date.parse(seconds + "Z");
  if (!Number.isFinite(at) || at < 0 || eveInput(at) !== seconds || at > now)
    throw new Error("Enter a valid retirement time in EVE time (UTC), up to the present.");
  return at;
}

export function readRetirement(raw: string | null, now: number): Retirement | null {
  if (!raw) return null;
  try {
    const value = JSON.parse(raw);
    if (!Number.isSafeInteger(value?.at) || value.at < 0 || value.at > now ||
      !["manual", "prompt", "commander"].includes(value.source) ||
      (value.faction != null && typeof value.faction !== "string")) return null;
    return value;
  } catch { return null; }
}

// The Gamelog records the question, even when the pilot clicks Cancel.
export function retirementPrompt(log: string, pilot: string, now: number): Retirement | null {
  const header = log.split(/\r?\n/, 6);
  const listener = header.find(line => /^\s*Listener:/.test(line))?.split(":").slice(1).join(":").trim();
  if (!header.some(line => line.trim() === "Gamelog") ||
      listener?.toLowerCase() !== pilot.trim().toLowerCase()) return null;
  const pattern = /^\[\s*(\d{4}\.\d{2}\.\d{2}) (\d\d:\d\d:\d\d)\s*\] \(question\) You are about to retire from fighting for (?:the )?([^\r\n<>]{1,80})\. Are you sure you wish to proceed\?\s*$/gm;
  let latest: Retirement | null = null;
  for (const match of log.matchAll(pattern)) {
    const at = parseEveTime(match[1].replace(/\./g, "-") + "T" + match[2], now);
    if (!latest || at > latest.at) latest = { at, source: "prompt", faction: match[3] };
  }
  return latest;
}

export function countdown(at: number, now: number) {
  const left = Math.ceil(Math.max(0, at + cooldownMs - now) / 1000);
  return [Math.floor(left / 3600), Math.floor(left / 60) % 60, left % 60]
    .map(value => String(value).padStart(2, "0")).join(":");
}
