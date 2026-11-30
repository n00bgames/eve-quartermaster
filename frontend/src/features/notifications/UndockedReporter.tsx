import {useEffect, useState, type FormEvent} from "react";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Rule = {id: number; name: string; character_id: number | null; filter_kind: "any" | "hull" | "class"; filter_id: number | null; duration_seconds: number; enabled: boolean; browser: boolean; email: boolean};
type Draft = Omit<Rule, "id">;
type Reporter = {rules: Rule[]; characters: {id: number; name: string; authorized: boolean; opted_out: boolean; state: string; ship_type_id: number | null; undocked_since: string | null; checked_at: string | null}[]; classes: {id: number; name: string}[]; hulls: {id: number; name: string; group_id: number}[]};
const initial = (): Draft => ({name: "", character_id: null, filter_kind: "any", filter_id: null, duration_seconds: 300, enabled: false, browser: true, email: false});

export function UndockedReporter({api, emailAvailable}: {api: Api; emailAvailable: boolean}) {
  const [data, setData] = useState<Reporter | null>(null);
  const [draft, setDraft] = useState<Draft>(initial);
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function load() { setData(await api<Reporter>("/notification-delivery/undocked")); }
  useEffect(() => { let stopped = false; api<Reporter>("/notification-delivery/undocked").then(v => {if (!stopped) setData(v);}).catch(e => {if (!stopped) setError(String(e.message ?? e));}); return () => {stopped = true;}; }, [api]);
  async function action(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await work(); await load(); } catch (e) { setError(e instanceof Error ? e.message : "Unable to update undock rule"); }
    finally { setBusy(false); }
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    await action(async () => { await api(`/notification-delivery/undocked/rules${editing === null ? "" : `/${editing}`}`, {method: editing === null ? "POST" : "PUT", body: JSON.stringify(draft)}); setDraft(initial()); setEditing(null); });
  }
  async function authorize(characterId: number) {
    await action(async () => {
      const result = await api<{ready: boolean; url?: string; message?: string}>(`/notification-delivery/undocked/characters/${characterId}/auth-url`);
      if (!result.ready || !result.url) throw new Error(result.message ?? "EVE SSO is not configured");
      window.location.assign(result.url);
    });
  }
  function label(rule: Rule) {
    const list = rule.filter_kind === "hull" ? data?.hulls : data?.classes;
    return rule.filter_kind === "any" ? "Any ship" : list?.find(v => v.id === rule.filter_id)?.name ?? `${rule.filter_kind} ${rule.filter_id}`;
  }
  return <section className="undocked-reporter stacked" aria-label="Undocked reporter">
    <div className="section-heading compact"><div><h4>Undocked reporter</h4><p>Private reminders for your own linked pilots. No collection until a rule is enabled.</p></div><button type="button" disabled={busy} onClick={() => void action(load)}>Refresh status</button></div>
    <p className="notification-help">Duration begins when EQM first observes you online and undocked in that hull. Docking, going offline, changing ships or a data gap over two minutes resets it. Tethered and cloaked ships also count. ESI caching and background-tab throttling can delay alerts.</p>
    {error && <div role="alert" className="mini-alert">{error}</div>}
    {data && <>
      <div className="notification-pilots">{data.characters.map(c => <div key={c.id}><strong>{c.name}</strong><span>{c.state.replace(/_/g, " ")}{c.undocked_since ? ` · since ${new Date(c.undocked_since).toLocaleTimeString()}` : ""}</span>{!c.authorized && <button type="button" disabled={busy || c.opted_out} onClick={() => void authorize(c.id)}>{c.opted_out ? "Sync opted out" : "Authorize tracking"}</button>}</div>)}{!data.characters.length && <p>No linked pilots for this account.</p>}</div>
      <div className="notification-table-scroll"><table><thead><tr><th>Rule</th><th>Pilot / ship</th><th>After</th><th>Delivery</th><th>Controls</th></tr></thead><tbody>{data.rules.map(rule => <tr key={rule.id}><td>{rule.name}</td><td>{rule.character_id ? data.characters.find(c => c.id === rule.character_id)?.name ?? "Unlinked pilot" : "All my linked pilots"}<br/>{label(rule)}</td><td>{rule.duration_seconds / 60} min</td><td>Inbox{rule.browser ? " · Browser" : ""}{rule.email ? " · Email" : ""}</td><td><div className="button-row compact"><button type="button" disabled={busy} onClick={() => void action(async () => {const {id, ...body} = rule; await api(`/notification-delivery/undocked/rules/${id}`, {method: "PUT", body: JSON.stringify({...body, enabled: !rule.enabled})});})}>{rule.enabled ? "Pause" : "Enable"}</button><button type="button" disabled={busy} onClick={() => {const {id, ...body} = rule; setDraft(body); setEditing(id);}}>Edit</button><button type="button" disabled={busy} onClick={() => void action(() => api(`/notification-delivery/undocked/rules/${rule.id}`, {method: "DELETE"}))}>Delete</button></div></td></tr>)}</tbody></table>{!data.rules.length && <p>No rules yet. Example: any battleship undocked for 10 minutes.</p>}</div>
      <form className="notification-rule-form" onSubmit={save}>
        <label>Rule name<input required maxLength={100} value={draft.name} onChange={e => setDraft({...draft, name: e.target.value})}/></label>
        <label>Pilot<select aria-label="Pilot" value={draft.character_id ?? ""} onChange={e => setDraft({...draft, character_id: e.target.value ? Number(e.target.value) : null})}><option value="">All my linked pilots</option>{data.characters.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label>Ship matching<select aria-label="Ship matching" value={draft.filter_kind} onChange={e => setDraft({...draft, filter_kind: e.target.value as Draft["filter_kind"], filter_id: null})}><option value="any">Any ship</option><option value="hull">Specific hull</option><option value="class">Ship class</option></select></label>
        {draft.filter_kind !== "any" && <label>{draft.filter_kind === "hull" ? "Hull" : "Class"}<select aria-label={draft.filter_kind === "hull" ? "Hull" : "Class"} required value={draft.filter_id ?? ""} onChange={e => setDraft({...draft, filter_id: Number(e.target.value) || null})}><option value="">Choose…</option>{(draft.filter_kind === "hull" ? data.hulls : data.classes).map(v => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>}
        <label>Undocked minutes<input required type="number" min={0} max={10080} step={1} value={draft.duration_seconds / 60} onChange={e => setDraft({...draft, duration_seconds: Math.round(Number(e.target.value)*60)})}/></label>
        <fieldset><legend>Delivery — once per observed undock</legend><span>Inbox history is always kept.</span><label className="check"><input type="checkbox" checked={draft.browser} onChange={e => setDraft({...draft, browser: e.target.checked})}/>Browser</label><label className="check"><input type="checkbox" disabled={!emailAvailable && !draft.email} checked={draft.email} onChange={e => setDraft({...draft, email: e.target.checked})}/>SMTP email</label><label className="check"><input type="checkbox" checked={draft.enabled} onChange={e => setDraft({...draft, enabled: e.target.checked})}/>Enable rule</label></fieldset>
        <div className="button-row compact"><button disabled={busy} type="submit">{editing === null ? "Create rule" : "Save rule"}</button>{editing !== null && <button type="button" onClick={() => {setEditing(null); setDraft(initial());}}>Cancel edit</button>}</div>
      </form>
    </>}
  </section>;
}
