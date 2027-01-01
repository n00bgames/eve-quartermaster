import {useEffect, useMemo, useRef, useState} from 'react';
import {FleetDashboard} from './FleetDashboard';
import {LayoutDashboard, Activity, Archive, Database, ChartNoAxesCombined, FolderOpen, Settings2} from 'lucide-react';
import {api} from '../../lib/api';
import {CommanderLive} from '../journey/CommanderLive';
import type {Settings} from '../journey/types';
import {average, groups, project, readFrames, type Frame} from './resources';
import {DatabaseImporter} from './DatabaseImporter';
import './commanderPanel.css';
import './reportImport.css';

const sections=['Dashboard','Resources','Reports','Statistics','Settings','Import'] as const;
const icons=[LayoutDashboard,Activity,Archive,ChartNoAxesCombined,Settings2,Database];
const time=(utc:string)=>new Date(utc).toISOString().slice(11,19);
const gib=(n:number|null)=>n==null?'—':(n/1024).toFixed(1)+' GiB';
const number=(n:number|null)=>n==null?'—':Math.round(n).toLocaleString();
const cpu=(n:number|null)=>n===null?'—':n.toFixed(2)+'%';
type Profile={name:string; frames:Frame[]};
type Picker = {showOpenFilePicker?:()=>Promise<FileSystemFileHandle[]>};

function Combat(){
  const [pilots,setPilots]=useState<Settings['characters']>([]);
  const [id,setId]=useState(0);
  const [status,setStatus]=useState('Loading pilots…');
  useEffect(()=>{
    let active=true;
    api<Settings>('/journey/settings').then(s=>{
      if(!active)return;
      setPilots(s.characters);
      setId(s.characters[0]?.character_id??0);
      setStatus('Link an EVE pilot to use combat reports.');
    }).catch(()=>{if(active)setStatus('Could not load linked pilots. Reopen Reports to retry.');});
    return ()=>{active=false;};
  },[]);
  const pilot=pilots.find(p=>p.character_id===id);
  return <section className="panel"><h3>Combat &amp; hauling</h3>{pilot?<><label>Linked pilot
    <select value={id} onChange={e=>setId(Number(e.target.value))}>{pilots.map(p=>
      <option key={p.character_id} value={p.character_id}>{p.name}</option>)}</select></label>
    <CommanderLive key={id} pilot={id} name={pilot.name}/></>:<p>{status}</p>}</section>;
}

function Trend({frames}:{frames:Frame[]}) {
  const list=frames.slice(-450);
  const values=list.map(f=>f.Clients.reduce((a,c)=>a+c.Resident,0));
  const low=Math.min(...values), high=Math.max(...values), range=Math.max(64,high-low);
  const points=values.map((v,i)=>[i*1000/Math.max(1,list.length-1),92-80*(v-low)/range].join(',')).join(' ');
  return <div className="eqmc-trend"><div><strong>EVE working set</strong><span>{gib(low)} – {gib(high)} · {list.length} samples</span></div>
    <svg viewBox="0 0 1000 106" preserveAspectRatio="none" role="img" aria-label="Combined EVE working set, oldest to newest">
      {[12,52,92].map(y=><path key={y} d={'M0 '+y+' H1000'} stroke="currentColor" opacity=".14"/>)}
      {list.length>1&&<><polygon points={'0,106 '+points+' 1000,106'} fill="currentColor" opacity=".09"/>
      <polyline points={points} stroke="currentColor" strokeWidth="2.5" vectorEffect="non-scaling-stroke" fill="none"/></>}
    </svg>
    <div><span>{time(list[0].Utc)} UTC</span><span>{time(list[list.length-1].Utc)} UTC</span></div></div>;
}

