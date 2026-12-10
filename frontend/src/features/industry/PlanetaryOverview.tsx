import { useMemo, useState, type ReactNode } from "react";
import { ChevronDown, Coins, Factory, Globe2, RefreshCw, Timer, Warehouse } from "lucide-react";
import type { PlanetaryColony, PlanetaryIndustryPayload } from "../../types/planetaryIndustry";
import { groupOverview, inputRunway, netFlows, valueFlows, type OverviewColony, type OverviewPrices } from "./planetaryOverviewModel";
import "./planetaryOverview.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
const num = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const isk = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 2 });
const count = (value: number) => num.format(value);
function remaining(expiry: string | null, asOf: string) {
  if (!expiry) return "Expiry unknown";
  const hours = (Date.parse(expiry) - Date.parse(asOf)) / 3_600_000;
  if (!Number.isFinite(hours)) return "Expiry unknown";
  if (hours <= 0) return "Expired";
  return hours >= 24 ? `${Math.floor(hours / 24)}d ${Math.ceil(hours % 24)}h left` : `${count(hours)}h left`;
}
function Item({ id, name }: { id: number | null; name: string }) {
  return <span className="pi-overview-item">{id && <img loading="lazy" src={`https://images.evetech.net/types/${id}/icon?size=32`} alt="" onError={e => { e.currentTarget.style.visibility = "hidden"; }} />}<span>{name}</span></span>;
}
function Value({ colonies, prices, mode }: { colonies: OverviewColony[]; prices: OverviewPrices | null; mode: "monthly" | "stock" }) {
  const result = valueFlows(netFlows(colonies), prices, mode);
  return <span title={result.missing ? `${result.missing} commodities have no average price; a complete total is unavailable.` : "Gross universe-average estimate; excludes input purchases, taxes and hauling."}>
    {result.value == null ? "—" : `${isk.format(result.value)} ISK`}
    {prices && result.missing > 0 && <small>{result.missing} unpriced</small>}
  </span>;
}
function Stats({ colonies, prices }: { colonies: OverviewColony[]; prices: OverviewPrices | null }) {
  return <div className="pi-overview-stats">
    <span><Globe2 size={15} />Planets <b>{colonies.length}</b></span>
    <span><Timer size={15} />ECUs <b>{colonies.reduce((n, c) => n + c.extractors.length, 0)}</b></span>
    <span><Factory size={15} />Factories <b>{colonies.reduce((n, c) => n + c.colony.summary.factories, 0)}</b></span>
    <span>Need attention <b>{colonies.filter(c => c.alerts > 0).length}</b></span>
    <span><Coins size={15} />Potential / 30d <b><Value colonies={colonies} prices={prices} mode="monthly" /></b></span>
    <span><Warehouse size={15} />Stock value <b><Value colonies={colonies} prices={prices} mode="stock" /></b></span>
  </div>;
}

