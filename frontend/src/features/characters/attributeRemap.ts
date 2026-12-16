import type { SkillQueueEntry } from "../../types/skills";

export const ATTRIBUTES = ["intelligence", "perception", "memory", "willpower", "charisma"] as const;
export type Attribute = typeof ATTRIBUTES[number];
export type Attributes = Record<Attribute, number>;
export type SkillMetadata = { primary: Attribute | null; secondary: Attribute | null; rank: number | null };
export type Accelerator = { type_id: number; name: string; bonuses: Attributes; base_duration_seconds: number };
export type RemapInput = {
  character_id: number; character_name: string; fetched_at: string;
  attributes: Attributes; bonus_remaps: number | null; remap_available_after: string | null; last_remap_date: string | null;
  implant_bonuses: Attributes | null; implants: { type_id: number; name: string }[]; implant_note: string | null;
  biology_level: number; accelerators: Accelerator[];
  skill_metadata: Record<string, SkillMetadata>;
  skills: { skill_type_id: number; skillpoints_in_skill: number }[];
  queue: SkillQueueEntry[];
};
export type TrainingWork = { name: string; level: number; position: number; skillId: number; sp: number; primary: Attribute; secondary: Attribute };
export type Workload = { rows: TrainingWork[]; problems: string[]; completed: number; projected: number; totalSp: number; paused: boolean };
export type Boost = { bonuses: Attributes; seconds: number };
export const uniformAttributes = (value: number): Attributes => Object.fromEntries(ATTRIBUTES.map(a => [a, value])) as Attributes;
export const DEFAULT_BASE: Attributes = { intelligence: 20, perception: 20, memory: 20, willpower: 20, charisma: 19 };
const finite = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value);
const spNumber = (value: unknown): value is number => finite(value) && value >= 0;
const stamp = (value?: string | null): number | null => {
  if (!value) return null;
  const result = Date.parse(value);
  return Number.isFinite(result) ? result : null;
};

export function validBase(base: Attributes): boolean {
  return ATTRIBUTES.every(a => Number.isInteger(base[a]) && base[a] >= 17 && base[a] <= 27)
    && ATTRIBUTES.reduce((sum, a) => sum + base[a], 0) === 99;
}

export function inferBase(effective: Attributes, implants: Attributes | null, activeBoost?: Attributes): Attributes | null {
  if (!implants || !ATTRIBUTES.every(a => finite(effective[a]) && finite(implants[a]) && (!activeBoost || finite(activeBoost[a])))) return null;
  const base = Object.fromEntries(ATTRIBUTES.map(a => [a, effective[a] - implants[a] - (activeBoost?.[a] ?? 0)])) as Attributes;
  return validBase(base) ? base : null;
}

export function skillLevelSp(rank: number | null, level: number): number | null {
  if (!finite(rank) || rank <= 0 || !Number.isInteger(level) || level < 0 || level > 5) return null;
  if (level === 0) return 0;
  return Math.ceil(250 * rank * 2 ** (2.5 * (level - 1)));
}

export function remainingWork(input: RemapInput, now = Date.now()): Workload {
  const rows: TrainingWork[] = [], problems: string[] = [];
  const learned = new Map(input.skills.filter(r => spNumber(r.skillpoints_in_skill)).map(r => [r.skill_type_id, r.skillpoints_in_skill]));
  const positions = new Set<number>();
  let completed = 0, projected = 0, paused = false;
  for (const entry of [...input.queue].sort((a,b) => a.queue_position - b.queue_position)) {
    if (positions.has(entry.queue_position)) { problems.push("Duplicate queue positions; reload the ESI snapshot."); continue; }
    positions.add(entry.queue_position);
    const meta = input.skill_metadata[String(entry.skill_type_id)];
    const start = stamp(entry.start_date), finish = stamp(entry.finish_date);
    if ((entry.start_date && start === null) || (entry.finish_date && finish === null) || (start !== null && finish !== null && finish <= start)) {
      problems.push(`${entry.skill_name}: invalid queue dates.`); continue;
    }
    const endSp = spNumber(entry.level_end_sp) ? entry.level_end_sp : skillLevelSp(meta?.rank ?? null, entry.finished_level);
    if (finish !== null && finish <= now) {
      if (endSp !== null) learned.set(entry.skill_type_id, Math.max(learned.get(entry.skill_type_id) ?? 0, endSp));
      completed++; continue;
    }
    const levelStart = spNumber(entry.level_start_sp) ? entry.level_start_sp : skillLevelSp(meta?.rank ?? null, entry.finished_level - 1);
    if (endSp === null || levelStart === null || !Number.isInteger(entry.finished_level) || entry.finished_level < 1 || entry.finished_level > 5 || endSp < levelStart) {
      problems.push(`${entry.skill_name}: missing or invalid SP boundaries/rank. Import current SDE dogma.`); continue;
    }
    if (spNumber(entry.training_start_sp) && (entry.training_start_sp < levelStart || entry.training_start_sp > endSp)) {
      problems.push(`${entry.skill_name}: inconsistent training start SP.`); continue;
    }
    let trained = Math.max(levelStart, learned.get(entry.skill_type_id) ?? 0,
      spNumber(entry.training_start_sp) ? entry.training_start_sp : levelStart);
    if (start !== null && finish !== null && start <= now && now < finish && spNumber(entry.training_start_sp) && entry.training_start_sp <= endSp) {
      trained = Math.max(trained, entry.training_start_sp + (endSp - entry.training_start_sp) * (now - start) / (finish - start));
      projected++;
    }
    if (start === null || finish === null) paused = true;
    const sp = Math.max(0, endSp - trained);
    learned.set(entry.skill_type_id, Math.max(learned.get(entry.skill_type_id) ?? 0, endSp));
    if (sp === 0) { completed++; continue; }
    if (!meta?.primary || !meta?.secondary || !ATTRIBUTES.includes(meta.primary) || !ATTRIBUTES.includes(meta.secondary)) {
      problems.push(`${entry.skill_name}: primary/secondary attributes are missing. Import current SDE dogma.`); continue;
    }
    rows.push({ name: entry.skill_name, level: entry.finished_level, position: entry.queue_position,
      skillId: entry.skill_type_id, sp, primary: meta.primary, secondary: meta.secondary });
  }
  return { rows, problems, completed, projected, paused, totalSp: rows.reduce((sum,r) => sum + r.sp, 0) };
}

