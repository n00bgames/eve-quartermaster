import { useMemo, useState } from "react";
import { Calculator, Copy, Download, RefreshCw, X } from "lucide-react";
import { calculate, initialSettings, manifest, maxSources, volume } from "./buildPlanner";
import type { Material, Mode, Settings, Snapshot, Source } from "./buildPlanner";
import "./buildPlanner.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Match = { id: number; name: string; blueprint: string };
type Lines = { item: Material; quantity: number }[];
const fmt = (n: number) => n.toLocaleString("en-US");
const sourceName = (s: Source) => s.location + " · " + s.label;

function Manifest({ lines, title }: { lines: Lines; title: string }) {
  const [copied, setCopied] = useState("");
  const content = manifest(lines);
  const space = volume(lines);
  if (!lines.length) return <p>No purchases required for the included items.</p>;
  async function copy() {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(content);
    } catch {
      setCopied("manual");
    }
  }
  return <section className="bp-manifest">
    <div className="bp-bar">
      <strong>{title}</strong>
      <span>{lines.length} lines · {space == null ? "Unknown volume" : fmt(space) + " m³"}</span>
      <button type="button" onClick={copy}><Copy size={15}/>{copied === content ? "Copied" : "Copy list"}</button>
      <a href={"data:text/plain;charset=utf-8," + encodeURIComponent(content)} download="eqm-materials.txt"><Download size={15}/> Save TXT</a>
    </div>
    {copied === "manual" && <p>Clipboard unavailable. Select the list and copy it manually.</p>}
    <textarea aria-label={title} rows={Math.min(15, lines.length + 1)} readOnly onFocus={e => e.target.select()} value={content}/>
  </section>;
}

function meSelect(label: string, value: number, change: (value: number) => void) {
  return <select aria-label={label} value={value} onChange={e => change(Number(e.target.value))}>
    {Array.from({ length: 11 }, (_, i) => <option key={i} value={i}>{i}%</option>)}
  </select>;
}

type Update = (patch: Partial<Settings>) => void;

export function Storage({ data, settings, update }: { data: Snapshot; settings: Settings; update: Update }) {
  const [filter, setFilter] = useState("");
  const { selected, destination } = settings;
  const stations = data.sources.filter(s => s.station === s.key);
  const choices = data.sources.filter(s => !selected.includes(s.key) &&
    sourceName(s).toLowerCase().includes(filter.trim().toLowerCase()));
  function select(keys: string[]) {
    update({ selected: keys, destination: selected.length || destination ? destination : data.sources.find(s => s.key === keys[0])?.station || "" });
  }
  if (!data.allowed) return <p>Assets access is required for inventory. Showing requirements without stock.</p>;
  if (!stations.length) return <p>No matching packaged materials in visible station storage.</p>;
  return <div className="bp-storage">
    <div className="bp-bar">
      <strong>Stock sources · {selected.length}/{maxSources}</strong>
      <label>Build station<select value={destination} onChange={e => update({ destination: e.target.value })}>
        <option value="">Elsewhere · haul all</option>
        {stations.map(s => <option key={s.key} value={s.key}>{s.location}</option>)}
      </select></label>
    </div>
    <p>Stations include all visible hangars. Hangars include their containers. Overlapping stock counts once, local first, then in selection order.</p>
    <div className="bp-filter">
      <input type="search" aria-label="Filter storage" placeholder="Station, owner, division or item ID" value={filter} onChange={e => setFilter(e.target.value)} />
      <select aria-label="Add inventory source" value="" disabled={selected.length >= maxSources || !choices.length}
        onChange={e => { select([...selected, e.target.value]); setFilter(""); }}>
        <option disabled value="">{selected.length >= maxSources ? "Five sources selected" : choices.length ? "+ Station, hangar or container" : "No matching sources"}</option>
        {choices.map(s => <option key={s.key} value={s.key}>{sourceName(s)}</option>)}
      </select>
    </div>
    {selected.map((key, i) => {
      const source = data.sources.find(s => s.key === key)!;
      return <div className="bp-source" key={key}>
        <span>{i + 1}. {sourceName(source)}</span>
        <button type="button" aria-label={"Remove " + sourceName(source)} onClick={() => update({ selected: selected.filter(k => k !== key) })}><X size={15}/></button>
      </div>;
    })}
  </div>;
}

