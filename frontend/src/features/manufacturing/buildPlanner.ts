export type Recipe = { blueprint: string; output: number; inputs: { id: number; quantity: number }[] };
export type Material = { id: number; name: string; volume: number | null; recipe: Recipe | null };
export type Source = { key: string; station: string; location: string; label: string };
export type Snapshot = {
  root: number;
  items: Material[];
  allowed: boolean;
  sources: Source[];
  stock: { keys: string[]; items: Record<number, number> }[];
};
export type Mode = "build" | "buy" | "exclude";
export type Settings = {
  runs: number; rootME: number; componentME: number; deep: boolean; split: boolean;
  modes: Record<number, Mode>; efficiencies: Record<number, number>;
  selected: string[]; destination: string;
};
export const initialSettings: Settings = {
  runs: 1, rootME: 10, componentME: 0, deep: true, split: false,
  modes: {}, efficiencies: {}, selected: [], destination: "",
};
export const maxSources = 5;

function integer(value: number) {
  if (!Number.isSafeInteger(value) || value < 0) throw Error("Quantity out of range. Check the run count.");
  return value;
}

export function required(base: number, runs: number, me: number, split: boolean) {
  if (!Number.isInteger(me) || me < 0 || me > 10) throw Error("ME must be an integer from 0 to 10.");
  const quantity = Math.ceil(integer(base * (split ? 1 : runs) * (100 - me)) / 100);
  return Math.max(runs, quantity * (split ? runs : 1));
}

type Line = { item: Material; quantity: number };
export const manifest = (lines: Line[]) => lines.map(l => l.item.name + "\t" + l.quantity).join("\n");
export const volume = (lines: Line[]) => lines.some(l => l.item.volume == null)
  ? null : lines.reduce((sum, l) => sum + l.quantity * l.item.volume!, 0);

export function calculate(snapshot: Snapshot, settings: Settings) {
  const { root, items, stock, sources } = snapshot;
  const { runs, selected, destination, modes, efficiencies, componentME, rootME, deep, split } = settings;
  if (!integer(runs)) throw Error("Enter at least one run.");
  if (selected.length > maxSources) throw Error("Select up to five inventory sources.");
  const byId = new Map(items.map(i => [i.id, i]));
  const product = byId.get(root)!;
  const direct = new Set(product.recipe!.inputs.map(i => i.id));
  const modeFor = (item: Material): Mode => modes[item.id] ??
    (item.recipe && (deep || direct.has(item.id)) ? "build" : "buy");

  // Reverse postorder collects all parent requirements before allocating a shared input.
  const ordered: Material[] = [];
  const active = new Set<number>(), done = new Set<number>();
  function visit(id: number) {
    if (active.has(id)) throw Error("Circular SDE manufacturing recipe.");
    if (done.has(id)) return;
    const item = byId.get(id)!;
    active.add(id);
    if (id === root || modeFor(item) === "build") item.recipe?.inputs.forEach(i => visit(i.id));
    active.delete(id);
    done.add(id);
    ordered.push(item);
  }
  visit(root);

  const priority = selected.map(key => sources.find(s => s.key === key)!)
    .sort((a, b) => Number(b.station === destination) - Number(a.station === destination))
    .map(source => ({ source, counts: new Map<number, number>(), picks: [] as Line[] }));
  for (const bucket of stock) {
    const match = priority.find(p => bucket.keys.includes(p.source.key));
    if (!match) continue;
    for (const [key, count] of Object.entries(bucket.items)) {
      const id = Number(key);
      match.counts.set(id, integer((match.counts.get(id) || 0) + count));
    }
  }

  const need = new Map<number, number>();
  const rows = [], jobs = [], buy: Line[] = [];
  for (const item of ordered.reverse()) {
    const { id, recipe } = item;
    const target = id === root;
    const quantity = target ? integer(runs * recipe!.output) : need.get(id) || 0;
    if (!quantity) continue;
    const mode = target ? "build" : modeFor(item);
    let available = 0, used = 0, built = 0;
    if (!target) for (const p of priority) {
      const count = p.counts.get(id) || 0;
      available += count;
      const take = mode === "exclude" ? 0 : Math.min(quantity - used, count);
      if (take) p.picks.push({ item, quantity: take });
      used += take;
    }
    const short = quantity - used;
    const me = target ? rootME : efficiencies[id] ?? componentME;
    if (short && mode === "build" && recipe) {
      const batches = Math.ceil(short / recipe.output);
      built = integer(batches * recipe.output);
      const inputs = recipe.inputs.map(input => {
        const amount = required(input.quantity, batches, me, !target && split);
        need.set(input.id, integer((need.get(input.id) || 0) + amount));
        return { item: byId.get(input.id)!, quantity: amount };
      });
      jobs.push({ item, runs: batches, me, built, inputs });
    }
    if (target) continue;
    const purchase = mode === "buy" ? short : 0;
    if (purchase) buy.push({ item, quantity: purchase });
    const left = available - used + Math.max(0, built - short);
    rows.push({ item, quantity, mode, me, available, used, built, purchase, left });
  }
  const byName = (a: Line, b: Line) => a.item.name.localeCompare(b.item.name);
  rows.sort((a, b) => Number(direct.has(b.item.id)) - Number(direct.has(a.item.id)) || byName(a, b));
  const pickups = priority.filter(p => p.picks.length).map(p => ({
    source: p.source, local: p.source.station === destination, lines: p.picks.sort(byName),
  }));
  return { product, rows, jobs: jobs.reverse(), buy: buy.sort(byName), pickups };
}
