/** CCP jump-drive timer rules; see docs/jump-fatigue.md for sources and scope. */
export const MAX_FATIGUE_SECONDS = 5 * 60 * 60;
export const MAX_COOLDOWN_SECONDS = 30 * 60;

export type FatigueLeg = {
  jump_index: number;
  distance_ly: number;
  from_system: { name: string };
  to_system: { name: string };
};
export type FatigueOptions = {
  startTimeMs: number;
  startingFatigueSeconds: number;
  startingCooldownSeconds: number;
  distanceMultiplier: number;
  extraWaitSeconds: number;
  strategy: "earliest" | "clear";
};
export type FatigueStep = FatigueLeg & {
  waitSeconds: number;
  fatigueBeforeSeconds: number;
  fatigueAfterSeconds: number;
  cooldownSeconds: number;
  jumpTimeMs: number;
  nextJumpTimeMs: number;
};

function bounded(value: number, label: string, maximum = Number.MAX_SAFE_INTEGER): number {
  if (!Number.isFinite(value) || value < 0 || value > maximum) {
    throw new Error(`${label} must be between 0 and ${maximum}.`);
  }
  return value;
}

export function fatigueProfile(ship: { name: string; ship_class?: string }) {
  if (ship.ship_class === "Jump Freighter" || ["Rhea", "Ark", "Anshar", "Nomad"].includes(ship.name)) {
    return { distanceMultiplier: 0.1, label: "Jump freighter · 90% distance reduction" };
  }
  if (ship.ship_class === "Capital Industrial Ship" || ship.name === "Rorqual") {
    return { distanceMultiplier: 0.1, label: "Rorqual · 90% distance reduction" };
  }
  if (ship.ship_class === "Black Ops" || ["Redeemer", "Sin", "Widow", "Panther", "Marshal"].includes(ship.name)) {
    return { distanceMultiplier: 0.25, label: "Black Ops · 75% distance reduction" };
  }
  return { distanceMultiplier: 1, label: "Combat capital · full distance" };
}

export function timersAfterJump(distanceLy: number, fatigueSeconds: number, distanceMultiplier: number) {
  bounded(distanceLy, "Jump distance");
  bounded(fatigueSeconds, "Starting fatigue", MAX_FATIGUE_SECONDS);
  bounded(distanceMultiplier, "Distance multiplier", 1);
  // Only the distance is reduced by hull bonuses; the fixed +1 is preserved.
  const factor = 1 + distanceLy * distanceMultiplier;
  return {
    cooldownSeconds: Math.min(MAX_COOLDOWN_SECONDS, Math.max(60 * factor, fatigueSeconds / 10)),
    fatigueSeconds: Math.min(MAX_FATIGUE_SECONDS, Math.max(600, fatigueSeconds) * factor),
  };
}

export function planJumpFatigue(legs: readonly FatigueLeg[], options: FatigueOptions) {
  if (!Number.isFinite(options.startTimeMs) || Number.isNaN(new Date(options.startTimeMs).getTime())) {
    throw new Error("Choose a valid plan start time.");
  }
  bounded(options.startingFatigueSeconds, "Starting fatigue", MAX_FATIGUE_SECONDS);
  bounded(options.startingCooldownSeconds, "Starting cooldown", MAX_COOLDOWN_SECONDS);
  bounded(options.distanceMultiplier, "Distance multiplier", 1);
  bounded(options.extraWaitSeconds, "Additional wait", 24 * 60 * 60);
  if (!["earliest", "clear"].includes(options.strategy)) throw new Error("Choose a timing strategy.");
  let timeMs = options.startTimeMs;
  let fatigue = options.startingFatigueSeconds;
  let cooldown = options.startingCooldownSeconds;
  const steps: FatigueStep[] = legs.map((leg, index) => {
    const waitSeconds = Math.max(cooldown, options.strategy === "clear" ? fatigue : 0)
      + (index > 0 ? options.extraWaitSeconds : 0);
    timeMs += waitSeconds * 1000;
    if (!Number.isFinite(timeMs) || Number.isNaN(new Date(timeMs).getTime())) throw new Error("Planned time is out of range.");
    fatigue = Math.max(0, fatigue - waitSeconds);
    const fatigueBeforeSeconds = fatigue;
    const next = timersAfterJump(leg.distance_ly, fatigue, options.distanceMultiplier);
    fatigue = next.fatigueSeconds;
    cooldown = next.cooldownSeconds;
    return { ...leg, waitSeconds, fatigueBeforeSeconds, fatigueAfterSeconds: fatigue,
      cooldownSeconds: cooldown, jumpTimeMs: timeMs, nextJumpTimeMs: timeMs + cooldown * 1000 };
  });
  return { steps, totalWaitSeconds: (timeMs - options.startTimeMs) / 1000,
    arrivalTimeMs: timeMs, arrivalFatigueSeconds: fatigue, arrivalCooldownSeconds: cooldown,
    nextJumpTimeMs: timeMs + cooldown * 1000, fatigueClearsTimeMs: timeMs + fatigue * 1000 };
}

/** Round upward for display so a fractional second never suggests an early jump. */
export function fatigueDuration(seconds: number): string {
  let remaining = Math.ceil(Math.max(0, seconds));
  const hours = Math.floor(remaining / 3600); remaining %= 3600;
  const minutes = Math.floor(remaining / 60); const rest = remaining % 60;
  return [hours ? `${hours}h` : "", minutes ? `${minutes}m` : "", rest ? `${rest}s` : ""].filter(Boolean).join(" ") || "0s";
}

export function utcPlanInput(timeMs: number): string {
  return new Date(timeMs).toISOString().slice(0, 19);
}

export function parseUtcPlanInput(value: string): number {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?$/.test(value)) throw new Error("Choose a valid UTC plan start.");
  const normalized = value.length === 16 ? `${value}:00` : value;
  const result = Date.parse(`${normalized}Z`);
  if (!Number.isFinite(result) || utcPlanInput(result) !== normalized) throw new Error("Choose a valid UTC plan start.");
  return result;
}
