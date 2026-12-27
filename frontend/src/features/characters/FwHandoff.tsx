import { useEffect, useState } from "react";
import type { EqmCharacter } from "../../types/characters";
import { consumeCommander, ownedPilot, parseCommander } from "./fwCommander";
import { cooldownMs, countdown, eveInput, readRetirement, timerKey, type Retirement } from "./fwCooldown";
import { FwCooldown } from "./FactionTimer";

type Props = {
  api: <T>(path: string) => Promise<T>;
  hash: string;
  userId: number;
  allowed: boolean;
  dismiss: () => void;
};

export function FwHandoff({api, hash, userId, allowed, dismiss}: Props) {
  const [request] = useState(() => parseCommander(hash, Date.now()));
  const [pilot, setPilot] = useState<EqmCharacter | null>(null);
  const [now, setNow] = useState(Date.now);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    consumeCommander();
    if (!allowed || !request) return;
    let cancelled = false;
    api<EqmCharacter[]>("/characters").then(roster => {
      if (cancelled) return;
      const match = ownedPilot(roster, userId, request.pilot);
      if (match) setPilot(match);
      else setError("No unique match for this pilot on your account. Check the name and account, then reopen the timer from Commander.");
    }).catch(() => {
      if (!cancelled) setError("Could not load your pilots. Reopen the timer from Commander to retry.");
    });
    return () => { cancelled = true; };
  }, [api, allowed, request, userId]);

  const expired = !request || now - request.at > 600000;
  useEffect(() => {
    if (error || saved || expired || !allowed) return;
    const tick = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(tick);
  }, [error, saved, expired, allowed]);

  function confirm() {
    if (!pilot?.character_id || !request || !allowed) return;
    const current = Date.now();
    if (!parseCommander(hash, current)) {
      setError("This timer link expired. Enter your retirement time under Characters → Faction warfare.");
      return;
    }
    const key = timerKey(userId, pilot.character_id);
    try {
      const previous = readRetirement(localStorage.getItem(key), current);
      if (previous && previous.at + cooldownMs > current && previous.at !== request.at) {
        setError("A timer is already running for this pilot. Open Characters → Faction warfare to review or edit it.");
        return;
      }
      const record: Retirement = {at: request.at, source: "commander"};
      localStorage.setItem(key, JSON.stringify(record));
      window.dispatchEvent(new CustomEvent("eqm:fw-changed", {detail: key}));
      setSaved(true);
    } catch { setError("Unable to save this timer. Allow browser storage and reopen the link from Commander."); }
  }

  const problem = !allowed ? "This account needs access to Characters." : error || (expired
    ? "This timer link is invalid or expired. Enter your retirement time under Characters → Faction warfare." : "");
  return <section className="eqm-fw" aria-label="Commander retirement">
    <div className="eqm-fw-body">
      {saved && pilot?.character_id ? <>
        <strong>Characters · {pilot.name}</strong>
        <FwCooldown userId={userId} pilotId={pilot.character_id} pilot={pilot.name} expanded/>
      </> : <>
        <strong>EQM Commander · Faction warfare retirement</strong>
        {problem ? <p role="alert">{problem}</p> : !pilot || !request ? <p>Checking your pilots…</p> : <>
          <div className="eqm-fw-stats">
            <div><small>Time left · {pilot.name}</small><strong className="eqm-fw-time">{countdown(request.at, now)}</strong></div>
            <div><small>Cooldown ends · EVE time</small><strong>{eveInput(request.at + cooldownMs).replace("T", " ")} UTC</strong></div>
          </div>
          <p>Did {pilot.name} retire in EVE at {eveInput(request.at).replace("T", " ")} UTC? Confirm to keep this timer in this browser.</p>
        </>}
      </>}
      <div className="eqm-fw-actions">
        {!saved && !problem && pilot && <button type="button" className="eqm-fw-save" onClick={confirm}>Save timer</button>}
        <button type="button" onClick={dismiss}>{saved || problem ? "Close" : "Cancel"}</button>
      </div>
    </div>
  </section>;
}