export function legalRemaps(): Attributes[] {
  const results: Attributes[] = [];
  for (let i=17;i<=27;i++) for (let p=17;p<=27;p++) for (let m=17;m<=27;m++) for (let w=17;w<=27;w++) {
    const c=99-i-p-m-w;
    if (c>=17 && c<=27) results.push({ intelligence:i, perception:p, memory:m, willpower:w, charisma:c });
  }
  return results;
}
const REMAPS = legalRemaps();

function rate(base: Attributes, implants: Attributes, primary: Attribute, secondary: Attribute, multiplier: number, extra?: Attributes): number {
  return (base[primary] + implants[primary] + (extra?.[primary] ?? 0)
    + (base[secondary] + implants[secondary] + (extra?.[secondary] ?? 0)) / 2) * multiplier / 60;
}

/** EVE's training rate for one skill, expressed in skill points per hour. */
export function skillPointsPerHour(base: Attributes, implants: Attributes, primary: Attribute, secondary: Attribute, multiplier = 1, extra?: Attributes): number {
  return rate(base, implants, primary, secondary, multiplier, extra) * 3600;
}

// The booster expires in wall-clock training time, potentially in the middle of a queued level.
export function trainingSeconds(rows: TrainingWork[], base: Attributes, implants: Attributes, multiplier = 1, boost?: Boost): number {
  let elapsed=0;
  for (const row of rows) {
    let sp=row.sp;
    if (boost && elapsed < boost.seconds) {
      const speed=rate(base,implants,row.primary,row.secondary,multiplier,boost.bonuses);
      const seconds=Math.min(boost.seconds-elapsed,sp/speed);
      elapsed+=seconds;sp=Math.max(0,sp-seconds*speed);
    }
    elapsed+=sp/rate(base,implants,row.primary,row.secondary,multiplier);
  }
  return elapsed;
}

export type QueueRateRow = TrainingWork & {
  normalSpPerHour: number;
  activeSpPerHour: number;
  effectiveSpPerHour: number;
  seconds: number;
};
export type QueueSummary = {
  totalSp: number;
  totalSeconds: number;
  normalSeconds: number;
  averageSpPerHour: number;
  normalAverageSpPerHour: number;
  rows: QueueRateRow[];
};

/**
 * Explain the whole queue rather than only returning a duration. A booster can
 * expire in the middle of a skill, so the displayed effective rate is the
 * actual SP divided by that skill's wall-clock duration.
 */
