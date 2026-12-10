import { useEffect, useRef, useState } from "react";
import { MapPin, Navigation, RefreshCw, X } from "lucide-react";
import type { Density } from "./piResourceTypes";
import "./piNearbyPlanets.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Character = { character_id: number; name: string; can_locate: boolean; can_set_destination: boolean };
type Choices = { main_character_id: number | null; characters: Character[]; navigation_allowed: boolean };
type Planet = { planet_id: number; name: string; planet_type: string; type_id: number; system: string; security: number | null; jumps: number; density: Density | null; provider_stale: boolean };
type Nearby = { origin: { source: string; character_name: string | null; system: string; checked_at: string | null }; planets: Planet[]; total: number; limit: number; note: string };
const endpoint = "/planetary-industry/resources";
const errorText = (e: unknown) => e instanceof Error ? e.message : "Unable to load nearby planets.";

export function PiNearbyPlanets({ resource, api, onClose }: { resource: { id: number; name: string }; api: Api; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null), mounted = useRef(true), sendingRef = useRef(false);
  const [choices, setChoices] = useState<Choices | null>(null), [character, setCharacter] = useState("");
  const [jumps, setJumps] = useState("3"), [sort, setSort] = useState("density"), [manual, setManual] = useState(false), [center, setCenter] = useState("");
  const [result, setResult] = useState<{ key: string; data: Nearby } | null>(null), [error, setError] = useState(""), [choicesError, setChoicesError] = useState("");
  const [loading, setLoading] = useState(false), [retry, setRetry] = useState(0), [choicesRetry, setChoicesRetry] = useState(0);
  const [replace, setReplace] = useState(false), [sending, setSending] = useState<number | null>(null), [message, setMessage] = useState("");
  const selected = choices?.characters.find(c => String(c.character_id) === character);
  const queryKey = JSON.stringify([resource.id, character, manual, center.trim(), jumps, sort, retry]);
  const data = result?.key === queryKey ? result.data : null;
  useEffect(() => {
    mounted.current = true; const element = dialog.current; element?.showModal();
    return () => { mounted.current = false; element?.close(); };
  }, []);
  useEffect(() => {
    const controller = new AbortController(); setChoicesError("");
    void api<Choices>(endpoint + "/nearby-characters", { signal: controller.signal }).then(value => {
      if (controller.signal.aborted) return;
      setChoices(value);
      const initial = value.characters.find(c => c.character_id === value.main_character_id) ?? value.characters.find(c => c.can_locate) ?? value.characters[0];
      setCharacter(initial ? String(initial.character_id) : "");
    }).catch(e => { if (!controller.signal.aborted) setChoicesError(errorText(e)); });
    const mainChanged = () => setChoicesRetry(n => n + 1);
    window.addEventListener("eqm-main-character", mainChanged);
    return () => { controller.abort(); window.removeEventListener("eqm-main-character", mainChanged); };
  }, [api, choicesRetry]);
  useEffect(() => {
    const controller = new AbortController(); setError(""); setMessage(""); setLoading(false);
    if (!choices || (!manual && !selected?.can_locate) || (manual && !center.trim())) return () => controller.abort();
    setLoading(true);
    const timer = window.setTimeout(() => {
      void api<Nearby>(endpoint + "/nearby", { method: "POST", signal: controller.signal, body: JSON.stringify({ resource_type_id: resource.id, character_id: character ? Number(character) : null, center: manual ? center.trim() : "", jumps: Number(jumps), sort }) })
        .then(value => { if (!controller.signal.aborted) setResult({ key: queryKey, data: value }); })
        .catch(e => { if (!controller.signal.aborted) setError(errorText(e)); })
        .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, manual ? 400 : 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [api, queryKey, choices, selected?.can_locate]);
  async function destination(planet: Planet) {
    if (sendingRef.current || !selected?.can_set_destination || !data) return;
    sendingRef.current = true; setSending(planet.planet_id); setMessage("");
    const targetCharacter = selected.name;
    try {
      await api(endpoint + "/nearby-destination", { method: "POST", body: JSON.stringify({ character_id: selected.character_id, planet_id: planet.planet_id, clear_other_waypoints: replace }) });
      if (mounted.current) setMessage(`${planet.system} sent to ${targetCharacter}${replace ? " as the new destination" : " as an added waypoint"}.`);
    } catch (e) { if (mounted.current) setMessage(errorText(e)); }
    finally { sendingRef.current = false; if (mounted.current) setSending(null); }
  }
  return <dialog ref={dialog} className="pi-nearby-dialog" aria-labelledby="pi-nearby-title" onCancel={e => { e.preventDefault(); onClose(); }}>
    <header className="pi-nearby-header"><img alt="" src={`https://images.evetech.net/types/${resource.id}/icon?size=64`} /><div><span className="pi-nearby-eyebrow">P0 · PLANET FINDER</span><h3 id="pi-nearby-title">{resource.name} nearby</h3><p>Find a source. Send the system to your pilot.</p></div><button type="button" aria-label="Close nearby planets" onClick={onClose}><X size={20} /></button></header>
    <div className="pi-nearby-body">
      {choicesError && <p role="alert">{choicesError} <button type="button" onClick={() => setChoicesRetry(n => n + 1)}>Retry characters</button></p>}
      {!choices && !choicesError && <p role="status">Loading your linked characters…</p>}
      <div className="pi-nearby-controls">
        <label>Character<select aria-label="Planet finder character" value={character} disabled={!choices || sending !== null} onChange={e => setCharacter(e.target.value)}><option value="">Choose a character</option>{choices?.characters.map(c => <option key={c.character_id} value={c.character_id}>{c.name}{c.character_id === choices.main_character_id ? " · Main" : ""}</option>)}</select></label>
        <label>Gate range<select aria-label="Planet finder gate range" value={jumps} disabled={sending !== null} onChange={e => setJumps(e.target.value)}>{[0, 1, 3, 5, 10].map(n => <option key={n} value={n}>{n === 0 ? "This system" : `Within ${n} jumps`}</option>)}</select></label>
        <label>Sort planets<select aria-label="Planet finder sort" value={sort} disabled={sending !== null} onChange={e => setSort(e.target.value)}><option value="density">Richest surveyed first</option><option value="jumps">Nearest first</option></select></label>
      </div>
      <label className="pi-nearby-check"><input type="checkbox" checked={manual} disabled={sending !== null} onChange={e => setManual(e.target.checked)} />Use a starting system instead of the character location</label>
      {manual && <label className="pi-nearby-system">Starting system<input aria-label="Planet finder starting system" value={center} disabled={sending !== null} onChange={e => setCenter(e.target.value)} placeholder="Exact system name, e.g. Dudreda" /></label>}
      {choices && !manual && !selected?.can_locate && <p className="pi-nearby-notice">{!choices.characters.length ? "No characters are linked to your account." : !choices.navigation_allowed ? "Character location needs Navigation permission." : !selected ? "Choose a linked character." : "This character needs the EVE location scope (esi-location.read_location.v1). Re-link it through EVE SSO after enabling that scope."} You can also enter a starting system above.</p>}
      {data && <div className="pi-nearby-origin"><MapPin size={17} /><span>Searching around <strong>{data.origin.system}</strong>{data.origin.source === "character" ? ` · ${data.origin.character_name}` : " · Manual starting system"}{data.origin.checked_at && <small>Location checked {new Date(data.origin.checked_at).toLocaleTimeString()}; ESI may return a cached location.</small>}</span><button type="button" disabled={loading || sending !== null} onClick={() => setRetry(n => n + 1)} aria-label="Refresh nearby planets"><RefreshCw size={16} /></button></div>}
      {loading && <p role="status">Finding eligible planets…</p>}
      {error && <p role="alert">{error} <button type="button" onClick={() => setRetry(n => n + 1)}>Try again</button></p>}
      <div className="pi-nearby-destination"><label className="pi-nearby-check"><input type="checkbox" checked={replace} disabled={sending !== null} onChange={e => setReplace(e.target.checked)} />Replace existing waypoints</label><small>{selected?.can_set_destination ? `Destination buttons send to ${selected.name}. Otherwise, waypoints are appended.` : "Set destination needs a selected character, Navigation permission and esi-ui.write_waypoint.v1. Re-link through EVE SSO after enabling that scope."}</small></div>
      {message && <p role="status" className="pi-nearby-notice">{message}</p>}
      {data && <><p className="pi-nearby-count">{data.total === 0 ? "No eligible planets in this gate range." : `${Math.min(data.total, data.limit)}${data.total > data.limit ? ` of ${data.total}` : ""} eligible planets`}{data.total > data.limit && " · Narrow the gate range to see more."}</p>
        <ul className="pi-nearby-results">{data.planets.map(p => <li key={p.planet_id}>
          <img alt="" loading="lazy" src={`https://images.evetech.net/types/${p.type_id}/icon?size=64`} /><div className="pi-nearby-planet"><strong>{p.name}</strong><small>{p.planet_type} · {p.system} · Security {p.security == null ? "unknown" : p.security.toFixed(1)}</small><small>{p.jumps === 0 ? "Same system" : `${p.jumps} gate jump${p.jumps === 1 ? "" : "s"}`}</small></div>
          <div className={`pi-nearby-density ${p.density == null ? "pi-nearby-unknown" : ""}`}><strong>{p.density == null ? "Unsurveyed" : `${p.density.value}%`}</strong><small>{p.density == null ? "Eligible planet type" : `${p.density.source} survey`}</small>{p.density && <small>{p.density.observed_on ? `Observed ${p.density.observed_on}` : "Observation date unknown"}{p.density.source === "community" && p.provider_stale ? " · Saved feed is stale" : ""}</small>}</div>
          <button type="button" disabled={!selected?.can_set_destination || sending !== null} aria-label={`Set destination to ${p.system} for ${selected?.name ?? "selected character"} from ${p.name}`} onClick={() => void destination(p)}><Navigation size={15} />{sending === p.planet_id ? "Sending…" : "Set destination"}</button>
        </li>)}</ul><p className="pi-nearby-footnote">{data.note}</p></>}
    </div>
  </dialog>;
}
