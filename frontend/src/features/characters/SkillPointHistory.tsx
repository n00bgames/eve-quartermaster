import { Download, History, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { TimeSeriesChart } from "../../components/TimeSeriesChart";
import { skillHistoryCsv, validTrainingRate, type SpHistory } from "./spHistoryData";
import "./skillPointHistory.css";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
const amount = (value: number | null | undefined) => value == null ? "—" : value.toLocaleString(undefined, {maximumFractionDigits: 0});
const signed = (value: number | null | undefined) => value == null ? "—" : (value>0 ? "+" : "")+amount(value);
const date = (value: string | null) => value ? new Date(value).toLocaleDateString(undefined,{dateStyle:"medium",timeZone:"UTC"}) : "—";

export function SkillPointHistory({api}: {api: Api}) {
  const apiRef=useRef(api);apiRef.current=api;
  const [days,setDays]=useState(365),[pilot,setPilot]=useState(""),[rate,setRate]=useState(2700),[draftRate,setDraftRate]=useState("2700"),[refresh,setRefresh]=useState(0);
  const [data,setData]=useState<SpHistory|null>(null),[choices,setChoices]=useState<SpHistory["characters"]>([]),[loading,setLoading]=useState(true),[error,setError]=useState<string|null>(null);
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError(null);setData(null);
    const params=new URLSearchParams({days:String(days),training_sp_per_hour:String(rate)});
    if(pilot)params.set("character_id",pilot);
    void apiRef.current<SpHistory>(`/esi/skill-point-history?${params}`,{signal:controller.signal}).then(value=>{
      if(!controller.signal.aborted){setData(value);setChoices(value.characters);}
    }).catch(exc=>{if(!controller.signal.aborted)setError(exc instanceof Error ? exc.message : "Unable to load SP history.");})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  },[days,pilot,rate,refresh]);
  function update() {
    if(!validTrainingRate(draftRate)){setError("Enter a training rate between 0 and 20,000 SP/hour.");return;}
    setRate(Number(draftRate));setRefresh(n=>n+1);
  }
  function download() {
    if(!data)return;
    const url=URL.createObjectURL(new Blob(["\uFEFF",skillHistoryCsv(data)],{type:"text/csv;charset=utf-8"}));
    const link=document.createElement("a");link.href=url;link.download=`eqm-sp-history-${data.days || "all"}-${data.generated_at.slice(0,10)}.csv`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const summary=data?.summary;
  return <section className="panel stacked sp-history" aria-label="Skill Point History">
    <div className="section-heading"><div><h3><History size={20}/> Skill Point History</h3><p>My pilots · recorded gains, unallocated SP and a training-rate scenario.</p></div><button type="button" onClick={download} disabled={!data || !summary?.observations}><Download size={16}/> Export history CSV</button></div>
    <form className="sp-history-controls" onSubmit={event=>{event.preventDefault();update();}}>
      <label><span>Pilot</span><select aria-label="SP history pilot" value={pilot} onChange={event=>setPilot(event.target.value)}><option value="">All my pilots</option>{choices.map(c=><option key={c.character_id} value={c.character_id}>{c.character_name}</option>)}</select></label>
      <label><span>Period</span><select aria-label="SP history period" value={days} onChange={event=>setDays(Number(event.target.value))}><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last year</option><option value={0}>All recorded history</option></select></label>
      <label><span>Assumed training rate (SP/hour)</span><input aria-label="Assumed training rate" type="number" min={0} max={20000} step="any" list="sp-training-rates" value={draftRate} onChange={event=>setDraftRate(event.target.value)}/><datalist id="sp-training-rates"><option value={1800}/><option value={2700}/><option value={3780}/></datalist></label>
      <button type="submit" disabled={loading}><RefreshCw size={16}/> Update history</button>
    </form>
    <p className="sp-history-explanation">The 2,700 SP/hour default is an unboosted Omega reference, not your measured historical rate. Adjust it for accelerators, attributes or training gaps. Sync skills to record new observations; this view reads saved history.</p>
    {error && <div className="mini-alert" role="alert">{error}</div>}
    {loading && <p role="status">Reading recorded skill syncs…</p>}
    {data && summary && <>
      <div className="sp-history-cards">
        <div><span>Observed SP gain</span><strong>{signed(summary.net_sp_gain)}</strong><small>Trained + unallocated, without double counting</small></div>
        <div><span>Estimated extra SP</span><strong>{summary.estimated_extra_sp==null ? "—" : `≈ ${amount(summary.estimated_extra_sp)}`}</strong><small>Beyond the selected training allowance</small></div>
        <div><span>Observed pool increases</span><strong>{amount(summary.observed_pool_increases)}</strong><small>Visible additions to unallocated SP</small></div>
        <div><span>Skill-sync observations</span><strong>{amount(summary.observations)}</strong><small>{summary.comparable_pilots} pilots with at least two observations</small></div>
      </div>
      <div className="notice inline sp-history-caveat"><strong>Estimated extra SP is not an injector ledger.</strong> It can include injectors, rewards and grants. Estimates are calculated per pilot, then summed. Extractions can hide additions. Training allowance: {amount(summary.training_allowance)} SP, summed over each pilot’s observed period. Zero does not prove no injections.</div>
      <p className="sp-history-coverage">Recorded coverage: <strong>{date(summary.coverage_from)} – {date(summary.coverage_to)}</strong>. Longest interval between syncs: {(summary.largest_gap_hours/24).toLocaleString(undefined,{maximumFractionDigits:1})} days. Missing history is not reconstructed.</p>
      {!summary.observations ? <p className="empty">No recorded skill syncs in this period. Try All recorded history, or sync skills to begin collecting observations.</p> : <>
        <p className="sp-history-mobile-hint">Swipe the chart and tables sideways to see the full view.</p><div className="sp-history-chart"><h4>Cumulative observed SP gain</h4><p>Each pilot starts at zero at their first observation in this period; newly linked pilots do not create artificial gains.</p><div className="sp-history-legend"><span style={{color:"var(--sp-combined)"}}>Combined SP</span><span style={{color:"var(--sp-trained)"}}>Trained SP</span><span style={{color:"var(--sp-pool)"}}>Unallocated SP</span></div>
          <TimeSeriesChart ariaLabel="Cumulative observed skill point gain" selectedDays={days || undefined} includeZero formatValue={value=>`${signed(value)} SP`} series={[
            {key:"combined",name:"Combined SP gain",color:"var(--sp-combined)",points:data.series.map(p=>({date:p.date,value:p.net_sp_gain}))},
            {key:"trained",name:"Trained SP change",color:"var(--sp-trained)",points:data.series.map(p=>({date:p.date,value:p.trained_sp_gain}))},
            {key:"pool",name:"Unallocated SP change",color:"var(--sp-pool)",points:data.series.map(p=>({date:p.date,value:p.unallocated_sp_gain}))},
          ]}/>
        </div>
        <h4>Pilot totals</h4><div className="sp-history-table"><table><thead><tr><th>Pilot / coverage</th><th>First combined SP</th><th>Latest combined SP</th><th>Observed gain</th><th>Estimated extra SP</th></tr></thead><tbody>{data.pilots.map(p=><tr key={p.character_id}><td><strong>{p.character_name}</strong><small>{date(p.first_at)} – {date(p.last_at)} · {p.observations} syncs</small></td><td>{amount(p.first_trained_sp+p.first_unallocated_sp)}</td><td>{amount(p.last_trained_sp+p.last_unallocated_sp)}</td><td>{signed(p.net_sp_gain)}</td><td>{p.estimated_extra_sp==null ? "Needs two observations" : `≈ ${amount(p.estimated_extra_sp)}`}</td></tr>)}</tbody></table></div>
        <h4>Monthly observed changes</h4><p>Changes are assigned to the month of the later sync, not the exact time SP was earned.</p><div className="sp-history-table"><table><thead><tr><th>Month (UTC)</th><th>Trained SP</th><th>Unallocated SP</th><th>Combined gain</th></tr></thead><tbody>{data.months.map(m=><tr key={m.month}><td>{m.month}</td><td>{signed(m.trained_sp_gain)}</td><td>{signed(m.unallocated_sp_gain)}</td><td>{signed(m.net_sp_gain)}</td></tr>)}</tbody></table></div>
        {!!data.largest_changes.length && <details><summary>Largest observed changes ({data.largest_changes.length})</summary><p>A jump is the change between two syncs. It is not proof of an injection.</p><div className="sp-history-table"><table><thead><tr><th>Pilot</th><th>Observed interval (UTC)</th><th>Combined change</th><th>Unallocated change</th></tr></thead><tbody>{data.largest_changes.map((j,i)=><tr key={`${j.character_id}-${i}`}><td>{j.character_name}</td><td>{date(j.from_at)} – {date(j.to_at)}<small>{j.interval_hours.toLocaleString()} hours</small></td><td>{signed(j.net_sp_gain)}</td><td>{signed(j.unallocated_sp_gain)}</td></tr>)}</tbody></table></div></details>}
      </>}
      <details className="sp-history-method"><summary>How this is measured</summary><ul>{data.notes.map(note=><li key={note}>{note}</li>)}</ul>{summary.invalid_observations_ignored>0 && <p>{summary.invalid_observations_ignored} invalid observations were excluded.</p>}</details>
    </>}
  </section>;
}
