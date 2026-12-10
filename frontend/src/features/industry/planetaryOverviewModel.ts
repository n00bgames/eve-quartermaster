import type { PlanetaryColony, PlanetaryIndustryPayload, PlanetarySchematicMaterial } from "../../types/planetaryIndustry.ts";

export type OverviewPrices = {
  prices: Record<string, number>;
  fetched_at: string | null;
  expires_at: string | null;
  status: "fresh" | "stale" | "unavailable";
  busy: boolean;
  notice?: string | null;
  basis: string;
};
export type MaterialFlow = { typeId: number; name: string; supply: number; demand: number; stock: number };
export type OverviewColony = {
  colony: PlanetaryColony;
  flows: MaterialFlow[];
  production: { pinIds: number[]; output: PlanetarySchematicMaterial; inputs: PlanetarySchematicMaterial[]; hourly: number; running: number }[];
  extractors: { pinId: number; typeId: number | null; name: string; hourly: number | null; expiry: string | null; status: string; heads: number }[];
  stored: number;
  capacity: number | null;
  storagePercent: number | null;
  alerts: number;
};
export type OverviewGroup = { key: string; name: string; characters: { id: number; name: string; portrait: string | null; colonies: OverviewColony[] }[] };

const finite = (value: number) => Number.isFinite(value) && value > 0 ? value : 0;
const hourly = (quantity: number, cycle: number) => cycle > 0 ? finite(quantity) * 3600 / cycle : 0;

export function summarizeColony(colony: PlanetaryColony, asOf: string): OverviewColony {
  const flows = new Map<number, MaterialFlow>();
  const material = (id: number, name: string) => {
    if (!flows.has(id)) flows.set(id, { typeId: id, name, supply: 0, demand: 0, stock: 0 });
    return flows.get(id)!;
  };
  const production = new Map<number, OverviewColony["production"][number]>();
  const extractors: OverviewColony["extractors"] = [];
  let stored = 0, capacity = 0, capacityKnown = false, storageAlerts = 0, unknownRecipes = 0;
  for (const pin of colony.pins) {
    for (const item of pin.contents) material(item.type_id, item.name).stock += finite(item.amount);
    if (pin.capacity_m3 != null && pin.capacity_m3 > 0) {
      capacityKnown = true;
      capacity += pin.capacity_m3;
      stored += finite(pin.stored_volume);
      if (pin.stored_volume / pin.capacity_m3 >= .9) storageAlerts++;
    }
    if (pin.is_factory && !pin.schematic) unknownRecipes++;
    if (pin.schematic && pin.is_factory) {
      const recipe = pin.schematic;
      const outputPerHour = hourly(recipe.output.quantity, recipe.cycle_time);
      material(recipe.output.type_id, recipe.output.name).supply += outputPerHour;
      for (const item of recipe.inputs) material(item.type_id, item.name).demand += hourly(item.quantity, recipe.cycle_time);
      const row = production.get(recipe.id) ?? { pinIds: [], output: recipe.output, inputs: recipe.inputs, hourly: 0, running: 0 };
      row.pinIds.push(pin.pin_id);
      row.hourly += outputPerHour;
      if (pin.projected_status === "running") row.running++;
      production.set(recipe.id, row);
    }
    if (pin.is_extractor) {
      const extractor = pin.extractor;
      const end = pin.expiry_time ? Date.parse(pin.expiry_time) : NaN;
      const expired = pin.projected_status === "expired" || pin.status === "expired" || (Number.isFinite(end) && end <= Date.parse(asOf));
      const knownProgram = extractor && extractor.product_type_id && extractor.cycle_time && extractor.cycle_count > 0 && Number.isFinite(end);
      const rate = expired ? 0 : knownProgram ? finite(extractor.projected_daily_output) / 24 : null;
      const typeId = extractor?.product_type_id ?? null;
      if (typeId && rate != null) material(typeId, extractor?.product_name ?? `Type ${typeId}`).supply += rate;
      extractors.push({ pinId: pin.pin_id, typeId, name: extractor?.product_name ?? "Unconfigured extractor", hourly: rate,
        expiry: pin.expiry_time ?? null, status: expired ? "expired" : pin.projected_status, heads: extractor?.head_count ?? 0 });
    }
  }
  const alerts = colony.pins.filter(p => ["expired", "expiring", "starved", "blocked", "full"].includes(p.projected_status)).length
    + storageAlerts + unknownRecipes + extractors.filter(e => e.hourly == null).length + (colony.projection.warning ? 1 : 0);
  return { colony, flows: [...flows.values()].sort((a, b) => a.name.localeCompare(b.name)),
    production: [...production.values()].sort((a, b) => a.output.name.localeCompare(b.output.name)), extractors,
    stored, capacity: capacityKnown ? capacity : null, storagePercent: capacityKnown ? stored / capacity * 100 : null, alerts };
}

export function groupOverview(data: PlanetaryIndustryPayload, colonies: PlanetaryColony[]): OverviewGroup[] {
  const groups = new Map<string, OverviewGroup>();
  const characters = new Map(data.characters.map(c => [c.id, c]));
  for (const colony of colonies) {
    const character = characters.get(colony.character_id);
    // Group by stable EQM account ID, never by a possibly duplicated display name.
    const key = character?.account_id != null ? `account-${character.account_id}` : "unassigned";
    const group = groups.get(key) ?? { key, name: character?.account_name ?? (key === "unassigned" ? "Unassigned account" : "EQM account"), characters: [] };
    let pilot = group.characters.find(c => c.id === colony.character_id);
    if (!pilot) {
      pilot = { id: colony.character_id, name: colony.character_name, portrait: character?.portrait_url ?? colony.character_portrait_url ?? null, colonies: [] };
      group.characters.push(pilot);
    }
    pilot.colonies.push(summarizeColony(colony, data.as_of));
    groups.set(key, group);
  }
  for (const group of groups.values()) group.characters.sort((a, b) => a.name.localeCompare(b.name));
  return [...groups.values()].sort((a, b) => a.name.localeCompare(b.name));
}

export function netFlows(colonies: OverviewColony[]): MaterialFlow[] {
  const merged = new Map<number, MaterialFlow>();
  for (const colony of colonies) for (const flow of colony.flows) {
    const row = merged.get(flow.typeId) ?? { ...flow, supply: 0, demand: 0, stock: 0 };
    row.supply += flow.supply; row.demand += flow.demand; row.stock += flow.stock;
    merged.set(flow.typeId, row);
  }
  return [...merged.values()];
}

export function valueFlows(flows: MaterialFlow[], prices: OverviewPrices | null, mode: "monthly" | "stock") {
  let value = 0, missing = 0, items = 0;
  for (const flow of flows) {
    const quantity = mode === "stock" ? flow.stock : Math.max(0, flow.supply - flow.demand) * 24 * 30;
    if (quantity <= 1e-8) continue;
    items++;
    const price = prices?.prices[String(flow.typeId)];
    if (price == null || !Number.isFinite(price) || price <= 0) missing++;
    else value += quantity * price;
  }
  return { value: prices && missing === 0 ? value : null, pricedSubtotal: value, missing, items };
}

export function inputRunway(flow: MaterialFlow): number | null {
  const deficit = flow.demand - flow.supply;
  return deficit > 1e-8 ? flow.stock / deficit : null;
}
