import { useMemo, useState } from "react";
import type { JumpFreighterRoute } from "../../types/navigation";
import { fatigueDuration, fatigueProfile, MAX_COOLDOWN_SECONDS, MAX_FATIGUE_SECONDS,
  parseUtcPlanInput, planJumpFatigue, utcPlanInput } from "./jumpFatigue";
import "./jumpFatigue.css";

function minutesInput(value: string, label: string, maximum: number): number {
  const minutes = Number(value);
  if (!value.trim() || !Number.isFinite(minutes) || minutes < 0 || minutes > maximum) {
    throw new Error(`${label} must be between 0 and ${maximum} minutes.`);
  }
  return minutes * 60;
}
function eveTime(timeMs: number): string {
  return new Date(Math.ceil(timeMs / 1000) * 1000).toISOString().replace("T", " ").slice(0, 19) + " UTC";
}

export function JumpFatigueCalculator({ route }: { route: JumpFreighterRoute | null }) {
  const [start, setStart] = useState(() => utcPlanInput(Date.now()));
  const [blue, setBlue] = useState("0");
  const [red, setRed] = useState("0");
  const [extraWait, setExtraWait] = useState("0");
  const [strategy, setStrategy] = useState<"earliest" | "clear">("earliest");
  // Use the plotted ship, including after alternate-cyno replots, not an unsubmitted form selection.
  const profile = fatigueProfile(route?.ship ?? { name: "" });
  const result = useMemo(() => {
    try {
      if (!route) return { plan: null, error: null };
      return { plan: planJumpFatigue(route.jumps, {
        startTimeMs: parseUtcPlanInput(start),
        startingFatigueSeconds: minutesInput(blue, "Blue timer", MAX_FATIGUE_SECONDS / 60),
        startingCooldownSeconds: minutesInput(red, "Red timer", MAX_COOLDOWN_SECONDS / 60),
        extraWaitSeconds: minutesInput(extraWait, "Extra wait", 1440),
        distanceMultiplier: profile.distanceMultiplier, strategy,
      }), error: null };
    } catch (error) {
      return { plan: null, error: error instanceof Error ? error.message : "Check the timer inputs." };
    }
  }, [route?.jumps, start, blue, red, extraWait, strategy, profile.distanceMultiplier]);
  const plan = result.plan;
  if (!route) return null;

  return <section className="jump-fatigue" aria-label="Jump fatigue calculator">
    <div className="jump-fatigue-heading">
      <div><h4>Jump fatigue calculator</h4>
        <p>Plan cooldown waits for this plotted route. {route.ship.name} · {profile.label}.</p></div>
      <button type="button" onClick={() => setStart(utcPlanInput(Date.now()))}>Plan from now</button>
    </div>
    <div className="jump-fatigue-inputs">
      <label>Plan starts (EVE / UTC)<input type="datetime-local" step="1" value={start} onChange={e => setStart(e.target.value)} /></label>
      <label>Starting blue timer (minutes)<input type="number" min="0" max="300" step="any" value={blue} onChange={e => setBlue(e.target.value)} /></label>
      <label>Starting red timer (minutes)<input type="number" min="0" max="30" step="any" value={red} onChange={e => setRed(e.target.value)} /></label>
      <label>Extra wait after cooldown (minutes)<input type="number" min="0" max="1440" step="any" value={extraWait} onChange={e => setExtraWait(e.target.value)} /></label>
      <label>Timing strategy<select value={strategy} onChange={e => setStrategy(e.target.value as "earliest" | "clear")}>
        <option value="earliest">Jump as soon as red clears</option><option value="clear">Wait for blue to clear each time</option>
      </select></label>
    </div>
    <p className="jump-fatigue-help">Enter timers remaining at the plan start. Extra wait applies between jumps, after the required wait. Manual estimates; no live character timer is imported. All times below are EVE / UTC.</p>
    {result.error && <p className="mini-alert" role="alert">{result.error}</p>}
    {plan && <>
      <div className="jump-fatigue-summary" aria-live="polite">
        <article><span>Waits before arrival</span><strong>{fatigueDuration(plan.totalWaitSeconds)}</strong><small>Cooldowns and extra waits only</small></article>
        <article><span>Earliest planned arrival</span><strong>{eveTime(plan.arrivalTimeMs)}</strong><small>Excludes warp, undocking and cyno setup</small></article>
        <article className="fatigue-blue"><span>Blue timer on arrival</span><strong>{fatigueDuration(plan.arrivalFatigueSeconds)}</strong><small>Clears {eveTime(plan.fatigueClearsTimeMs)}</small></article>
        <article className="fatigue-red"><span>Red timer on arrival</span><strong>{fatigueDuration(plan.arrivalCooldownSeconds)}</strong><small>Next jump {eveTime(plan.nextJumpTimeMs)}</small></article>
      </div>
      {plan.steps.length ? <div className="jump-fatigue-table-wrap" role="region" aria-label="Per-jump fatigue timeline" tabIndex={0}>
        <table className="jump-fatigue-table">
          <caption>Jump schedule · {route.origin.name} to {route.destination.name}</caption>
          <thead><tr><th scope="col">Jump / route</th><th scope="col">Distance</th><th scope="col">Wait before jump</th><th scope="col">Jump time (UTC)</th><th scope="col">Blue before</th><th scope="col">Blue after</th><th scope="col">Red after</th><th scope="col">Next jump ready (UTC)</th></tr></thead>
          <tbody>{plan.steps.map((step, index) => <tr key={`${step.jump_index}:${index}`}>
            <th scope="row">{step.jump_index}. {step.from_system.name} → {step.to_system.name}</th>
            <td>{step.distance_ly.toLocaleString(undefined, { maximumFractionDigits: 3 })} LY</td>
            <td>{fatigueDuration(step.waitSeconds)}</td><td>{eveTime(step.jumpTimeMs)}</td>
            <td>{fatigueDuration(step.fatigueBeforeSeconds)}</td>
            <td className="fatigue-blue">{fatigueDuration(step.fatigueAfterSeconds)}{step.fatigueAfterSeconds >= MAX_FATIGUE_SECONDS ? " · cap" : ""}</td>
            <td className="fatigue-red">{fatigueDuration(step.cooldownSeconds)}{step.cooldownSeconds >= MAX_COOLDOWN_SECONDS ? " · cap" : ""}</td>
            <td>{eveTime(step.nextJumpTimeMs)}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p className="muted">This plot has no jump-drive legs. No new fatigue is added.</p>}
    </>}
    <p className="jump-fatigue-help">Fatigue is capped at 5 hours and activation cooldown at 30 minutes. This schedules the ship’s own jump drive; it does not model gates, bridges, conduit passengers or capacitor recovery. <a href="https://support.eveonline.com/hc/en-us/articles/212726865-Jump-Activation-Cooldown-and-Jump-Fatigue" target="_blank" rel="noreferrer">CCP timer guide</a></p>
  </section>;
}
