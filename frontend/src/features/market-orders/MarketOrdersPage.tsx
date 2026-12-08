import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShoppingCart, ChevronDown, ChevronUp } from "lucide-react";
import { LayoutRegion } from "../appearance/LayoutRegion";
import "./market-orders.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Neighbor = { order_id: number; price: number; volume_remain: number; own_character: string | null };
type Order = {
  order_id: number; character_id: number; character_name: string; type_id: number; item_name: string;
  location_id: number; location_name: string; price: number; volume_remain: number;
  status: string; price_source: string; lowest_competing_price: number | null;
  cheaper_count: number; tied_count: number; cheaper: Neighbor[]; higher: Neighbor[]; tied: Neighbor[];
  feed_fetched_at: string | null; feed_expires_at: string | null; book_fetched_at: string | null;
  book_expires_at: string | null; book_stale: boolean; book_warning: string | null;
};
type Pilot = { character_id: number; name: string; sell_count: number; warning: string | null; stale: boolean; fetched_at: string | null; expires_at: string | null };
type Snapshot = { characters: Pilot[]; orders: Order[]; refreshing: boolean; message: string | null; completed_at: string | null };
const isk = (n: number | null) => n == null ? "Unknown" : `${n.toLocaleString(undefined, { maximumFractionDigits: 2 })} ISK`;
const stamp = (s: string | null) => s ? new Date(s).toLocaleString() : "Not fetched";
const statusLabel: Record<string, string> = { undercut: "Undercut", tied: "Tied lowest", best: "Best price", unknown: "Needs fresh data" };

