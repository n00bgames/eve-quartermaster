import {useState} from "react";
import {browserSupport} from "./browserNotifications";
import {UndockedReporter} from "./UndockedReporter";
import "./notifications.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
type Source = {source: "structure" | "calendar" | "private_message"; allowed: boolean; enabled: boolean; browser: boolean; email: boolean; lead_minutes: number; calendar_scope: "attending" | "visible"};
type Settings = {sources: Source[]; reporter_allowed: boolean; smtp_configured: boolean; email_available: boolean; email_destination: string | null; push_status: string; recent: {id: number; source: string; title: string; body: string; email_state: string; created_at: string}[]};
const labels = {structure: "Structure timer alerts", calendar: "Calendar event reminders", private_message: "Private messages"};

export function NotificationCenter({api}: {api: Api}) {
  const [data, setData] = useState<Settings | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [permission, setPermission] = useState(() => typeof Notification === "undefined" ? "unavailable" : Notification.permission);
  async function load() {
    try { setData(await api<Settings>("/notification-delivery/settings")); setError(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to load notification settings"); }
  }
  async function grant() {
    const unavailable = browserSupport();
    if (unavailable) {setNotice(unavailable); return;}
    try { const state = await Notification.requestPermission(); setPermission(state); setNotice(state === "granted" ? "Browser enabled. Keep an EQM tab open; closed-browser Web Push is planned." : "Browser permission was not granted. Change this site's notification permission in browser settings."); }
    catch {setNotice("This browser cannot request desktop notifications. Inbox and email remain available.");}
  }
  function change(source: Source["source"], values: Partial<Source>) {
    if (data) setData({...data, sources: data.sources.map(s => s.source === source ? {...s, ...values} : s)});
  }
  async function save(row: Source) {
    setBusy(true); setError("");
    try {const {source, allowed: _allowed, ...body} = row; setData(await api<Settings>(`/notification-delivery/settings/${source}`, {method: "PUT", body: JSON.stringify(body)})); setNotice(`${labels[row.source]} saved.`);}
    catch (e) {setError(e instanceof Error ? e.message : "Unable to save settings");}
    finally {setBusy(false);}
  }
  return <details className="panel notification-center" onToggle={e => {if (e.currentTarget.open && !data) void load();}}>
    <summary>Notifications &amp; undocked reporter</summary>
    <div className="stacked notification-center-body">
      <div className="section-heading compact"><div><h3>Notification delivery</h3><p>Private to your account. Every source checks current permissions before delivery.</p></div><button type="button" onClick={() => void load()}>Refresh</button></div>
      <div className="notification-status"><button type="button" onClick={() => void grant()}>Enable browser notifications</button><span>Browser: {permission}</span><span>Email: {data?.smtp_configured ? data.email_available ? data.email_destination : "add a deliverable account email" : "SMTP setup required"}</span><span>Closed-browser Web Push: planned</span></div>
      <p className="notification-help">Browser alerts need permission, HTTPS and an open EQM tab. Email is sent by the server even when EQM is closed. Browser and email delivery are off until you enable a source or rule. Private-message alerts show the subject, not the message body.</p>
      {notice && <div role="status" className="notice inline">{notice}</div>}{error && <div role="alert" className="mini-alert">{error}</div>}
      {data && <>
        <div className="notification-table-scroll"><table><thead><tr><th>Source</th><th>Enabled</th><th>Browser</th><th>Email</th><th>Options</th><th>Save</th></tr></thead><tbody>{data.sources.map(row => <tr key={row.source}><th scope="row">{labels[row.source]}{!row.allowed && <small>Permission required</small>}</th><td><input aria-label={`Enable ${labels[row.source]}`} type="checkbox" disabled={!row.allowed && !row.enabled} checked={row.enabled} onChange={e => change(row.source, {enabled: e.target.checked})}/></td><td><input aria-label={`Browser ${labels[row.source]}`} type="checkbox" disabled={!row.allowed} checked={row.browser} onChange={e => change(row.source, {browser: e.target.checked})}/></td><td><input aria-label={`Email ${labels[row.source]}`} type="checkbox" disabled={!row.allowed || (!data.email_available && !row.email)} checked={row.email} onChange={e => change(row.source, {email: e.target.checked})}/></td><td>{row.source === "calendar" ? <><label>Minutes before start<input type="number" min={1} max={1440} value={row.lead_minutes} onChange={e => change(row.source, {lead_minutes: Number(e.target.value)})}/></label><label>Events<select value={row.calendar_scope} onChange={e => change(row.source, {calendar_scope: e.target.value as Source["calendar_scope"]})}><option value="attending">Created by me / RSVP going or maybe</option><option value="visible">All events I can view</option></select></label></> : row.source === "structure" ? "Uses existing structure audiences and timer thresholds; no attack detection." : "New unread PMs addressed to you."}</td><td><button type="button" disabled={busy} onClick={() => void save(row)}>Save</button></td></tr>)}</tbody></table></div>
        {data.reporter_allowed && <UndockedReporter api={api} emailAvailable={data.email_available}/>}
        {!data.reporter_allowed && <p>Undocked Reporter permission is required to configure pilot reminders.</p>}
        <details><summary>Recent delivery status</summary><div className="mini-list">{data.recent.map(r => <div key={r.id}><strong>{r.title}</strong><span>{r.source.replace(/_/g, " ")} · Email: {r.email_state} · {new Date(r.created_at).toLocaleString()}</span></div>)}{!data.recent.length && <p>No notification deliveries yet.</p>}</div></details>
      </>}
    </div>
  </details>;
}
