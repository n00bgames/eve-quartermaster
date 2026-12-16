import { Copy, SlidersHorizontal } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { CharacterSkillProfile } from "../../types/skills";
import {
  ATTRIBUTES, inferBase, optimizeRemap, queueSummary, remainingWork, remapAdjustment, remapCopy, remapDuration, uniformAttributes, validBase,
} from "./attributeRemap";
import type { Attribute, Attributes, Boost, RemapInput, RemapResult } from "./attributeRemap";
import "./attributeRemap.css";

type ApiClient = <T>(path: string, options?: RequestInit) => Promise<T>;
type Draft = Record<Attribute,string>;
const draft = (values?: Attributes | null): Draft => Object.fromEntries(ATTRIBUTES.map(a=>[a,values ? String(values[a]) : ""])) as Draft;
const numeric = (values: Draft): Attributes => Object.fromEntries(ATTRIBUTES.map(a=>[a,values[a].trim()==="" ? NaN : Number(values[a])])) as Attributes;
const label = (value: string) => value[0].toUpperCase()+value.slice(1);
const compactBase = (base: Attributes) => ATTRIBUTES.map(a=>`${a.slice(0,3).toUpperCase()} ${base[a]-17}`).join(" · ");
const spPerHour = (value: number) => `${Math.round(value).toLocaleString()} SP/hr`;
const durationHours = (seconds: number) => `${(seconds / 3600).toFixed(2)}h`;