export function queueSummary(rows: TrainingWork[], base: Attributes, implants: Attributes, multiplier = 1, boost?: Boost): QueueSummary {
  let elapsed = 0;
  const rateRows = rows.map((row) => {
    const normalSpPerHour = skillPointsPerHour(base, implants, row.primary, row.secondary, multiplier);
    const remainingBoost = boost ? Math.max(0, boost.seconds - elapsed) : 0;
    const activeSpPerHour = remainingBoost > 0
      ? skillPointsPerHour(base, implants, row.primary, row.secondary, multiplier, boost?.bonuses)
      : normalSpPerHour;
    const rowBoost = remainingBoost > 0 && boost ? { bonuses: boost.bonuses, seconds: remainingBoost } : undefined;
    const seconds = trainingSeconds([row], base, implants, multiplier, rowBoost);
    elapsed += seconds;
    return { ...row, normalSpPerHour, activeSpPerHour, effectiveSpPerHour: row.sp / Math.max(seconds / 3600, Number.EPSILON), seconds };
  });
  const totalSp = rows.reduce((sum, row) => sum + row.sp, 0);
  const totalSeconds = rateRows.reduce((sum, row) => sum + row.seconds, 0);
  const normalSeconds = trainingSeconds(rows, base, implants, multiplier);
  return {
    totalSp,
    totalSeconds,
    normalSeconds,
    averageSpPerHour: totalSeconds > 0 ? totalSp / (totalSeconds / 3600) : 0,
    normalAverageSpPerHour: normalSeconds > 0 ? totalSp / (normalSeconds / 3600) : 0,
    rows: rateRows,
  };
}

export type RemapResult = { base: Attributes; currentSeconds: number; optimalSeconds: number; savedSeconds: number; savedPercent: number; candidates: number };
export function optimizeRemap(rows: TrainingWork[], current: Attributes, implants: Attributes, multiplier=1, boost?: Boost): RemapResult {
  if (!validBase(current)) throw new Error("Current base attributes must each be 17–27 and total 99.");
  if (!rows.length || rows.some(r => !finite(r.sp) || r.sp<0 || !ATTRIBUTES.includes(r.primary) || !ATTRIBUTES.includes(r.secondary))) throw new Error("A complete remaining queue is required.");
  if (!ATTRIBUTES.every(a => finite(implants[a]) && implants[a]>=0 && implants[a]<=10)) throw new Error("Implant bonuses must be 0–10.");
  if (![0.5,1].includes(multiplier)) throw new Error("Choose Omega or Alpha training speed.");
  if (boost && (!finite(boost.seconds) || boost.seconds<=0 || boost.seconds>365*86400 || !ATTRIBUTES.every(a => finite(boost.bonuses[a]) && boost.bonuses[a]>=0 && boost.bonuses[a]<=100))) throw new Error("Enter a valid accelerator bonus and duration (up to 365 days).");
  // Without a booster, order is irrelevant: aggregate identical pairs before testing all legal maps.
  const grouped=new Map<string,TrainingWork>();
  if (!boost) for(const r of rows) {
    const key=r.primary+':'+r.secondary, previous=grouped.get(key);
    grouped.set(key,{...r,sp:r.sp+(previous?.sp ?? 0)});
  }
  const work=boost ? rows : [...grouped.values()];
  const currentSeconds=trainingSeconds(work,current,implants,multiplier,boost);
  let best={...current}, bestSeconds=currentSeconds, bestDistance=0;
  for (const candidate of REMAPS) {
    const seconds=trainingSeconds(work,candidate,implants,multiplier,boost);
    const distance=ATTRIBUTES.reduce((sum,a) => sum+Math.abs(candidate[a]-current[a]),0);
    if (seconds<bestSeconds-1e-6 || (Math.abs(seconds-bestSeconds)<=1e-6 && distance<bestDistance)) {
      best=candidate;bestSeconds=seconds;bestDistance=distance;
    }
  }
  const savedSeconds=Math.max(0,currentSeconds-bestSeconds);
  return {base:best,currentSeconds,optimalSeconds:bestSeconds,savedSeconds,savedPercent:currentSeconds>0 ? savedSeconds/currentSeconds*100 : 0,candidates:REMAPS.length};
}

export function remapDuration(seconds: number): string {
  if (!finite(seconds)) return "Unavailable";
  const minutes=Math.ceil(Math.max(0,seconds)/60), days=Math.floor(minutes/1440), hours=Math.floor(minutes%1440/60), mins=minutes%60;
  return [days ? `${days}d` : "", hours ? `${hours}h` : "", mins ? `${mins}m` : ""].filter(Boolean).join(" ") || "0m";
}
export function remapAdjustment(current: number, target: number): string {
  const change=target-current;
  return change>0 ? `Increase by ${change}` : change<0 ? `Decrease by ${-change}` : "No change";
}
export function remapCopy(result: RemapResult, current?: Attributes): string {
  return "Recommended EVE Neural Remapping changes:\n"+ATTRIBUTES.map(a=>`${a[0].toUpperCase()+a.slice(1)}: ${current ? remapAdjustment(current[a],result.base[a])+"; " : ""}set green Remappable points to ${result.base[a]-17} (17 fixed Base Points + ${result.base[a]-17} = ${result.base[a]} before implants/accelerator)`).join("\n")
    +`\nAllocate 14 green points in total.\nEstimated queue saving: ${remapDuration(result.savedSeconds)}`;
}
