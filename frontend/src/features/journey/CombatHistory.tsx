import {useEffect,useState} from 'react';
import {History,RefreshCw,Upload} from 'lucide-react';
import {api} from '../../lib/api';
import './combatHistory.css';

type Row = {
  hauling: {trips:number;completed:number;seconds:number|null;jumps:number;first:number;last:number}|null;
  id:number; pilot:string; first:string; last:string; span:number; partial:boolean; source:string;
  operation:string; activity:string; dealt:number; taken:number; dps:number|null;
  hits_out:number; hits_in:number; largest_out:number; largest_in:number; other:number;
};
type Context = {system:string|null;source:string;ship:string|null};
type Segment = Context & {first:number;last:number;dealt:number;taken:number;hits:number;dps:number|null};
type Hit = Context & {at:number;line:number;amount:number;outgoing:boolean};
type TravelEvent = {at:number;kind:string;line:number|null;origin:string|null;destination:string|null;leg:number|null;gap:boolean};
type TravelRow = {At:string;Kind:string;Line:number|null;From?:string|null;To?:string|null};
type Trip = {events:TravelEvent[];jumps:number;seconds:number|null};
type Detail = Row & {segments:Segment[];hits:Hit[];offset:number;trips:Trip[]};
type Group = {label:string;dealt:number;taken:number;seconds:number;dps:number|null};
type Page = {rows:Row[];more:boolean;groups:Group[]};
const root='/commander/recordings';
const activities=['Hauling','PvE','PvP','Industry','Event','Other'];
const num=(n:number|null)=>n===null?'—':n.toLocaleString(undefined,{maximumFractionDigits:1});
const date=(v:string|number)=>new Date(typeof v==='number'?v*1000:v).toISOString().slice(0,19).replace('T',' ');
const firstEvent=(r:Row)=>date(r.hauling?Math.min(r.hauling.first,Date.parse(r.first)/1000):r.first);
const body=(method:string,data:unknown)=>({method,body:JSON.stringify(data)});
const duration=(s:number|null)=>s===null?'—':[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(x=>String(x).padStart(2,'0')).join(':');

function HaulingSummary({rows}:{rows:Row[]}){
  const trips=rows.flatMap(r=>r.hauling?[r.hauling]:[]);
  if(!trips.length)return null;
  const completed=trips.reduce((n,t)=>n+t.completed,0);
  const seconds=trips.reduce((n,t)=>n+(t.seconds??0),0);
  return <>
    <h4>Hauling on this page</h4>
    <div className="eqmc-numbers">
      <div>Jumps<strong>{num(trips.reduce((n,t)=>n+t.jumps,0))}</strong></div>
      <div>Timed trips<strong>{num(completed)} / {num(trips.reduce((n,t)=>n+t.trips,0))}</strong></div>
      <div>Total trip time<strong>{duration(completed?seconds:null)}</strong></div>
      <div>Average trip<strong>{duration(completed?Math.round(seconds/completed):null)}</strong></div>
    </div>
    <p>Times add completed trips across the displayed pilots. Docked time between trips is excluded. Jumps include partial trips.</p>
  </>;
}

function TripTable({trips}:{trips:Trip[]}){
  const [index,setIndex]=useState(0);
  const trip=trips[index];
  if(!trip)return null;
  return <section aria-label="Hauling trip details">
    <div className="combat-tools">
      <label>Hauling trip<select value={index} onChange={e=>setIndex(Number(e.target.value))}>
        {trips.map((t,i)=><option key={i} value={i}>{i+1} · {date(t.events[0].at)} UTC</option>)}
      </select></label>
      <strong>{num(trip.jumps)} {trip.jumps===1?'jump':'jumps'} · {trip.seconds===null?'Partial trip':duration(trip.seconds)+' total'}</strong>
    </div>
    <div className="combat-scroll legs"><table>
      <thead><tr><th>UTC</th><th>Event</th><th>Route</th><th>Leg time</th></tr></thead>
      <tbody>{trip.events.map((e,i)=><tr key={i}>
        <td>{date(e.at)}</td><td>{e.kind}{e.line===null&&<small>Manual</small>}</td>
        <td>{[e.origin,e.destination].filter(Boolean).join(' → ')||'—'}</td>
        <td>{e.gap?'Route gap':duration(e.leg)}</td></tr>)}</tbody>
    </table></div>
    <p>Leg time runs from undock or the last jump. Trip time requires both undock and dock. Missing legs stay untimed.</p>
  </section>;
}

function totals(rows:Row[]){
  // Count simultaneous combat seconds only once across the selected pilots.
  let end=0,seconds=0,dealt=0,taken=0;
  for(const r of [...rows].sort((a,b)=>Date.parse(a.first)-Date.parse(b.first))){
    if(!r.span)continue;
    const start=Date.parse(r.first)/1000,until=Date.parse(r.last)/1000+1;
    seconds+=Math.max(0,until-Math.max(start,end));
    end=Math.max(end,until);
    dealt+=r.dealt;taken+=r.taken;
  }
  return {dealt,taken,dps:seconds>1?dealt/seconds:null,seconds};
}

function Location({value}:{value:Context}){
  return <>{value.system??'Unknown'} <small>{value.system&&value.source}</small></>;
}

function Recording({row,changed}:{row:Row;changed:(message:string)=>void}){
  const [detail,setDetail]=useState<Detail>();
  const [offset,setOffset]=useState(0);
  const [activity,setActivity]=useState(row.activity);
  const [operation,setOperation]=useState(row.operation);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const path=root+'/'+row.id;
  useEffect(()=>{
    const abort=new AbortController();
    setError('');
    api<Detail>(path+'?offset='+offset,{signal:abort.signal})
      .then(d=>{if(!abort.signal.aborted)setDetail(d);})
      .catch(()=>{if(!abort.signal.aborted)setError('Unable to load recording. Refresh and try again.');});
    return ()=>abort.abort();
  },[offset,path]);
  async function change(remove:boolean){
    if(remove&&!window.confirm('Delete this saved recording from EQM? The file on your PC will remain.'))return;
    setBusy(true);setError('');
    try{
      await api(path,remove?{method:'DELETE'}:body('PATCH',{operation,activity}));
      changed(remove?'Recording deleted.':'Recording labels saved.');
    }catch(e){setError(String(e));}finally{setBusy(false);}
  }
  return <article className="combat-detail">
    <h4>{row.pilot} · {firstEvent(row)} UTC</h4>
    <div className="combat-tools">
      <label>Activity<select value={activity} onChange={e=>setActivity(e.target.value)}>
        <option value="">Unassigned</option>{activities.map(a=><option key={a}>{a}</option>)}
      </select></label>
      <label>Operation<input maxLength={80} value={operation} onChange={e=>setOperation(e.target.value)} placeholder="Optional operation name"/></label>
      <button disabled={busy} onClick={()=>void change(false)}>Save labels</button>
      <button disabled={busy} className="combat-remove" onClick={()=>void change(true)}>Delete recording</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {!detail&&!error&&<p>Loading recording…</p>}
    {detail?.trips?.length ? <TripTable trips={detail.trips}/> : null}
    {detail&&row.span>0&&<>
      <p>{num(row.hits_out)} outgoing hits · {num(row.hits_in)} incoming · Largest dealt {num(row.largest_out)} · Largest taken {num(row.largest_in)} · {num(row.other)} other lines</p>
      <h4>Ship and system breakdown</h4>
      <div className="combat-scroll segments"><table><thead><tr><th>First hit (UTC)</th><th>System</th><th>Ship type</th><th>Hits</th><th>Dealt</th><th>Taken</th><th>DPS</th></tr></thead>
        <tbody>{detail.segments.map((s,i)=><tr key={i}><td title={'Last hit '+date(s.last)}>{date(s.first)}</td>
          <td><Location value={s}/></td><td>{s.ship??'Unknown'}</td><td>{num(s.hits)}</td>
          <td>{num(s.dealt)}</td><td>{num(s.taken)}</td><td>{num(s.dps)}</td></tr>)}</tbody></table></div>
      <p>Ship types come from matching ESI samples. Recorder systems fill gaps in ESI coverage. Refresh after new Journey samples arrive.</p>
      <details><summary>Damage events · {num(row.hits_out+row.hits_in)}</summary>
        <div className="combat-scroll hits"><table><thead><tr><th>UTC</th><th>Direction</th><th>Amount</th><th>System</th><th>Ship type</th></tr></thead>
        <tbody>{detail.hits.map(h=><tr key={h.line}><td>{date(h.at)}</td><td>{h.outgoing?'Dealt':'Taken'}</td>
          <td>{num(h.amount)}</td><td><Location value={h}/></td><td>{h.ship??'Unknown'}</td></tr>)}</tbody></table></div>
        <div className="combat-tools"><button disabled={!offset||offset!==detail.offset} onClick={()=>setOffset(offset-100)}>Previous hits</button>
        <span>{detail.offset+1}–{detail.offset+detail.hits.length}</span>
        <button disabled={offset+100>=row.hits_out+row.hits_in||offset!==detail.offset} onClick={()=>setOffset(offset+100)}>Next hits</button></div>
      </details>
    </>}
  </article>;
}

export function CombatHistory({pilot,name,finished}:{pilot:number;name:string;finished?:string}){
  const [open,setOpen]=useState(false);
  const [all,setAll]=useState(false);
  const [activity,setActivity]=useState('');
  const [operation,setOperation]=useState('');
  const [group,setGroup]=useState('pilot');
  const [pages,setPages]=useState<number[]>([0]);
  const offset=pages[pages.length-1];
  const [revision,setRevision]=useState(0);
  const [page,setPage]=useState<Page>();
  const [selected,setSelected]=useState<number>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [loaded,setLoaded]=useState(false);
  useEffect(()=>{
    if(!open)return;
    const abort=new AbortController();
    const params=new URLSearchParams({offset:String(offset),activity,operation:operation.trim(),group});
    if(!all)params.set('cid',String(pilot));
    setLoaded(false);setPage(undefined);setError('');
    const timer=window.setTimeout(()=>{
      api<Page>(root+'?'+params,{signal:abort.signal})
        .then(data=>{if(!abort.signal.aborted){setPage(data);setLoaded(true);}})
        .catch(()=>{if(!abort.signal.aborted)setError('Could not load combat history. Check the EQM server version and try again.');});
    },180);
    return ()=>{window.clearTimeout(timer);abort.abort();};
  },[open,pilot,all,activity,operation,group,offset,revision,finished]);
  function refresh(message=''){setNotice(message);setRevision(r=>r+1);}
  async function upload(file:File){
    setBusy(true);setNotice('');setError('');
    try{
      if(file.size>10*1024*1024)throw Error('Choose a recording under 10 MiB.');
      const data=JSON.parse(await file.text());
      if(data?.Schema!=='eqmcom.combat.v1'||!Array.isArray(data.Pilot?.Damage))throw Error('Choose an EQMCom Combat-*.json recording.');
      const p=data.Pilot;
      if(p.Listener?.trim().toLowerCase()!==name.toLowerCase())throw Error('Choose the matching Journey character first.');
      const hasTrips=Array.isArray(data.Hauling?.Trips)&&data.Hauling.Trips.length>0;
      if(!p.Damage.length&&!hasTrips)throw Error('This recording has no damage or trips.');
      if(hasTrips&&!window.confirm('Save this recording in EQM with its routes, travel timestamps and any combat data?'))return;
      const Hauling=hasTrips?{Trips:data.Hauling.Trips.map((t:{Events:TravelRow[]})=>({
        Events:t.Events.map(({At,Kind,Line,From,To})=>({At,Kind,Line,From,To}))}))}:undefined;
      // Send only the recorder fields needed for analysis.
      const {Schema,StartedUtc,SavedUtc,State,IncompleteLastLine}=data;
      const payload={Schema,StartedUtc,SavedUtc,State,IncompleteLastLine,Hauling,Pilot:{
        Listener:p.Listener,Start:p.Start,Last:p.Last,Damage:p.Damage,Other:p.Other}};
      const saved=await api<{id:number;duplicate:boolean;hauling_saved?:boolean}>('/commander/characters/'+pilot+'/recordings',body('POST',payload));
      if(hasTrips&&!saved.hauling_saved)throw Error('The server did not confirm the trips. Keep your local JSON.');
      setPages([0]);setActivity('');setOperation('');setAll(false);setSelected(saved.id);
      refresh(saved.duplicate?'Already saved. No new copy was added.':'Recording imported for '+name+'.');
    }catch(e){setError(e instanceof SyntaxError?'Invalid JSON recording.':String(e).slice(0,260));}
    finally{setBusy(false);}
  }
  const rows=page?.rows??[],row=rows.find(r=>r.id===selected);
  const total=totals(rows);
  return <section className="eqmc-live combat-history" aria-label="Combat history">
    <button className="eqmc-toggle" aria-expanded={open} onClick={()=>setOpen(!open)}>
      <History size={19}/> Combat history &amp; hauling <span>Private · saved recordings</span><b>{open?'−':'+'}</b></button>
    {open&&<div className="eqmc-body">
      <div className="eqmc-line"><strong>{name}</strong>
        <label className="combat-import"><Upload size={16}/>{busy?'Importing…':'Import recording'}
          <input type="file" accept=".json,application/json" disabled={busy} aria-label="Import recording" onChange={e=>{
            const file=e.target.files?.[0];e.target.value='';if(file)void upload(file);
          }}/></label>
        <button aria-label="Refresh history" onClick={()=>refresh()}><RefreshCw size={15}/></button>
      </div>
      <p>Import a Combat-*.json file for {name}, including hauling runs with no damage. Enable Journey tracking and ship recording for ESI combat context.</p>
      <div className="combat-tools">
        <label>Compare<select value={all?'all':'one'} onChange={e=>{setAll(e.target.value==='all');setPages([0]);}}>
          <option value="one">Selected pilot</option><option value="all">All my pilots</option></select></label>
        <label>Group by (damage)<select value={group} onChange={e=>{setGroup(e.target.value);setPages([0]);}}>
          <option value="pilot">Pilot</option><option value="ship">Ship type</option><option value="system">System</option></select></label>
        <label>Activity<select value={activity} onChange={e=>{setActivity(e.target.value);setPages([0]);}}>
          <option value="">All activities</option>{activities.map(a=><option key={a}>{a}</option>)}</select></label>
        <label>Operation<input maxLength={80} placeholder="Exact name" value={operation} onChange={e=>{setOperation(e.target.value);setPages([0]);}}/></label>
      </div>
      {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
      {!loaded&&!error&&<p>Loading recordings…</p>}
      {loaded&&!rows.length&&<p>No saved recordings for this selection.</p>}
      {rows.length>0&&<>
        <HaulingSummary rows={rows}/>
        {total.seconds>0&&<>
        <div className="eqmc-numbers"><div>Combined DPS<strong>{num(total.dps)}</strong></div><div>Damage dealt<strong>{num(total.dealt)}</strong></div>
          <div>Damage taken<strong>{num(total.taken)}</strong></div><div>Combat span<strong>{num(total.seconds)} s</strong></div></div>
        <div className="combat-scroll contributions"><table>
          <thead><tr><th>{group==='pilot'?'Pilot':group==='ship'?'Ship type':'System'}</th><th>Damage share</th><th>Dealt</th><th>Taken</th><th>Span</th><th>DPS</th></tr></thead>
          <tbody>{page?.groups.map(g=><tr key={g.label}><td>{g.label}</td>
            <td>{total.dealt?<><progress aria-label={g.label+' damage share'} max={total.dealt} value={g.dealt}/> {num(100*g.dealt/total.dealt)}%</>:'—'}</td>
            <td>{num(g.dealt)}</td><td>{num(g.taken)}</td><td>{num(g.seconds)} s</td><td>{num(g.dps)}</td></tr>)}</tbody>
        </table></div>
        </>}
        <h4>Saved recordings</h4>
        <div className="combat-scroll sessions"><table><thead><tr><th>Pilot</th><th>First event (UTC)</th><th>Operation</th><th>Dealt</th><th>Taken</th><th>DPS</th></tr></thead>
        <tbody>{rows.map(r=><tr key={r.id} aria-selected={row===r}>
          <td><button aria-expanded={row===r} onClick={()=>setSelected(row===r?undefined:r.id)}>{r.pilot}</button><small>{r.source}{r.partial?' · Partial':''}</small></td>
          <td>{firstEvent(r)}
            <small>{r.hauling?num(r.hauling.jumps)+' jumps · '+duration(r.hauling.seconds):num(r.span)+' s'}</small></td>
          <td>{r.operation||'—'}<small>{r.activity}</small></td><td>{num(r.dealt)}</td><td>{num(r.taken)}</td><td>{num(r.dps)}</td>
        </tr>)}</tbody></table></div>
        <p>{rows.length} {rows.length===1?'recording':'recordings'} on this page. {total.seconds>0?'Combined DPS counts overlapping seconds once. Spans include pauses between hits. A single damage second has no DPS estimate.':''}</p>
        {(offset>0||page?.more)&&<div className="combat-tools"><button disabled={!offset} onClick={()=>setPages(pages.slice(0,-1))}>Previous</button>
          <button disabled={!page?.more} onClick={()=>setPages([...pages,offset+rows.length])}>Next</button></div>}
        {row?<Recording key={row.id} row={row} changed={message=>{setPages([0]);setSelected(undefined);refresh(message);}}/>:
          <p>Select a pilot to inspect trips, ship types, systems and hits.</p>}
      </>}
    </div>}
  </section>;
}