export function AttributeRemapper({profile,api,currentUser}: {
  profile: CharacterSkillProfile; api: ApiClient; currentUser: {id:number;role:string};
}) {
  const [open,setOpen]=useState(false),[loading,setLoading]=useState(false),[error,setError]=useState<string|null>(null);
  const [data,setData]=useState<RemapInput|null>(null),[baseDraft,setBaseDraft]=useState<Draft>(draft()),[implantsDraft,setImplantsDraft]=useState<Draft>(draft());
  const [confirmed,setConfirmed]=useState(false),[clone,setClone]=useState("omega"),[selected,setSelected]=useState("active");
  const [acceleratorId,setAcceleratorId]=useState("none"),[hours,setHours]=useState("24"),[biology,setBiology]=useState(0),[customBonus,setCustomBonus]=useState("4");
  const [copyMessage,setCopyMessage]=useState("");
  const abortRef=useRef<AbortController|null>(null);
  useEffect(()=>()=>abortRef.current?.abort(),[]);
  async function load() {
    if (!profile.can_sync || profile.missing_skill_scopes.length) return;
    const override=profile.sync_opt_out && profile.owner_user_id!==currentUser.id;
    if (override && !window.confirm(`${profile.character_name} has opted out of normal sync. Temporarily override as admin to read the queue, attributes and active implants?`)) return;
    abortRef.current?.abort();const controller=new AbortController();abortRef.current=controller;
    setOpen(true);setLoading(true);setError(null);setCopyMessage("");setData(null);
    try {
      const input=await api<RemapInput>(`/esi/character-skills/${profile.token_id}/remap-input${override ? "?override_opt_out=true" : ""}`,{method:"POST",body:"{}",signal:controller.signal});
      if (controller.signal.aborted) return;
      const base=inferBase(input.attributes,input.implant_bonuses);
      setData(input);setBaseDraft(draft(base));setImplantsDraft(draft(input.implant_bonuses));setConfirmed(base!==null);
      setSelected("active");setAcceleratorId("none");setBiology(Math.max(0,Math.min(5,input.biology_level)));setHours("24");
    } catch (exc) {
      if (!controller.signal.aborted) setError(exc instanceof Error ? exc.message : "Unable to read remap inputs.");
    } finally { if (!controller.signal.aborted) setLoading(false); }
  }
  const base=useMemo(()=>numeric(baseDraft),[baseDraft]);
  const implants=useMemo(()=>numeric(implantsDraft),[implantsDraft]);
  const work=useMemo(()=>data ? remainingWork(data,Date.parse(data.fetched_at)) : null,[data]);
  const accelerator=data?.accelerators.find(a=>String(a.type_id)===acceleratorId);
  const boost=useMemo<Boost|undefined>(()=>acceleratorId==="none" ? undefined : {
    bonuses:accelerator?.bonuses ?? uniformAttributes(customBonus.trim()==="" ? NaN : Number(customBonus)),seconds:hours.trim()==="" ? NaN : Number(hours)*3600,
  },[acceleratorId,accelerator,customBonus,hours]);
  const boostedBase=data && boost ? inferBase(data.attributes,implants,boost.bonuses) : null;
  const allocatedPoints=ATTRIBUTES.every(a=>Number.isFinite(base[a])) ? ATTRIBUTES.reduce((sum,a)=>sum+base[a]-17,0) : null;
  const calculation=useMemo(()=>{
    if (!data || !work || !work.rows.length || work.problems.length) return {rows:[],problem:null};
    if (!confirmed) return {rows:[],problem:"Confirm that the green Remappable points and implant bonuses match your client."};
    if (!validBase(base)) return {rows:[],problem:"Allocate exactly 14 green Remappable points, with 0–10 in each attribute. The 17 fixed Base Points are added automatically."};
    const scenarios=[{id:"active",name:"Current implant bonuses",bonuses:implants},...Array.from({length:6},(_,n)=>({id:String(n),name:n===0 ? "No implants (+0)" : `Full +${n} implant set`,bonuses:uniformAttributes(n)}))];
    try {
      const rows=scenarios.map(s=>{
        const result=optimizeRemap(work.rows,base,s.bonuses,clone==="alpha" ? .5 : 1,boost);
        const noAccelerator=optimizeRemap(work.rows,base,s.bonuses,clone==="alpha" ? .5 : 1);
        return {...s,result,acceleratorSaved:Math.max(0,noAccelerator.optimalSeconds-result.optimalSeconds)};
      });
      return {rows,problem:null};
    } catch (exc) { return {rows:[],problem:exc instanceof Error ? exc.message : "Invalid attributes."}; }
  },[data,work,confirmed,base,implants,clone,boost]);
  const chosen=calculation.rows.find(s=>s.id===selected) ?? calculation.rows[0];
  const queueRates=useMemo(()=>{
    if (!work || !chosen || !validBase(base)) return null;
    const multiplier=clone==="alpha" ? .5 : 1;
    return {
      current: queueSummary(work.rows,base,implants,multiplier,boost),
      selected: queueSummary(work.rows,chosen.result.base,chosen.bonuses,multiplier,boost),
    };
  },[work,chosen,base,implants,clone,boost]);
  function chooseAccelerator(id: string) {
    setAcceleratorId(id);const a=data?.accelerators.find(r=>String(r.type_id)===id);
    if (a) setHours(String(Math.round(a.base_duration_seconds*(1+.2*biology)/3600*1000)/1000));
  }
  function changeBiology(level: number) {
    setBiology(level);
    if (accelerator) setHours(String(Math.round(accelerator.base_duration_seconds*(1+.2*level)/3600*1000)/1000));
  }
  async function copy(result: RemapResult) {
    try { await navigator.clipboard.writeText(remapCopy(result,base));setCopyMessage("Copied the five remapping changes and final green-point allocations."); }
    catch { setCopyMessage("Clipboard unavailable. Use the remapping instructions below."); }
  }
  const availableDate=data?.remap_available_after ? Date.parse(data.remap_available_after) : null;
  const availability=data ? (data.bonus_remaps ?? 0)>0 ? `${data.bonus_remaps} bonus remap${data.bonus_remaps===1 ? "" : "s"} available`
    : availableDate!==null && Number.isFinite(availableDate) ? availableDate<=Date.now() ? "Timed remap available" : `Next timed remap: ${new Date(availableDate).toLocaleString()}`
    : "Confirm remap availability in the client" : "";
  return <section className="attribute-remapper" aria-label={`Optimal Attribute Remapper for ${profile.character_name}`}>
    <div className="attribute-remapper-heading">
      <button type="button" disabled={!profile.can_sync || profile.missing_skill_scopes.length>0 || loading} onClick={()=>{if(data || error) setOpen(!open);else void load();}} aria-expanded={open}>
        <SlidersHorizontal size={16}/>{loading ? "Reading queue…" : "Optimal Attribute Remapper"}
      </button>
      {!profile.can_sync && <small>Live analysis requires permission to sync this pilot.</small>}
      {open && <button type="button" disabled={loading} onClick={()=>void load()}>Reload queue & attributes</button>}
    </div>
    {open && <div className="attribute-remapper-body">
      <p>Find the fastest <strong>single remap</strong> for this pilot’s remaining ESI queue, in its existing order. Estimates assume continuous training from this snapshot.</p>
      {error && <div className="mini-alert" role="alert">{error}</div>}
      {loading && <p role="status">Reading attributes, queue, trained SP and optional active-clone implants…</p>}
      {data && <>
        <div className="attribute-remapper-snapshot"><span>Snapshot fetched {new Date(data.fetched_at).toLocaleString()} · ESI caching applies</span><strong>{availability}</strong></div>
        {(data.bonus_remaps ?? 0)===0 && availableDate!==null && availableDate>Date.now() && <p className="attribute-remapper-note">No remap is currently shown as available. Estimates assume a remap could be applied now; waiting until the cooldown ends is not modeled.</p>}
        <p className="attribute-remapper-note">Remaps usually last until the next annual remap; this recommendation covers only this queue. It does not change attributes or the queue in EVE.</p>
        {!inferBase(data.attributes,data.implant_bonuses) && (!confirmed || !validBase(base)) && <p className="attribute-remapper-note">ESI totals include bonuses that cannot be identified automatically. Enter the green Remappable points from your client below. If the selected accelerator is already active, you can use it to read the current allocation.</p>}
        {data.implant_note && <p className="scope-warn">{data.implant_note}</p>}
        <p className="attribute-remapper-note">EVE shows 17 fixed <strong>Base Points</strong> for every attribute. Enter only the green <strong>Remappable</strong> points here: 0–10 per attribute, 14 points in total. Implants and accelerators are separate.</p>
        <div className="attribute-remapper-scroll" role="region" aria-label="Current attributes and implant inputs" tabIndex={0}>
          <table><thead><tr><th>Attribute</th><th>ESI effective total</th><th>Fixed Base Points</th><th>Current green Remappable points</th><th>Implant bonus</th></tr></thead><tbody>{ATTRIBUTES.map(a=><tr key={a}><th scope="row">{label(a)}</th><td>{data.attributes[a] ?? "Unknown"}</td><td>17</td><td><input type="number" min="0" max="10" step="1" aria-label={`Remappable points ${a}`} value={baseDraft[a]==="" ? "" : Number(baseDraft[a])-17} onChange={e=>setBaseDraft({...baseDraft,[a]:e.target.value==="" ? "" : String(Number(e.target.value)+17)})}/></td><td><input type="number" min="0" max="10" step="1" aria-label={`Implant bonus ${a}`} value={implantsDraft[a]} onChange={e=>setImplantsDraft({...implantsDraft,[a]:e.target.value})}/></td></tr>)}</tbody></table>
        </div>
        <p className="attribute-remapper-note">{allocatedPoints===null ? "Enter all five current green-point allocations." : `Allocated Remappable points: ${allocatedPoints} / 14.`}</p>
        <label className="attribute-remapper-confirm"><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>Green Remappable points match my client; implant bonuses are correct.</label>
        <div className="attribute-remapper-controls">
          <label>Training speed<select aria-label="Clone training speed" value={clone} onChange={e=>setClone(e.target.value)}><option value="omega">Omega (assumed)</option><option value="alpha">Alpha (half speed)</option></select></label>
          <label>Cerebral accelerator<select aria-label="Cerebral accelerator" value={acceleratorId} onChange={e=>chooseAccelerator(e.target.value)}><option value="none">None</option>{data.accelerators.map(a=><option key={a.type_id} value={a.type_id}>{a.name}</option>)}<option value="custom">Custom / manually entered</option></select></label>
          {acceleratorId!=="none" && <><label>Biology level<select aria-label="Biology level" value={biology} onChange={e=>changeBiology(Number(e.target.value))}>{[0,1,2,3,4,5].map(n=><option key={n} value={n}>{n}</option>)}</select></label><label>Time remaining (hours)<input aria-label="Accelerator time remaining hours" type="number" min="0.001" max="8760" step="any" value={hours} onChange={e=>setHours(e.target.value)}/></label>{acceleratorId==="custom" && <label>Bonus to every attribute<input aria-label="Custom accelerator attribute bonus" type="number" min="0" max="100" step="1" value={customBonus} onChange={e=>setCustomBonus(e.target.value)}/></label>}</>}
        </div>
        {acceleratorId!=="none" && <p className="attribute-remapper-note">One accelerator starts now and expires after the entered time, including mid-skill. Presets use SDE base duration × (1 + 0.2 × Biology). Adjust for an already-running boost or duration implants. Item expiry/age restrictions and active boosters are not detected; verify usability in the client.</p>}
        {boostedBase && data && !inferBase(data.attributes,data.implant_bonuses) && <p className="attribute-remapper-note"><button type="button" onClick={()=>{setBaseDraft(draft(boostedBase));setConfirmed(false);}}>Use selected accelerator as already active</button> Only use this if that accelerator is currently active on this clone. Review the filled green points and confirm them above.</p>}
        {clone==="alpha" && <p className="attribute-remapper-note">Alpha is a half-speed timing scenario; skill eligibility and the Alpha SP cap are not checked.</p>}
        {work?.problems.length ? <div className="mini-alert" role="alert"><strong>A complete-queue recommendation is unavailable.</strong><ul>{work.problems.slice(0,8).map((p,i)=><li key={i}>{p}</li>)}</ul>{work.problems.length>8 && <span>And {work.problems.length-8} more missing entries.</span>}</div> : work && !work.rows.length ? <p className="empty">No remaining queued skill points to optimize. Reload after adding skills in EVE.</p> : null}
        {calculation.problem && <div className="mini-alert" role="alert">{calculation.problem}</div>}
        {chosen && work && <>
          <section className="remap-allocation-card" aria-label="Recommended remappable attribute points"><div className="section-heading compact"><h4>Where to spend the 14 green remappable points</h4><span>{chosen.name}</span></div><p>Set the green points in EVE to this allocation for the selected queue/remap scenario:</p><div className="remap-allocation-grid">{ATTRIBUTES.map(a=><div key={a}><span>{label(a)}</span><strong>{chosen.result.base[a]-17}</strong><small>of 10 green points</small></div>)}</div><p className="remap-allocation-summary">{ATTRIBUTES.filter(a=>chosen.result.base[a]-17>0).map(a=>`${chosen.result.base[a]-17} in ${label(a)}`).join(" and ") || "Leave all green points at zero"}; leave the remaining attributes at zero.</p><p className="attribute-remapper-note">This is for neural remapping points only. It does not choose a skill for unallocated SP; unallocated SP must still be applied to a skill in the EVE client.</p></section>
          <div className="attribute-remapper-metrics"><div><small>At current remap</small><strong>{remapDuration(chosen.result.currentSeconds)}</strong></div><div><small>With optimal remap</small><strong>{remapDuration(chosen.result.optimalSeconds)}</strong></div><div><small>Remap saves</small><strong>{remapDuration(chosen.result.savedSeconds)} ({chosen.result.savedPercent.toFixed(1)}%)</strong></div><div><small>Remaining queue</small><strong>{work.rows.length} levels · {Math.ceil(work.totalSp).toLocaleString()} SP</strong></div></div>
          {queueRates && <section className="sp-rate-calculator" aria-label="Skill point rate calculator"><div className="section-heading compact"><h4>Skill point rate calculator</h4><span className="attribute-remapper-note">{clone === "alpha" ? "Alpha 50% training speed" : "Omega training speed"}{boost ? " · accelerator modeled from now" : " · no active accelerator modeled"}</span></div><div className="attribute-remapper-metrics sp-rate-metrics"><div><small>Current queue rate</small><strong>{spPerHour(queueRates.current.averageSpPerHour)}</strong><span>{durationHours(queueRates.current.totalSeconds)} remaining</span></div><div><small>Selected remap rate</small><strong>{spPerHour(queueRates.selected.averageSpPerHour)}</strong><span>{durationHours(queueRates.selected.totalSeconds)} remaining</span></div><div><small>Booster gain</small><strong>{boost ? spPerHour(Math.max(0,queueRates.selected.averageSpPerHour-queueRates.selected.normalAverageSpPerHour)) : "—"}</strong><span>{boost ? `${durationHours(Math.max(0,queueRates.selected.normalSeconds-queueRates.selected.totalSeconds))} saved` : "Select an accelerator below"}</span></div><div><small>Active queue item</small><strong>{spPerHour(queueRates.selected.rows[0]?.activeSpPerHour ?? 0)}</strong><span>{queueRates.selected.rows[0]?.name ?? "No queued skill"}</span></div></div><p className="attribute-remapper-note">Rates are calculated from the selected remap, active implant bonuses, clone speed, and the accelerator model. Queue average is total remaining SP divided by wall-clock queue time, so it stays accurate when skills use different primary/secondary attributes or a booster expires mid-skill.</p><div className="attribute-remapper-scroll" role="region" aria-label="Skill queue training rates" tabIndex={0}><table><thead><tr><th>Queue item</th><th>Remaining SP</th><th>Normal rate</th><th>Active rate</th><th>Effective rate</th><th>Duration</th></tr></thead><tbody>{queueRates.selected.rows.slice(0,25).map(row=><tr key={`${row.position}-${row.skillId}`}><th scope="row">{row.position+1}. {row.name}<small>Level {row.level} · {label(row.primary)} / {label(row.secondary)}</small></th><td>{Math.ceil(row.sp).toLocaleString()}</td><td>{spPerHour(row.normalSpPerHour)}</td><td>{spPerHour(row.activeSpPerHour)}</td><td>{spPerHour(row.effectiveSpPerHour)}</td><td>{durationHours(row.seconds)}</td></tr>)}</tbody></table></div>{queueRates.selected.rows.length>25 && <p className="attribute-remapper-note">Showing the first 25 queue entries; the totals include all {queueRates.selected.rows.length.toLocaleString()} entries.</p>}</section>}
          <div className="section-heading compact"><h4>{chosen.name}: changes to make in EVE</h4><button type="button" onClick={()=>void copy(chosen.result)}><Copy size={15}/>Copy remap</button></div>
          <div className="attribute-remapper-values">{ATTRIBUTES.map(a=><div key={a}><span>{label(a)}</span><strong>{remapAdjustment(base[a],chosen.result.base[a])}</strong><small>Set green points to {chosen.result.base[a]-17} / 10 · currently {base[a]-17}</small><small>17 fixed + {chosen.result.base[a]-17} remappable = {chosen.result.base[a]} · effective {chosen.result.base[a]+chosen.bonuses[a]}{boost ? ` (+${boost.bonuses[a]} during boost)` : ""}</small></div>)}</div>
          {copyMessage && <p role="status">{copyMessage}</p>}
          <p>{chosen.result.candidates.toLocaleString()} legal allocations compared · each attribute 17–27 · total 99. {work.projected>0 && "Active-level progress is estimated from ESI training dates."} {work.paused && "Undated/paused queue entries are included assuming training resumes now."}</p>
          <div className="attribute-remapper-scroll" role="region" aria-label="Implant and optimal remap comparison" tabIndex={0}><table><thead><tr><th>Implant scenario</th><th>Current remap time</th><th>Best remap time</th><th>Remap saves</th>{boost && <th>Accelerator saves*</th>}<th>Green points: INT / PER / MEM / WIL / CHA</th><th>Show</th></tr></thead><tbody>{calculation.rows.map(s=><tr key={s.id} className={chosen.id===s.id ? "attribute-remapper-selected" : ""}><th scope="row">{s.name}</th><td>{remapDuration(s.result.currentSeconds)}</td><td>{remapDuration(s.result.optimalSeconds)}</td><td>{remapDuration(s.result.savedSeconds)}</td>{boost && <td>{remapDuration(s.acceleratorSaved)}</td>}<td>{compactBase(s.result.base)}</td><td><button type="button" aria-label={`Show remap for ${s.name}`} aria-pressed={chosen.id===s.id} onClick={()=>{setSelected(s.id);setCopyMessage("");}}>Show</button></td></tr>)}</tbody></table></div>
          <p className="attribute-remapper-note">Each row is optimized separately. Full +1…+5 sets are scenarios, not implant purchases or installation checks. {boost && "*Accelerator saving compares the best boosted remap with the best unboosted remap for that implant set; remap saving compares bases under the same boost."} No queue gaps, injections, repeated accelerator use or future clone changes are modeled.</p>
        </>}
      </>}
    </div>}
  </section>;
}