function Overview({frames,target}:{frames:Frame[]; target:number}){
  const f=frames[frames.length-1], estimate=project(f,target);
  return <>
    <div className="eqmc-cards">
      {[
        ['EVE clients',f.Clients.length, f.Clients.filter(c=>c.State==='Background').length+' in background'],
        ['RAM available',gib(f.Available),gib(f.Ram)+' physical'],
        ['System commit',gib(f.Commit),gib(f.Limit)+' limit'],
        ['Dedicated GPU',gib(f.Video),gib(f.Shared)+' shared']
      ].map(([k,v,d])=><article key={k}><span>{k}</span><strong>{v}</strong><span>{d}</span></article>)}
    </div>
    <section className="panel">
      <Trend frames={frames}/>
      <div className="table-wrap"><table><thead><tr>{['Client','Window','CPU','RAM MiB','Private commit MiB','GPU MiB','Faults/s'].map(h=><th key={h}>{h}</th>)}</tr></thead>
        <tbody>{f.Clients.map(c=><tr key={c.Slot}><td>#{String(c.Slot).padStart(2,'0')}</td><td><span className={'eqmc-state '+c.State}>{c.State}</span></td>
          <td>{cpu(c.Cpu)}</td><td>{number(c.Resident)}</td><td>{number(c.Private)}</td><td>{number(c.Video)}</td><td>{number(c.Faults)}</td></tr>)}</tbody></table></div>
      <p>System pages/s · {number(f.PagesIn)} in / {number(f.PagesOut)} out &nbsp; • &nbsp; Commander {number(f.Commander)} MiB &nbsp; • &nbsp; Faults include soft faults.</p>
    </section>
    <section className="panel"><h3>Planning for {target} clients</h3>
      {estimate?<><strong>{gib(estimate.available)} RAM left · {gib(estimate.commit)} committed · {gib(estimate.video)} dedicated GPU</strong>
        <p>Estimate for {estimate.extra} additional clients using the last sample’s background averages. Shared allocations, combat effects and different graphics settings can change the result.</p></>:
        <p>Choose a larger target in Settings and record at least one background client for a projection.</p>}</section>
  </>;
}

function Statistics({frames}:{frames:Frame[]}) {
  const rows=useMemo(()=>groups(frames),[frames]);
  return <section className="panel"><h3>Focus comparison</h3>
    <p>Mean working set in MiB per client, with sample counts in parentheses. The difference compares focused and background samples of the same client.</p>
    <div className="table-wrap"><table><thead><tr>{['Client','Focused','Background','Minimized','Difference','Peak MiB','CPU focus / back'].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.map(({slot,focus,back,mini,peak})=>{
        const memory=(list:typeof focus)=>average(list.map(c=>c.Resident));
        const cell=(list:typeof focus)=>list.length?number(memory(list))+' ('+list.length+')':'—';
        return <tr key={slot}><td>#{slot}</td><td>{cell(focus)}</td><td>{cell(back)}</td><td>{cell(mini)}</td>
          <td>{focus.length&&back.length?number(memory(focus)!-memory(back)!):'—'}</td><td>{number(peak)}</td>
          <td>{cpu(average(focus.map(c=>c.Cpu)))} / {cpu(average(back.map(c=>c.Cpu)))}</td></tr>;
      })}</tbody></table></div>
    <p>Missing values mean no samples or an unavailable counter. Hold focus for at least 30 seconds on each client and repeat the same task.</p>
  </section>;
}