export function PlanetaryOverview({ data, colonies, api, formatDateTime, renderDetails }: {
  data: PlanetaryIndustryPayload; colonies: PlanetaryColony[]; api: Api;
  formatDateTime: (value?: string | null) => string;
  renderDetails: (colony: PlanetaryColony, close: () => void) => ReactNode;
}) {
  const groups = useMemo(() => groupOverview(data, colonies), [data, colonies]);
  const all = groups.flatMap(g => g.characters.flatMap(c => c.colonies));
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [compact, setCompact] = useState(false);
  const [alertsOnly, setAlertsOnly] = useState(false);
  const [absolute, setAbsolute] = useState(false);
  const [detail, setDetail] = useState<number | null>(null);
  const [prices, setPrices] = useState<OverviewPrices | null>(null);
  const [priceBusy, setPriceBusy] = useState(false);
  const [priceError, setPriceError] = useState("");
  function toggle(key: string) { setCollapsed(old => { const next = new Set(old); if (next.has(key)) next.delete(key); else next.add(key); return next; }); }
  async function loadPrices() {
    setPriceBusy(true); setPriceError("");
    try { setPrices(await api<OverviewPrices>("/planetary-industry/overview-prices", { method: "POST" })); }
    catch (error) { setPriceError(error instanceof Error ? error.message : "Price estimates are unavailable"); }
    finally { setPriceBusy(false); }
  }
  const pricesStale = prices && (prices.status !== "fresh" || !prices.expires_at || Date.parse(prices.expires_at) <= Date.parse(data.as_of));
  return <section className={`pi-overview ${compact ? "pi-overview-compact" : ""}`} aria-label="PI colony overview">
    <header className="pi-overview-top"><div><span className="pi-overview-eyebrow">COLONY OPERATIONS</span><h3>Your planetary network</h3><p>Accounts, pilots and production at a glance.</p></div>
      <button type="button" disabled={priceBusy} onClick={() => void loadPrices()}><RefreshCw size={15} />{priceBusy ? "Loading prices…" : prices ? "Reload price estimates" : "Load price estimates"}</button>
    </header>
    <Stats colonies={all} prices={prices} />
    <details className="pi-overview-method"><summary>How to read these figures</summary><p>Factory rates are configured capacity with continuous inputs, not achieved output. Extraction uses the installed program average while active. Inputs needed and surplus are local supply minus demand; hauling and valid routes are still required. Input runway pools this colony’s projected stock and is an estimate, not a guaranteed factory timer.</p><p>Potential / 30d values the positive net output across the whole displayed network, so intermediates consumed on another displayed planet are not counted twice. It assumes extractor resets and continuous factory operation for 30 days. It is gross output value, before purchased inputs, taxes and hauling. Stock value includes projected commodity contents; storage fill covers storage, launchpads and command centers only. Account groups are EQM accounts, not EVE subscriptions.</p></details>
    <div className="pi-overview-toolbar">
      <button type="button" onClick={() => setCollapsed(new Set())}>Expand all</button>
      <button type="button" onClick={() => setCollapsed(new Set(groups.flatMap(g => [g.key, ...g.characters.map(c => `pilot-${c.id}`)])))}>Collapse all</button>
      <label><input type="checkbox" checked={compact} onChange={e => setCompact(e.target.checked)} />Compact</label>
      <label><input type="checkbox" checked={alertsOnly} onChange={e => setAlertsOnly(e.target.checked)} />Needs attention only</label>
      <label><input type="checkbox" checked={absolute} onChange={e => setAbsolute(e.target.checked)} />Extractor end dates</label>
    </div>
    <p className="pi-overview-footnote">Totals follow the character, system and planet-type filters above. Attention mode only hides healthy rows; totals still cover all matching colonies.</p>
    {prices && <p className={`pi-overview-price-note ${pricesStale ? "pi-overview-warning" : ""}`}>{pricesStale ? "Stale or unavailable prices. " : ""}{prices.basis}. {prices.fetched_at ? `Fetched ${formatDateTime(prices.fetched_at)}.` : "No successful price snapshot."} {prices.busy ? "Another request is refreshing the shared feed." : ""} {prices.notice}</p>}
    {priceError && <p role="alert" className="pi-overview-warning">{priceError}</p>}
    {groups.map(group => {
      const groupColonies = group.characters.flatMap(c => c.colonies);
      return <section className="pi-overview-account" key={group.key}>
        <button type="button" className="pi-overview-account-toggle" aria-expanded={!collapsed.has(group.key)} onClick={() => toggle(group.key)}><span><small>EQM ACCOUNT</small><strong>{group.name}</strong></span><span>{group.characters.length} {group.characters.length === 1 ? "pilot" : "pilots"}</span><ChevronDown size={18} className={collapsed.has(group.key) ? "" : "rotated"} /></button>
        <Stats colonies={groupColonies} prices={prices} />
        {!collapsed.has(group.key) && group.characters.map(pilot => {
          const visible = pilot.colonies.filter(c => !alertsOnly || c.alerts > 0);
          return <section className="pi-overview-pilot" key={pilot.id}>
            <button type="button" className="pi-overview-pilot-toggle" aria-expanded={!collapsed.has(`pilot-${pilot.id}`)} onClick={() => toggle(`pilot-${pilot.id}`)}>
              {pilot.portrait ? <img src={pilot.portrait} alt="" /> : <span className="pi-overview-avatar"><Globe2 size={21} /></span>}<span><strong>{pilot.name}</strong><small>{pilot.colonies.length} colonies / {pilot.colonies.filter(c => c.alerts > 0).length} need attention</small></span><ChevronDown size={17} />
            </button>
            {!collapsed.has(`pilot-${pilot.id}`) && <><div className="pi-overview-table-wrap"><table className="pi-overview-table"><thead><tr><th scope="col">Planet</th><th scope="col">Extraction</th><th scope="col">Inputs needed / h</th><th scope="col">Production</th><th scope="col">Surplus / h</th><th scope="col">Storage</th><th scope="col">Inspect</th></tr></thead><tbody>
              {visible.map(row => <tr key={row.colony.id} className={row.alerts ? "pi-overview-row-alert" : ""}>
                <td data-label="Planet"><strong>{row.colony.planet_name}</strong><span className={`pi-planet-tag pi-planet-${row.colony.planet_type?.toLowerCase()}`}>{row.colony.planet_type ?? "Unknown type"}</span><small>CC {row.colony.upgrade_level} / {row.colony.num_pins} pins</small><small>{row.colony.radius_km != null ? `Radius ${count(row.colony.radius_km)} km` : "Radius unknown"}</small><small>{row.colony.diameter_km!=null?`Diameter ${count(row.colony.diameter_km)} km`:"Diameter unknown"}</small>{row.colony.reported_size&&<small>Reported {count(row.colony.reported_size.value)} km ({row.colony.reported_size.basis})</small>}<small>ESI {formatDateTime(row.colony.projection.checkpoint_at)}</small></td>
                <td data-label="Extraction">{!row.extractors.length && <span className="pi-overview-muted">No extractors</span>}{row.extractors.map(e => <div key={e.pinId} className="pi-overview-flow"><Item id={e.typeId} name={e.name} /><b>{e.hourly == null ? "Rate unknown" : `${count(e.hourly)} / h`}</b><small className={e.status === "expired" ? "pi-overview-warning" : ""}>{e.heads} heads / {absolute ? formatDateTime(e.expiry) : remaining(e.expiry, data.as_of)}</small></div>)}</td>
                <td data-label="Inputs needed / h">{row.flows.filter(f => f.demand - f.supply > 1e-8).map(f => <div className="pi-overview-flow" key={f.typeId}><Item id={f.typeId} name={f.name} /><b>{count(f.demand - f.supply)} / h</b><small className={inputRunway(f)! < 24 ? "pi-overview-warning" : ""}>{count(inputRunway(f)!)}h estimated stock</small></div>)}{!row.flows.some(f => f.demand - f.supply > 1e-8) && <span className="pi-overview-muted">No net input deficit</span>}</td>
                <td data-label="Production">{row.production.map(p => <div className="pi-overview-flow" key={p.output.type_id}><Item id={p.output.type_id} name={p.output.name} />{!compact && <small>{p.inputs.map(i => i.name).join(" + ")} →</small>}<b>{count(p.hourly)} / h configured</b><small>{p.running}/{p.pinIds.length} processors running</small></div>)}{!row.production.length && <span className="pi-overview-muted">No configured recipes</span>}</td>
                <td data-label="Surplus / h">{row.flows.filter(f => f.supply - f.demand > 1e-8).map(f => <div className="pi-overview-flow" key={f.typeId}><Item id={f.typeId} name={f.name} /><b className="pi-overview-positive">{count(f.supply - f.demand)} / h</b></div>)}{!row.flows.some(f => f.supply - f.demand > 1e-8) && <span className="pi-overview-muted">No configured surplus</span>}<small>Potential / 30d: <Value colonies={[row]} prices={prices} mode="monthly" /></small></td>
                <td data-label="Storage">{row.storagePercent == null ? <span className="pi-overview-muted">Capacity unknown</span> : <><b>{count(row.storagePercent)}%</b><meter min={0} max={100} value={Math.min(100, row.storagePercent)} aria-label={`${row.colony.planet_name} storage fill`} /><small>{count(row.stored)} / {count(row.capacity!)} m³</small></>}<small>Projected storage fill</small>{row.colony.projection.warning && <span className="pi-overview-warning">Projection needs review</span>}</td>
                <td data-label="Inspect"><button type="button" aria-expanded={detail === row.colony.id} aria-label={`Inspect ${row.colony.planet_name}`} onClick={() => setDetail(detail === row.colony.id ? null : row.colony.id)}>Buildings</button><small className={row.alerts ? "pi-overview-warning" : "pi-overview-positive"}>{row.alerts ? "Needs attention" : "No reported alerts"}</small></td>
              </tr>)}
            </tbody></table></div>{!visible.length && <p className="pi-overview-empty">No colonies need attention for this pilot.</p>}
            {visible.filter(c => detail === c.colony.id).map(c => <div className="pi-overview-detail" key={c.colony.id}>{renderDetails(c.colony, () => setDetail(null))}</div>)}
            </>}
          </section>;
        })}
      </section>;
    })}
    {!groups.length && <p className="pi-overview-empty">No colonies match these filters. Sync your linked characters or broaden the selection.</p>}
  </section>;
}