export function durationText(seconds:number|null){
  if(seconds==null)return "Time unknown";
  const hours=Math.floor(seconds/3600), minutes=Math.floor(seconds%3600/60);
  return [hours?hours+"h":"",minutes?minutes+"m":"",seconds%60?seconds%60+"s":""].filter(Boolean).join(" ") || "0s";
}

export function Results({ data, settings, update, onMarket, onRecipe }: { data: Snapshot; settings: Settings; update: Update; onMarket?:(text:string)=>void; onRecipe?:(item:Material)=>void }) {
  const [tab, setTab] = useState("Materials");
  const result = useMemo(() => {
    try { return calculate(data, settings); }
    catch (error) { return String(error); }
  }, [data, settings]);
  if (typeof result === "string") return <div className="mini-alert">{result}</div>;
  const { rows, jobs, buy, pickups } = result;
  const missing=jobs.flatMap(j=>j.lots.filter(l=>l.missing).map(l=>fmt(l.runs)+" × "+j.item.name));
  const excluded = rows.filter(r => r.mode === "exclude");
  const haul = volume(pickups.filter(p => !p.local).flatMap(p => p.lines));
  return <>
    <div className="bp-totals">
      <div>Output<strong>{fmt(jobs[jobs.length - 1].built)} × {result.product.name}</strong></div>
      <div>Component runs<strong>{fmt(jobs.slice(0, -1).reduce((sum, j) => sum + j.runs, 0))}</strong></div>
      <div>To haul<strong>{haul == null ? "Unknown" : fmt(haul) + " m³"}</strong></div>
      <div>Multibuy<strong>{buy.length} lines</strong></div>
    </div>
    {settings.copies && <p>Sequential job time · {durationText(jobs.some(j=>j.duration==null)?null:jobs.reduce((n,j)=>n+j.duration!,0))}. Before skills, facility bonuses or parallel jobs.</p>}
    {!!missing.length && <p className="bp-warning" role="alert">BPC runs needed · {missing.join(", ")}. Uncovered runs use ME 0 / TE 0 for estimates only.</p>}
    {excluded.length > 0 && <p className="bp-warning">Excluded from build and multibuy · {excluded.map(r => fmt(r.quantity) + " × " + r.item.name).join(", ")}</p>}
    <div className="bp-bar">
      {["Materials", "Build order", "Pickups", "Multibuy"].map(name =>
        <button type="button" key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>)}
    </div>
    {tab === "Materials" && <>
      <p>Use stock first, then build or buy the balance. Exclude skips the entire item. Left includes excess production.</p>
      <div className="table-wrap"><table>
        <thead><tr>{["Material", "Action", "ME", "Need", "Stock", "Use", "Build", "Buy", "Left"].map(h => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map(({ item, mode, me, quantity, available, used, built, purchase, left }) => <tr key={item.id}>
          <td>{onRecipe?<button type="button" title={item.recipe?"Configure blueprint":"Enter missing recipe"} onClick={()=>onRecipe(item)}>{item.name} {item.recipe?"↗":"+ recipe"}</button>:item.name}</td>
          <td><select aria-label={item.name + " action"} value={mode}
            onChange={e => update({ modes: { ...settings.modes, [item.id]: e.target.value as Mode } })}>
            {item.recipe && <option value="build">Build</option>}<option value="buy">Buy</option><option value="exclude">Exclude</option>
          </select></td>
          <td>{mode === "build" && (settings.copies?.[item.id]?.length ? "Per copy" : meSelect(item.name + " ME", me, v => update({ efficiencies: { ...settings.efficiencies, [item.id]: v } })))}</td>
          {[quantity, available, used, built, purchase, left].map((n, i) => <td key={i} className={i === 4 && n ? "bp-warning" : ""}>{n ? fmt(n) : "–"}</td>)}
        </tr>)}</tbody>
      </table></div>
    </>}
    {tab === "Build order" && jobs.map(({ item, runs, me, te, lots, duration, inputs, built }, i) => <details key={item.id}>
      <summary>{i + 1}. {item.recipe!.blueprint} · {fmt(runs)} runs · {settings.copies?.[item.id]?.length ? "Per copy" : "ME "+me+"%"+(settings.copies?" / TE "+te+"%":"")} · {fmt(built)} out {settings.copies&&" · "+durationText(duration)}</summary>
      {!!settings.copies?.[item.id]?.length && lots.map(l=><p key={l.label}>{l.label} · {fmt(l.runs)} runs · ME {l.me}% / TE {l.te}% · {durationText(l.duration)}</p>)}
      <ul>{inputs.map(l => <li key={l.item.id}>{fmt(l.quantity)} × {l.item.name}</li>)}</ul>
    </details>)}
    {tab === "Pickups" && (!pickups.length ? <p>No stock allocated. Add a source with required materials.</p> :
      pickups.map(p => <Manifest key={p.source.key} lines={p.lines} title={(p.local ? "Local · " : "Haul · ") + sourceName(p.source)}/>))}
    {tab === "Multibuy" && <Manifest title="EVE multibuy" lines={buy}/>}
    {tab === "Multibuy" && !!buy.length && onMarket && <button type="button" onClick={()=>onMarket(manifest(buy))}>Open in Market</button>}
  </>;
}

export function BuildPlanner({ api }: { api: Api }) {
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<Match[]>([]);
  const [loaded, setLoaded] = useState<{ id: number; data: Snapshot }>();
  const [settings, setSettings] = useState(initialSettings);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const update: Update = patch => setSettings(current => ({ ...current, ...patch }));

  async function load(id?: number) {
    setBusy(true);
    setMessage("");
    try {
      if (!id) {
        const results = await api<Match[]>("/manufacturing/planner/products?q=" + encodeURIComponent(query.trim()));
        setMatches(results);
        if (!results.length) setMessage("No matching manufacturing blueprint. Check the name and local SDE.");
        if (results.length !== 1) return;
        id = results[0].id;
      }
      const data = await api<Snapshot>("/manufacturing/planner/" + id);
      const keys = new Set(data.sources.map(s => s.key));
      setSettings(current => ({
        ...(loaded && loaded.id === id && loaded.data.root === data.root ? current : initialSettings),
        selected: current.selected.filter(key => keys.has(key)),
        destination: keys.has(current.destination) ? current.destination : "",
      }));
      if (settings.selected.some(key => !keys.has(key))) setMessage("Sources without visible matching materials were removed.");
      setLoaded({ id, data });
      setMatches([]);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not load the planner.");
      if (id) setLoaded(undefined);
    } finally {
      setBusy(false);
    }
  }

  return <details className="bp-planner">
    <summary><Calculator size={18}/> Blueprint calculator <span>Plan a build and copy an EVE multibuy</span></summary>
    <form className="bp-bar" onSubmit={e => { e.preventDefault(); void load(); }}>
      <label>Product or blueprint<input type="search" maxLength={100} value={query} placeholder="e.g. Nidhoggur"
        onChange={e => { setQuery(e.target.value); setMatches([]); }}/></label>
      <button type="submit" disabled={busy || query.trim().length < 2}>{busy ? "Loading…" : "Search SDE"}</button>
      {loaded && <button type="button" disabled={busy} onClick={() => void load(loaded.id)}><RefreshCw size={15}/> Refresh stock</button>}
    </form>
    {message && <div className="notice inline" role="status">{message}</div>}
    {matches.length > 1 && <div className="bp-bar">{matches.map(m => <button type="button" key={m.id} disabled={busy}
      onClick={() => void load(m.id)}>{m.blueprint}</button>)}</div>}
    {loaded && <fieldset disabled={busy}>
      <div className="bp-bar">
        <h4>{loaded.data.items.find(i => i.id === loaded.data.root)!.recipe!.blueprint}</h4>
        <label>Runs<input type="number" min="1" step="1" value={settings.runs || ""} onChange={e => update({ runs: Number(e.target.value) })}/></label>
        <label>Blueprint ME{meSelect("Blueprint ME", settings.rootME, rootME => update({ rootME }))}</label>
        <label>Default parts ME{meSelect("Default parts ME", settings.componentME, componentME => update({ componentME }))}</label>
        <label className="check"><input type="checkbox" checked={settings.deep} onChange={e => update({ deep: e.target.checked })}/>Build nested parts</label>
        <label className="check"><input type="checkbox" checked={settings.split} onChange={e => update({ split: e.target.checked })}/>Single-run part jobs</label>
        <button type="button" onClick={() => update({ efficiencies: {}, modes: {} })}>Clear overrides</button>
      </div>
      <p>Manufacturing only. Buy or supply reaction and PI inputs. No facility discounts. Check ME before ordering.</p>
      <Storage data={loaded.data} settings={settings} update={update}/>
      <Results data={loaded.data} settings={settings} update={update}/>
    </fieldset>}
  </details>;
}
