export type SpPilot = {
  character_id: number; character_name: string; first_at: string; last_at: string; observations: number; comparable: boolean;
  first_trained_sp: number; last_trained_sp: number; first_unallocated_sp: number; last_unallocated_sp: number;
  net_sp_gain: number | null; trained_sp_gain: number | null; unallocated_sp_gain: number | null;
  observed_pool_increases: number | null; training_allowance: number | null; estimated_extra_sp: number | null;
  covered_hours: number; largest_gap_hours: number;
};
export type SpChange = { character_id: number; character_name: string; from_at: string; to_at: string; net_sp_gain: number; trained_sp_gain: number; unallocated_sp_gain: number; interval_hours: number };
export type SpValues = { net_sp_gain: number; trained_sp_gain: number; unallocated_sp_gain: number };
export type SpHistory = {
  days: number; character_id: number | null; training_sp_per_hour: number; generated_at: string;
  characters: {character_id: number; character_name: string}[];
  summary: {net_sp_gain: number | null; trained_sp_gain: number | null; unallocated_sp_gain: number | null; observed_pool_increases: number | null; training_allowance: number | null; estimated_extra_sp: number | null; pilots: number; comparable_pilots: number; observations: number; coverage_from: string | null; coverage_to: string | null; largest_gap_hours: number; invalid_observations_ignored: number};
  pilots: SpPilot[]; series: (SpValues & {date: string})[]; months: (SpValues & {month: string})[]; largest_changes: SpChange[]; notes: string[];
};

export function validTrainingRate(text: string): boolean {
  const value = Number(text);
  return text.trim() !== "" && Number.isFinite(value) && value >= 0 && value <= 20000;
}

export function skillHistoryCsv(data: SpHistory): string {
  const cell = (value: unknown): string => {
    let text = value == null ? "" : String(value);
    if (typeof value === "string" && /^[\s]*[=+@-]/.test(text)) text = "'"+text;
    return `"${text.replace(/"/g, '""')}"`;
  };
  const rows: unknown[][] = [["record_type", "pilot", "from", "to", "trained_sp_gain", "unallocated_sp_gain", "combined_sp_gain", "estimated_extra_sp", "assumed_training_sp_per_hour"]];
  for (const p of data.pilots) rows.push(["pilot_summary",p.character_name,p.first_at,p.last_at,p.trained_sp_gain,p.unallocated_sp_gain,p.net_sp_gain,p.estimated_extra_sp,data.training_sp_per_hour]);
  for (const m of data.months) rows.push(["observed_month","All selected pilots",m.month,m.month,m.trained_sp_gain,m.unallocated_sp_gain,m.net_sp_gain,null,data.training_sp_per_hour]);
  for (const j of data.largest_changes) rows.push(["largest_observed_interval",j.character_name,j.from_at,j.to_at,j.trained_sp_gain,j.unallocated_sp_gain,j.net_sp_gain,null,data.training_sp_per_hour]);
  return rows.map(row=>row.map(cell).join(",")).join("\r\n")+"\r\n";
}