export function MarketOrdersPage({ api }: { api: Api }) {
  const [data, setData] = useState<Snapshot | null>(null), [error, setError] = useState("");
  const [pilot, setPilot] = useState(""), [location, setLocation] = useState(""), [search, setSearch] = useState("");
  const [ignoreOwn, setIgnoreOwn] = useState(true), [onlyUndercut, setOnlyUndercut] = useState(false);
  const [auto, setAuto] = useState(true), [busy, setBusy] = useState(false), [expanded, setExpanded] = useState<number | null>(null);
  const load = useCallback(async () => {
    try { setData(await api<Snapshot>(`/market-orders?ignore_own=${ignoreOwn}`)); setError(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not load market orders"); }
  }, [api, ignoreOwn]);
  const refresh = useCallback(async () => {
    setBusy(true);
    try { await api("/market-orders/refresh", { method: "POST" }); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not refresh market orders"); }
    finally { setBusy(false); }
  }, [api, load]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (!auto) return;
    void refresh();
    const timer = window.setInterval(() => { if (!document.hidden) void refresh(); }, 300_000);
    return () => clearInterval(timer);
  }, [auto, refresh]);
  useEffect(() => {
    if (!data?.refreshing) return;
    const timer = window.setInterval(() => { void load(); }, 2500);
    return () => clearInterval(timer);
  }, [data?.refreshing, load]);
  const all = data?.orders ?? [];
  const visible = all.filter(o => (!pilot || String(o.character_id) === pilot) && (!location || String(o.location_id) === location)
    && (!onlyUndercut || o.status === "undercut") && `${o.item_name} ${o.character_name} ${o.location_name}`.toLowerCase().includes(search.toLowerCase()));
  const locations = [...new Map(all.map(o => [String(o.location_id), o.location_name])).entries()].sort((a, b) => a[1].localeCompare(b[1]));
  const active = busy || data?.refreshing;
  function neighbors(order: Order) {
    const row = (n: Neighbor, label: string) => <tr key={`${label}-${n.order_id}`}><td>{label}</td><td>{isk(n.price)}</td><td>{n.volume_remain.toLocaleString()}</td><td>{n.own_character || "Other market order"}</td></tr>;
    return <div className="mo-detail">
      <div className="mo-detail-heading"><div><strong>Price neighborhood · {order.item_name}</strong><p>{order.location_name} · Sell orders at this exact location</p></div><div>Lowest competing sell<strong>{isk(order.lowest_competing_price)}</strong></div></div>
      <p>{order.cheaper_count} cheaper · {order.tied_count} at your price. Showing up to five nearest prices on each side; ties are listed separately.</p>
      {order.book_warning && <p className="mo-warning">{order.book_warning}</p>}
      {order.book_stale ? <p>Refresh to collect a complete market book before comparing prices.</p> : <div className="mo-table-wrap"><table><thead><tr><th>Position</th><th>Unit price</th><th>Remaining</th><th>Owner</th></tr></thead><tbody>
        {[...order.cheaper].reverse().map(n => row(n, "Cheaper"))}
        <tr className="mo-own"><td>Your order</td><td>{isk(order.price)}</td><td>{order.volume_remain.toLocaleString()}</td><td>{order.character_name}</td></tr>
        {order.tied.map(n => row(n, "Same price"))}{order.higher.map(n => row(n, "Higher"))}
      </tbody></table></div>}
      <div className="mo-times"><span>Character feed: {stamp(order.feed_fetched_at)}<br/>Due: {stamp(order.feed_expires_at)}</span><span>Market book: {stamp(order.book_fetched_at)}<br/>Due: {stamp(order.book_expires_at)}</span></div>
      <small>Current price source: {order.price_source}. ESI does not reveal other sellers. An absent order is not proof of a sale.</small>
    </div>;
  }
  return <LayoutRegion region="market-orders" className="mo-page stacked">
    <section className="panel mo-intro" data-layout-id="controls" data-layout-label="Market order controls">
      <div className="mo-heading"><div><h2><ShoppingCart size={23}/> Market Orders</h2><p>Your sell orders, across your characters. Find the prices worth checking in EVE.</p></div><button disabled={!!active} onClick={() => void refresh()}><RefreshCw size={16}/>{active ? "Checking snapshots…" : "Refresh due data"}</button></div>
      <div className="mo-metrics"><article><span>Open sell orders</span><strong>{all.length.toLocaleString()}</strong></article><article><span>Remaining order value</span><strong>{isk(all.reduce((s, o) => s + o.price * o.volume_remain, 0))}</strong></article><article><span>Undercut</span><strong>{all.filter(o => o.status === "undercut").length}</strong></article><article><span>Characters selling</span><strong>{new Set(all.map(o => o.character_id)).size}</strong></article></div>
      <div className="mo-filters"><label>Character<select aria-label="Character" value={pilot} onChange={e => setPilot(e.target.value)}><option value="">All My Characters</option>{data?.characters.map(c => <option key={c.character_id} value={c.character_id}>{c.name} ({c.sell_count})</option>)}</select></label><label>Location<select aria-label="Location" value={location} onChange={e => setLocation(e.target.value)}><option value="">All locations</option>{locations.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label><label>Search<input value={search} onChange={e => setSearch(e.target.value)} placeholder="Item, character or station"/></label></div>
      <div className="mo-options"><label><input type="checkbox" checked={ignoreOwn} onChange={e => setIgnoreOwn(e.target.checked)}/>Ignore my alts as competitors</label><label><input type="checkbox" checked={onlyUndercut} onChange={e => setOnlyUndercut(e.target.checked)}/>Undercut only</label><label><input type="checkbox" checked={auto} onChange={e => setAuto(e.target.checked)}/>Auto-check while this page is open</label></div>
      <p className="mo-explainer">Personal sell orders only. Counts and values reflect saved feeds; check character status for freshness. Character feeds are usually cached for 20 minutes; market books for 5. Refresh reuses valid snapshots. Prices are changed in EVE.</p>
      {error && <p role="alert" className="mo-warning">{error}</p>}<p role="status">{active ? "Refreshing due feeds and shared market books. You can keep using EQM." : data?.message || "Refresh to collect your authorized characters’ orders."}</p>
    </section>
    <section className="panel" data-layout-id="orders" data-layout-label="Sell orders"><div className="mo-heading"><h3>Sell orders</h3><span>{visible.length} shown</span></div>
      {!data ? <p>Loading saved orders…</p> : !visible.length ? <p>No sell orders match. Refresh due data or check character access below.</p> : <div className="mo-orders">{visible.map(o => <article key={`${o.character_id}-${o.order_id}`} className="mo-order"><div className="mo-order-main"><div><strong>{o.item_name}</strong><small>{o.character_name} · {o.location_name}</small></div><div><strong>{isk(o.price)}</strong><small>{o.volume_remain.toLocaleString()} remaining</small></div><span className={`mo-status ${o.status}`}>{statusLabel[o.status] || o.status}</span><button aria-expanded={expanded === o.order_id} aria-label={`Compare ${o.item_name} for ${o.character_name}`} onClick={() => setExpanded(expanded === o.order_id ? null : o.order_id)}>{expanded === o.order_id ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}Compare</button></div>{expanded === o.order_id && neighbors(o)}</article>)}</div>}
    </section>
    <section className="panel" data-layout-id="characters" data-layout-label="Character feed status"><h3>Character feed status</h3><div className="mo-pilots">{data?.characters.map(c => <article key={c.character_id}><strong>{c.name}</strong><span>{c.sell_count} sell orders · {c.warning || (c.stale ? "Refresh due" : "Feed current")}</span><small>{stamp(c.fetched_at)}</small></article>)}</div><p className="mo-explainer">Only your currently linked, authorized characters are visible. Reconnect missing scopes in ESI Sync. Corporation orders are excluded. Structure markets require the structure-markets scope and in-game access.</p></section>
  </LayoutRegion>;
}
