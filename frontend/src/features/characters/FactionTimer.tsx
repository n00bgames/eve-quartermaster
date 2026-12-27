import { useEffect, useState } from "react";
import { Clock3, ChevronDown, FileText } from "lucide-react";
import { cooldownMs, countdown, eveInput, parseEveTime, readRetirement, retirementPrompt, timerKey, type Retirement } from "./fwCooldown";
import "./fwCooldown.css";

type Props = { userId: number; pilotId: number; pilot: string; expanded?: boolean };
const localDate = new Intl.DateTimeFormat(undefined, {
  month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit", timeZoneName: "short"
});

export function FwCooldown({ userId, pilotId, pilot, expanded = false }: Props) {
  const key = timerKey(userId, pilotId);
  const [record, setRecord] = useState<Retirement | null>(() => {
    try { return readRetirement(localStorage.getItem(key), Date.now()); }
    catch { return null; }
  });
  const [now, setNow] = useState(Date.now);
  const [open, setOpen] = useState(expanded);
  const [editing, setEditing] = useState(!record);
  const [input, setInput] = useState("");
  const [prompt, setPrompt] = useState<Retirement | null>(null);
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);
  const end = record ? record.at + cooldownMs : 0;
  const running = end > now;
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setNow(Date.now()), open ? 1000 : 15000);
    return () => window.clearInterval(timer);
  }, [running, open]);

  useEffect(() => {
    function refresh(event: Event) {
      const changed = event instanceof StorageEvent ? event.key : (event as CustomEvent).detail;
      if (changed !== null && changed !== key) return;
      try {
        const next = readRetirement(localStorage.getItem(key), Date.now());
        setRecord(next);
        setNow(Date.now());
        setEditing(!next);
        setInput("");
        setPrompt(null);
        setError("");
      } catch { setError("Unable to refresh the saved timer."); }
    }
    window.addEventListener("storage", refresh);
    window.addEventListener("eqm:fw-changed", refresh);
    return () => {
      window.removeEventListener("storage", refresh);
      window.removeEventListener("eqm:fw-changed", refresh);
    };
  }, [key]);

  function save(value: Retirement | null) {
    setNow(Date.now());
    setRecord(value);
    setEditing(!value);
    setInput("");
    setPrompt(null);
    setError("");
    try {
      if (value) localStorage.setItem(key, JSON.stringify(value));
      else localStorage.removeItem(key);
      window.dispatchEvent(new CustomEvent("eqm:fw-changed", {detail: key}));
    } catch { setError("Browser storage is unavailable. Changes only apply until you leave this page."); }
  }

  async function inspect(files: File[]) {
    setReading(true);
    setInput("");
    setError("");
    setPrompt(null);
    try {
      let newest: Retirement | null = null;
      for (const file of files) {
        const bytes = await file.arrayBuffer();
        const text = new TextDecoder(new Uint8Array(bytes)[0] === 255 ? "utf-16le" : "utf-8").decode(bytes);
        const item = retirementPrompt(text, pilot, Date.now());
        if (item && (!newest || item.at > newest.at)) newest = item;
      }
      if (!newest) throw new Error(`No English retirement prompt for ${pilot} in the selected Gamelogs.`);
      setInput(eveInput(newest.at));
      setPrompt(newest);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to read this file."); }
    finally { setReading(false); }
  }

  const estimated = record?.source === "prompt";
  const status = !record ? "Track cooldown" : running
    ? (estimated ? "Est. " : "") + countdown(record.at, now).slice(0, 5) + " left (hh:mm)"
    : estimated ? "Estimate elapsed" : "Cooldown elapsed";

  return <section className="eqm-fw" aria-label="Faction warfare cooldown">
    <button type="button" className="eqm-fw-head" aria-expanded={open} onClick={() => {setNow(Date.now()); setOpen(!open);}}>
      <Clock3 size={19}/><strong>Faction warfare</strong><span>{status}</span><ChevronDown size={18}/>
    </button>
    {open && <div className="eqm-fw-body">
      <div className="eqm-fw-pilot">{pilot} · Direct enlistment{record?.faction && " · " + record.faction}</div>
      {record && <>
        <div className="eqm-fw-stats">
          <div><small>{estimated ? "Estimated time left" : "Time left"}</small>
            <strong className="eqm-fw-time">{countdown(record.at, now)}</strong></div>
          <div><small>{estimated ? "Estimated end" : "Cooldown ends"} · EVE time</small>
            <strong>{eveInput(end).replace("T", " ")} UTC</strong>
            <span>{localDate.format(end)} · Local</span></div>
        </div>
        <p>{estimated ? "Retirement prompt" : record.source === "commander" ? "Commander click" : "Retirement time"} · {eveInput(record.at).replace("T", " ")} UTC</p>
        {estimated && <p className="eqm-fw-note">The log records the question. If you accepted later, the cooldown ends later. Clear this timer if you cancelled.</p>}
        {!running && <p>Check Enlist Me in the Militia Office. EQM cannot confirm your eligibility.</p>}
      </>}
      {editing ? <form onSubmit={event => {
        event.preventDefault();
        try { save(prompt ?? {at: parseEveTime(input, Date.now()), source: "manual"}); }
        catch (err) { setError((err as Error).message); }
      }}>
        <p>Enter when you accepted retirement in EVE time, or select English Gamelogs to find the latest prompt for this pilot.</p>
        <div className="eqm-fw-actions">
          <label>Retirement · UTC
            <input type="datetime-local" step="1" required value={input} disabled={reading}
              onChange={event => {setPrompt(null); setInput(event.target.value); setError("");}}/>
          </label>
          <label className="eqm-fw-file"><FileText size={16}/>{reading ? "Reading…" : "Choose Gamelogs"}
            <input type="file" accept=".txt,text/plain" multiple disabled={reading} onChange={event => {
              const files = Array.from(event.target.files ?? []);
              event.target.value = "";
              if (files.length) void inspect(files);
            }}/>
          </label>
        </div>
        {prompt && <p className="eqm-fw-note">{prompt.faction} retirement prompt found. Only use this estimate if you accepted.</p>}
        <div className="eqm-fw-actions">
          <button className="eqm-fw-save" type="submit" disabled={reading || !input}>{prompt ? "Use estimate" : "Save timer"}</button>
          {record && <button type="button" disabled={reading} onClick={()=>{setEditing(false);setError("");}}>Cancel</button>}
        </div>
      </form> : <div className="eqm-fw-actions">
        <button type="button" onClick={()=>{setEditing(true);setInput(eveInput(record!.at));setPrompt(estimated ? record : null);}}>Edit time</button>
        <button type="button" onClick={()=>save(null)}>Clear timer</button>
      </div>}
      {error && <p role="alert">{error}</p>}
      <div className="eqm-fw-foot"><a href="https://www.eveonline.com/news/view/patch-notes-version-21-03" target="_blank" rel="noreferrer">24-hour rule</a> · Saved in this browser per account and pilot. Logs stay on this device.</div>
    </div>}
  </section>;
}
