import type { PlanetarySchematic } from "../../types/planetaryIndustry.ts";
import { PLANET_TYPES_BY_RESOURCE } from "./planetaryShortageReport.ts";

export type ChainItem = { id: number; name: string; tier: number; recipe: PlanetarySchematic | null; planets: string[] };
const normalized = (value: string) => value.toLowerCase().replace(/[^a-z0-9]/g, "");
export function buildChainCatalog(recipes: PlanetarySchematic[]): Map<number, ChainItem> {
  const items = new Map<number, ChainItem>();
  for (const recipe of recipes) {
    if (items.get(recipe.output.type_id)?.recipe) throw new Error("Multiple SDE recipes found for a PI product. Refresh the schematic catalog.");
    items.set(recipe.output.type_id, { id: recipe.output.type_id, name: recipe.output.name, recipe, tier: -1, planets: [] });
  }
  for (const recipe of recipes) for (const input of recipe.inputs) {
    if (!items.has(input.type_id)) items.set(input.type_id, { id: input.type_id, name: input.name, recipe: null, tier: -1, planets: PLANET_TYPES_BY_RESOURCE[normalized(input.name)] ?? [] });
  }
  const visiting = new Set<number>();
  function tier(id: number): number {
    const item = items.get(id)!;
    if (item.tier >= 0) return item.tier;
    if (visiting.has(id)) throw new Error("The SDE PI recipe graph contains a cycle.");
    visiting.add(id);
    if (item.recipe) {
      if (!(item.recipe.cycle_time > 0) || !item.recipe.inputs.length || !(item.recipe.output.quantity > 0)) throw new Error("A PI recipe is incomplete. Refresh the SDE.");
      item.tier = 1 + Math.max(...item.recipe.inputs.map(input => tier(input.type_id)));
    } else {
      if (!item.planets.length) throw new Error(`Missing SDE recipe or raw-resource metadata for ${item.name}.`);
      item.tier = 0;
    }
    visiting.delete(id);
    if (item.tier > 4) throw new Error("PI recipe tiers exceed P4. Check the imported SDE.");
    return item.tier;
  }
  for (const id of items.keys()) tier(id);
  return items;
}
export function upstream(items: Map<number, ChainItem>, id: number): Set<number> {
  const result = new Set<number>();
  const visit = (key: number) => { if (result.has(key)) return; result.add(key); for (const input of items.get(key)?.recipe?.inputs ?? []) visit(input.type_id); };
  if (items.has(id)) visit(id);
  return result;
}
export function downstream(items: Map<number, ChainItem>, id: number): Set<number> {
  const result = new Set([id]);
  let changed = true;
  while (changed) {
    changed = false;
    for (const item of items.values()) if (!result.has(item.id) && item.recipe?.inputs.some(i => result.has(i.type_id))) { result.add(item.id); changed = true; }
  }
  return result;
}
export function planetProducts(items: Map<number, ChainItem>, planet: string) {
  return new Set([...items.values()].filter(item => [...upstream(items, item.id)].every(id => {
    const node = items.get(id)!;
    return node.recipe || node.planets.includes(planet);
  })).map(item => item.id));
}
export function chainLayout(items: Map<number, ChainItem>, selected: Set<number>) {
  const lanes = [0, 1, 2, 3, 4].map(t => [...items.values()].filter(i => i.tier === t && selected.has(i.id)).sort((a, b) => a.name.localeCompare(b.name)));
  const rows = Math.max(1, ...lanes.map(l => l.length)), height = rows * 104 + 80;
  const nodes = lanes.flatMap((lane, tier) => lane.map((item, index) => ({ item, x: tier * 294 + 18, y: (height - lane.length * 104) / 2 + index * 104 + 24 })));
  const byId = new Map(nodes.map(n => [n.item.id, n]));
  const edges = nodes.flatMap(n => (n.item.recipe?.inputs ?? []).filter(i => byId.has(i.type_id)).map(input => {
    const source = byId.get(input.type_id)!;
    return { from: source.item.id, to: n.item.id, quantity: input.quantity,
      path: `M ${source.x + 252} ${source.y + 38} C ${source.x + 276} ${source.y + 38}, ${n.x - 24} ${n.y + 38}, ${n.x} ${n.y + 38}` };
  }));
  return { nodes, edges, width: 5 * 294, height };
}
