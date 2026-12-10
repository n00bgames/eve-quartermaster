import { useEffect, useMemo, useRef, useState } from "react";
import { RefreshCw, X } from "lucide-react";
import type { PlanetarySchematic } from "../../types/planetaryIndustry";
import type { OverviewPrices } from "./planetaryOverviewModel";
import { buildChainCatalog, chainLayout, downstream, planetProducts, upstream, type ChainItem } from "./piChainModel";
import "./piProductChains.css";
import { PiNearbyPlanets } from "./PiNearbyPlanets";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Quote = { price: number | null; fetched_at: string | null; expires_at: string | null; status: string };
const tiers = ["Raw resources", "Processed materials", "Refined commodities", "Specialized commodities", "Advanced commodities"];
const planetTypes: Record<string, number> = { Barren: 2016, Gas: 13, Ice: 12, Lava: 2015, Oceanic: 2014, Plasma: 2063, Storm: 2017, Temperate: 11 };
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const money = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 2 });

export function PiProductChains({ recipes, api }: { recipes: PlanetarySchematic[]; api: Api }) {
  const catalog = useMemo(() => { try { return { items: buildChainCatalog(recipes), error: "" }; } catch (error) { return { items: new Map<number, ChainItem>(), error: error instanceof Error ? error.message : "SDE recipes unavailable" }; } }, [recipes]);
  const items = catalog.items;
  const sorted = useMemo(() => [...items.values()].sort((a, b) => a.tier - b.tier || a.name.localeCompare(b.name)), [items]);
  const [selected, setSelected] = useState<number | null>(null), [hovered, setHovered] = useState<number | null>(null);
  const [nearbyResource, setNearbyResource] = useState<ChainItem | null>(null);
  const [mode, setMode] = useState<"catalog" | "chain">("catalog"), [search, setSearch] = useState(""), [planet, setPlanet] = useState("");
  const [basis, setBasis] = useState("average"), [average, setAverage] = useState<OverviewPrices | null>(null), [quotes, setQuotes] = useState<Record<string, Quote>>({});
  const [busy, setBusy] = useState(false), [progress, setProgress] = useState(""), [error, setError] = useState("");
  const generation = useRef(0), active = useRef<AbortController | null>(null);
  const target = selected && items.has(selected) ? selected : sorted.find(i => i.tier === 4)?.id ?? sorted.find(i => i.recipe)?.id ?? null;
  const focused = hovered ?? target;
  const related = useMemo(() => {
    if (planet) return planetProducts(items, planet);
    return focused ? new Set([...upstream(items, focused), ...downstream(items, focused)]) : new Set(items.keys());
  }, [items, focused, planet]);
  const single = useMemo(() => target ? upstream(items, target) : new Set<number>(), [items, target]);
  const graph = useMemo(() => chainLayout(items, single), [items, single]);
  const focus = target ? items.get(target) : null;
  const sourcePlanets = new Set([...single].flatMap(id => items.get(id)?.planets ?? []));
  async function loadPrices(selectedBasis = basis) {
    active.current?.abort(); const controller = new AbortController(); active.current = controller;
    const version = ++generation.current; setBusy(true); setError(""); setQuotes({}); setProgress("");
    try {
      if (selectedBasis === "average") {
        const result = await api<OverviewPrices>("/planetary-industry/overview-prices", { method: "POST", signal: controller.signal });
        if (version === generation.current) setAverage(result);
      } else {
        // Small sequential batches keep a single viewer from fanning out a full catalog at once.
        const ids = sorted.map(i => i.id);
        for (let index = 0; index < ids.length; index += 9) {
          const result = await api<{ hub: string; quotes: Record<string, Quote> }>("/planetary-industry/chain-prices", { method: "POST", signal: controller.signal, body: JSON.stringify({ hub: selectedBasis, type_ids: ids.slice(index, index + 9) }) });
          if (version !== generation.current) return;
          setQuotes(old => ({ ...old, ...result.quotes })); setProgress(`${Math.min(index + 9, ids.length)} / ${ids.length} items`);
        }
      }
    } catch (reason) { if (!controller.signal.aborted && version === generation.current) setError(reason instanceof Error ? reason.message : "Prices unavailable"); }
    finally { if (version === generation.current) setBusy(false); }
  }
  function cancel() { active.current?.abort(); generation.current++; setBusy(false); setProgress("Stopped. Loaded quotes remain visible."); }
  useEffect(() => { void loadPrices("average"); return () => { active.current?.abort(); generation.current++; }; }, []);
  function select(id: number) { setSelected(id); setPlanet(""); const item = items.get(id); if (item?.tier === 0) setNearbyResource(item); }
  function price(item: ChainItem) {
    const quote = quotes[String(item.id)];
    const value = basis === "average" ? average?.prices[String(item.id)] : quote?.price;
    const expires = basis === "average" ? average?.expires_at : quote?.expires_at;
    const stale = !!value && (!expires || Date.parse(expires) <= Date.now());
    return <span className={`pi-chain-price ${stale ? "pi-chain-stale" : ""}`} title={basis === "average" ? `ESI universe average / ${average?.fetched_at ?? "not loaded"}` : `${basis} station sell minimum / ${quote?.fetched_at ?? "not loaded"} / ${quote?.status ?? "not loaded"}`}>{value != null && value > 0 ? `${money.format(value)} ISK${stale ? " (stale)" : ""}` : quote?.status === "no_orders" ? "No sell orders" : "Price unavailable"}</span>;
  }
  function node(item: ChainItem) {
    return <><img alt="" loading="lazy" src={`https://images.evetech.net/types/${item.id}/icon?size=64`} /><span className="pi-chain-node-copy"><strong>{item.name}</strong>{price(item)}{item.recipe && <small>{item.recipe.output.quantity} / {number.format(item.recipe.cycle_time / 60)} min cycle</small>}</span><span className="pi-chain-tier">P{item.tier}</span></>;
  }
  return <section className="pi-chain-page" aria-label="PI product chains">
    <header className="pi-chain-heading"><div><span className="pi-chain-eyebrow">SDE RECIPE EXPLORER</span><h3>From planet to product</h3><p>Trace the ingredients, follow the outputs, and compare item prices.</p></div><div className="pi-chain-modes"><button type="button" aria-pressed={mode === "catalog"} onClick={() => setMode("catalog")}>All product chains</button><button type="button" aria-pressed={mode === "chain"} onClick={() => setMode("chain")}>Single chain</button></div></header>
    {catalog.error && <p role="alert">{catalog.error}</p>}
    {!sorted.length && !catalog.error && <p>No SDE PI schematics are available. Import the SDE schematic catalog first.</p>}
    <div className="pi-chain-controls"><label>Selected material or product<select aria-label="Selected material or product" value={target ?? ""} onChange={e => select(Number(e.target.value))}>{tiers.map((name, tier) => <optgroup label={`P${tier} — ${name}`} key={name}>{sorted.filter(i => i.tier === tier).map(i => <option key={i.id} value={i.id}>{i.name}</option>)}</optgroup>)}</select></label>
      <label>Price basis<select aria-label="PI price basis" value={basis} disabled={busy} onChange={e => { setBasis(e.target.value); setQuotes({}); setProgress(""); }}><option value="average">ESI universe average</option>{["jita", "amarr", "hek", "dodixie", "rens"].map(h => <option key={h} value={h}>{h[0].toUpperCase() + h.slice(1)} station sell minimum</option>)}</select></label>
      <button type="button" disabled={busy || !sorted.length} onClick={() => void loadPrices()}><RefreshCw size={15} />{busy ? `Loading ${progress}` : "Load / refresh item prices"}</button>{busy && <button type="button" onClick={cancel}><X size={15} />Stop</button>}
      {mode === "catalog" && <label>Find a commodity<input value={search} onChange={e => setSearch(e.target.value)} placeholder="Name…" /></label>}
    </div>
    <p className="pi-chain-help">Select, hover or keyboard-focus a commodity to highlight its chain. Click a P0 resource to find nearby planets for your selected character. Dashed links run from ingredient to product. Quantities are per SDE recipe cycle. Universe averages use one shared ESI feed; station minima load on request in bounded batches and reuse cached books. Quotes exclude taxes, transport and order depth.</p>
    {basis === "average" && average && <p className="pi-chain-help">{average.basis}. {average.fetched_at ? `Fetched ${new Date(average.fetched_at).toLocaleString()}.` : "No price snapshot available."} {average.notice}</p>}
    {error && <p role="alert">{error}</p>}{!busy && progress && <p role="status">{progress}</p>}
    <div className="pi-chain-planets" aria-label="Source planet types">{Object.entries(planetTypes).map(([name, id]) => <button type="button" key={name} aria-pressed={planet === name} className={sourcePlanets.has(name) ? "pi-chain-source" : ""} onClick={() => setPlanet(planet === name ? "" : name)}><img alt="" src={`https://images.evetech.net/types/${id}/icon?size=32`} />{name}</button>)}</div>
    {planet && <p className="pi-chain-help">Highlighting resources available on {planet} planets and products whose complete raw-resource chain can be sourced from that planet type. This does not guarantee that one colony can build the chain.</p>}
    {focus && <aside className="pi-chain-recipe" aria-label="Selected SDE recipe"><img alt="" src={`https://images.evetech.net/types/${focus.id}/icon?size=64`} /><div><strong>{focus.name} / P{focus.tier}</strong>{focus.recipe ? <p>{focus.recipe.inputs.map(i => `${number.format(i.quantity)} × ${i.name}`).join(" + ")} → {focus.recipe.output.quantity} × {focus.name}. Cycle: {number.format(focus.recipe.cycle_time / 60)} minutes.</p> : <p>Raw resource available on {focus.planets.join(", ")} planets.</p>}{price(focus)}{focus.tier === 0 && <button type="button" onClick={() => setNearbyResource(focus)}>Find nearby planets</button>}</div></aside>}
    {mode === "catalog" ? <div className="pi-chain-catalog" role="region" aria-label="P0 through P4 product catalog" tabIndex={0}>{tiers.map((name, tier) => <section className="pi-chain-lane" key={name}><header><span>P{tier}</span><h4>{name}</h4></header>{sorted.filter(i => i.tier === tier && i.name.toLowerCase().includes(search.toLowerCase())).map(i => <button type="button" key={i.id} className={`pi-chain-card ${related.has(i.id) ? "pi-chain-related" : "pi-chain-unrelated"} ${target === i.id ? "pi-chain-selected" : ""}`} aria-pressed={target === i.id} onClick={() => select(i.id)} onMouseEnter={() => setHovered(i.id)} onMouseLeave={() => setHovered(null)} onFocus={() => setHovered(i.id)} onBlur={() => setHovered(null)}>{node(i)}</button>)}</section>)}</div>
      : <div className="pi-chain-graph-scroll" role="region" aria-label="Horizontal single product chain" tabIndex={0}><div className="pi-chain-graph" style={{ width: graph.width, height: graph.height }}>
        <svg width={graph.width} height={graph.height} aria-hidden="true"><defs><marker id="pi-chain-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" /></marker></defs>{graph.edges.map(e => <path key={`${e.from}-${e.to}`} d={e.path} markerEnd="url(#pi-chain-arrow)" className={related.has(e.from) && related.has(e.to) ? "pi-chain-edge-highlight" : ""}><title>{items.get(e.from)?.name}: {e.quantity} units per {items.get(e.to)?.name} recipe cycle</title></path>)}</svg>
        {tiers.map((name, tier) => <h4 className="pi-chain-graph-label" key={name} style={{ left: tier * 294 + 18 }}>P{tier} / {name}</h4>)}
        {graph.nodes.map(n => <button type="button" key={n.item.id} style={{ left: n.x, top: n.y }} className={`pi-chain-graph-node ${related.has(n.item.id) ? "pi-chain-related" : ""} ${target === n.item.id ? "pi-chain-selected" : ""}`} onClick={() => select(n.item.id)} onMouseEnter={() => setHovered(n.item.id)} onMouseLeave={() => setHovered(null)} onFocus={() => setHovered(n.item.id)} onBlur={() => setHovered(null)}>{node(n.item)}</button>)}
      </div></div>}
    {nearbyResource && <PiNearbyPlanets resource={nearbyResource} api={api} onClose={() => setNearbyResource(null)} />}
  </section>;
}