export function CommanderPanel({userId}:{userId:number}){
  const [tab,setTab]=useState<typeof sections[number]>('Dashboard');
  const key='eqm.commander.target.'+userId;
  const [target,setTarget]=useState(()=>{try {return localStorage.getItem(key)==='12'?12:11;}catch{return 11;}});
  const [reports,setReports]=useState<Profile[]>([]);
  const [selected,setSelected]=useState(0);
  const [error,setError]=useState('');
  const [handle,setHandle]=useState<FileSystemFileHandle|null>(null);
  const input=useRef<HTMLInputElement>(null);
  const current=reports[selected];
  const picker=window as Window & Picker;
  async function load(file:File, source?:FileSystemFileHandle){
    try{
      if(file.size>64*1024*1024) throw Error();
      const frames=readFrames(await file.text(),!!source);
      setHandle(source??null);
      setReports(old=>[{name:file.name,frames},...old.filter(p=>p.name!==file.name)].slice(0,4));
      setSelected(0);setError('');setTab('Resources');
    }catch{setError('Choose a valid EQMCom resource JSONL file up to 64 MiB with at least one complete sample.');}
  }
  async function follow(){
    try{
      const [source]=await picker.showOpenFilePicker!();
      await load(await source.getFile(),source);
    }catch(e){if((e as Error).name!=='AbortError')setError('Could not read the recording. Try Open report.');}
  }
  useEffect(()=>{
    if(!handle)return;
    let active=true, pending=false, last=-1;
    const timer=window.setInterval(async()=>{
      if(pending || document.hidden)return;
      pending=true;
      try{
        const file=await handle.getFile();
        if(file.size===last)return;
        if(file.size>64*1024*1024)throw Error();
        const frames=readFrames(await file.text(),true);
        if(active){last=file.size;setReports(old=>[{name:file.name,frames},...old.slice(1)]);}
      }catch{if(active){setHandle(null);setError('Following stopped. The last readable sample is shown.');}}
      finally{pending=false;}
    },5000);
    return ()=>{active=false;clearInterval(timer);};
  },[handle]);
  return <div className="eqmc-hub">
    <div className="eqmc-actions"><div className="eqmc-tabs">{sections.map((s,i)=>{
      const Icon=icons[i];return <button key={s} aria-pressed={s===tab} onClick={()=>setTab(s)}><Icon size={16}/>{s}</button>;
    })}</div>
      {tab!=='Import'&&tab!=='Dashboard'&&<div className="eqmc-tabs"><input type="file" hidden ref={input} accept=".jsonl,.ndjson" onChange={e=>{
        const file=e.target.files?.[0];if(file)void load(file);e.target.value='';
      }}/>
      {picker.showOpenFilePicker&&<button onClick={()=>handle?setHandle(null):void follow()}>{handle?'Stop following':'Follow file'}</button>}
      <button className="eqmc-open" onClick={()=>input.current?.click()}><FolderOpen size={17}/>Open report</button></div>}
    </div>
    {tab==='Dashboard'&&<FleetDashboard open={(frames,name)=>{
      setHandle(null);setReports(old=>[{name,frames},...old.filter(p=>p.name!==name)].slice(0,4));
      setSelected(0);setError('');setTab('Statistics');
    }}/>}
    {error&&<div role="alert" className="mini-alert">{error}</div>}
    {(tab==='Resources'||tab==='Statistics')&&(current?
      <><div className="eqmc-source"><strong>{handle?'Following local file':'Snapshot'}</strong> · {current.name} · Last sample {new Date(current.frames[current.frames.length-1].Utc).toISOString().slice(0,19).replace('T',' ')} UTC</div>
        {tab==='Resources'?<Overview frames={current.frames} target={target}/>:<Statistics frames={current.frames}/>}</>:
      <section className="panel eqmc-empty"><Activity size={34}/><h3>Compare your EVE clients</h3>
        <p>In Commander, open Resources and select Record session. Switch between clients, then use Open reports to find the JSONL file.</p>
        <p>Open it here for a snapshot{picker.showOpenFilePicker?' or follow the growing file every five seconds':''}. Resource data stays on this device.</p></section>)}
    {tab==='Reports'&&<><section className="panel"><h3>Resource recordings</h3><p>The four most recent files stay in memory until you leave this module.</p>
      {reports.map((r,i)=><div key={r.name} className="eqmc-actions"><span>{r.name} · {r.frames.length} samples</span>
        <button onClick={()=>{setHandle(null);setSelected(i);setTab('Resources');}}>View</button></div>)}</section><Combat/></>}
    <div hidden={tab!=='Import'}>
      <DatabaseImporter key={userId} userId={userId} open={(name,frames)=>{
        setHandle(null);setReports(old=>[{name,frames},...old.filter(p=>p.name!==name)].slice(0,4));
        setSelected(0);setError('');setTab('Resources');
      }}/>
    </div>
    {tab==='Settings'&&<section className="panel"><h3>Capacity planning</h3>
      <label>Target fleet<select value={target} onChange={e=>{
        setTarget(Number(e.target.value));try{localStorage.setItem(key,e.target.value);}catch{setError('Setting applies to this visit only.');}
      }}><option value="11">11 clients · 10 miners + industrial command</option><option value="12">12 clients · add combat pilot</option></select></label>
      <p>This preference is saved in your browser. Resource monitoring never changes client memory or game settings.</p>
      <button disabled={!reports.length} onClick={()=>{setHandle(null);setReports([]);setSelected(0);setError('');}}>Clear reports from this page</button>
      <p>Open Dashboard to pair the entire PC. For a separate combat recording link, open Reports and select a pilot.</p>
    </section>}
  </div>;
}
