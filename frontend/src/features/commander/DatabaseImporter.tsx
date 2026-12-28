import {useEffect,useRef,useState} from 'react';
import {Database, FilePlus2, Trash2} from 'lucide-react';
import {api} from '../../lib/api';
import type {Settings} from '../journey/types';
import {archive, format, parseReport, type Observation, type Report, type Stored} from './reportImport';
import type {Frame} from './resources';

type Match={status:string;character_id:number|null};
type Item={name:string;report?:Report;error?:string;message?:string;matches?:Match[]};
type Props={userId:number;open:(name:string,frames:Frame[])=>void};
const post=(data:unknown)=>({method:'POST',body:JSON.stringify(data)});
const errorText=(e:unknown)=>e instanceof Error?e.message.slice(0,240):'Could not process the report.';

function Observations({rows,matches,toggle,busy}:{rows:Observation[];matches?:Match[];toggle:(index:number)=>void;busy:boolean}){
  const [page,setPage]=useState(0);
  const first=page*20;
  return <>
    <div className="eqmc-actions"><strong>{rows.length.toLocaleString()} observations · Private sightings</strong>
      {rows.length>20&&<div><button disabled={!page} onClick={()=>setPage(page-1)}>Previous</button>
      <span> {first+1}–{Math.min(first+20,rows.length)} </span>
      <button disabled={first+20>=rows.length} onClick={()=>setPage(page+1)}>Next</button></div>}</div>
    <div className="table-wrap"><table><thead><tr>{['Pilot','System','Observed UTC','Category','Character ID','Status'].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{rows.slice(first,first+20).map((r,i)=>{
        const m=matches?.[first+i];
        return <tr key={first+i}><td>{(m?.status==='ready'||m?.status==='excluded')&&<input type="checkbox"
          disabled={busy} aria-label={'Include '+r.pilot} checked={m.status==='ready'} onChange={()=>toggle(first+i)}/>}{r.pilot}</td>
          <td>{r.system}</td><td>{r.observed_at.slice(0,19).replace('T',' ')}</td>
          <td title={r.label}>{r.category||'—'}</td><td>{m?.character_id??'—'}</td><td className={m?.status==='ready'||m?.status==='saved'?'ok':''}>{m?.status??'Unchecked'}</td></tr>;
      })}</tbody></table></div>
    <p>Verify sends pilot names, systems and times to EQM. Only names go to EVE’s public character lookup. Import saves verified IDs, systems and UTC times privately. Categories and labels stay in the file.</p>
  </>;
}

function summary(results:Match[]){
  const counts=new Map<string,number>();
  for(const m of results)counts.set(m.status,(counts.get(m.status)??0)+1);
  return [...counts].map(([label,n])=>n+' '+label).join(' · ');
}

export function DatabaseImporter({userId,open}:Props){
  const picker=useRef<HTMLInputElement>(null);
  const [items,setItems]=useState<Item[]>([]);
  const [history,setHistory]=useState<Stored[]>([]);
  const [notice,setNotice]=useState('');
  const [busy,setBusy]=useState(false);
  const active=useRef(true);
  useEffect(()=>{
    active.current=true;
    archive(userId).then(setHistory).catch(e=>setNotice(errorText(e)));
    return ()=>{active.current=false;};
  },[userId]);
  function patch(i:number,update:Partial<Item>){
    setItems(old=>old.map((item,j)=>j===i?{...item,...update}:item));
  }
  async function choose(files:File[]){
    if(!files.length)return;
    if(files.length>32||files.reduce((n,f)=>n+f.size,0)>64*1024*1024){
      setNotice('Choose up to 32 reports totalling at most 64 MiB.');return;
    }
    setBusy(true);setNotice('');
    const next:Item[]=[];
    for(const file of files){
      try{
        const report=parseReport(await file.text());
        if('payload' in report && file.size>10*1024*1024)throw Error('Combat reports must be under 10 MiB.');
        next.push({name:file.name,report});
      }catch(e){next.push({name:file.name,error:errorText(e)});}
    }
    setItems(next);setBusy(false);
  }
  async function run(i:number,verify=false){
    const {report:r,matches,name}=items[i];
    if(!r||busy)return;
    setBusy(true);patch(i,{error:'',message:''});
    try{
      if(r.kind==='Observations'){
        const results:Match[]=verify?[]:[...matches!];
        const seen=new Set<string>();
        const selected=r.rows.map((row,j)=>({row,j})).filter(({j})=>verify||matches?.[j].status==='ready');
        for(let start=0;start<selected.length;start+=500){
          if(!active.current)return;
          const chunk=selected.slice(start,start+500);
          patch(i,{message:(verify?'Verifying ':'Importing ')+(start+1)+'–'+(start+chunk.length)+' of '+selected.length+'…'});
          const response=await api<{rows:Match[]}>('/commander/imports',post({
            format,action:verify?'verify':'import',rows:chunk.map(({row:{pilot,system,observed_at},j})=>({
              pilot,system,observed_at,expected_id:verify?undefined:matches![j].character_id
            }))
          }));
          if(response.rows.length!==chunk.length)throw Error('Incomplete response. Verify again.');
          chunk.forEach(({row,j},k)=>{
            const result=response.rows[k];
            const key=JSON.stringify([result.character_id,row.system.toLowerCase(),row.observed_at]);
            results[j]=result.status==='ready'&&seen.has(key)?{...result,status:'duplicate'}:result;
            seen.add(key);
          });
          if(!verify)patch(i,{matches:results.slice()});
        }
        patch(i,{matches:results,message:summary(results)});
      }else if('payload' in r){
        const {characters}=await api<Settings>('/journey/settings');
        const pilot=characters.find(c=>c.name.toLowerCase()===r.pilot.toLowerCase());
        if(!pilot)throw Error('Link the matching pilot to Journey before importing.');
        if(!active.current)return;
        const saved=await api<{duplicate:boolean;hauling_saved?:boolean}>('/commander/characters/'+pilot.character_id+'/recordings',post(r.payload));
        if(r.trips&&!saved.hauling_saved)throw Error('The server did not confirm the trips. Keep your file.');
        patch(i,{message:saved.duplicate?'Already in combat history.':'Saved to private combat history.'});
      }else if(r.kind==='Resources'){
        open(name,r.frames);
      }else{
        setHistory(await archive(userId,r));patch(i,{message:'Summary saved on this device.'});
      }
    }catch(e){patch(i,{message:'',error:errorText(e)+' You can retry. Completed batches are retained.'});}
    finally{setBusy(false);}
  }
  return <div className="eqmc-import">
    <section className="panel">
      <div className="eqmc-actions"><h3><Database size={19}/> General database importer</h3>
        <input type="file" ref={picker} hidden multiple accept=".txt,.tsv,.json,.jsonl,.ndjson" onChange={e=>{
          void choose(Array.from(e.target.files??[]));e.target.value='';
        }}/>
        <button className="eqmc-open" disabled={busy} onClick={()=>picker.current?.click()}><FilePlus2 size={17}/>Choose reports</button>
      </div>
      <p>Preview up to 32 files on this device. Review each destination before saving. Selecting new files replaces the preview.</p>
      <div className="destinations">
        <div><strong>Combat &amp; hauling</strong>Private combat history · JSON</div>
        <div><strong>Pilot observations</strong>Private sightings · TSV or TXT</div>
        <div><strong>Mining &amp; moon mining</strong>Browser summary library · JSON</div>
        <div><strong>Client resources</strong>Resource dashboard · JSONL</div>
      </div>
      {notice&&<p role="alert">{notice}</p>}
    </section>
    {items.map(({name,report:r,message,error,matches},i)=>{
      const ready=matches?.filter(m=>m.status==='ready').length??0;
      return <section className="panel" key={i+'-'+name}>
        <div className="eqmc-actions"><strong>{name}</strong><span className="ok">{r?.kind??'Unsupported file'}</span></div>
        {r?.kind==='Observations'&&<Observations key={r.rows.length} rows={r.rows} matches={matches} busy={busy} toggle={index=>{
          if(!matches)return;
          const next=matches.slice(), m=next[index];
          next[index]={...m,status:m.status==='ready'?'excluded':'ready'};
          patch(i,{matches:next,message:summary(next)});
        }}/>}
        {r&&'payload' in r&&<p>{r.pilot} · {r.hits} damage events · {r.trips} trips. Saves timestamps, damage and available travel routes to this pilot’s private EQM history.</p>}
        {r?.kind==='Resources'&&<p>{r.frames.length} samples · Opens on this device only, until you leave EQMCom.</p>}
        {r&&'summary' in r&&<><p>{r.title} · {r.summary}. Only this summary and pilot breakdown are saved in this browser. Mining settlements stay unchanged.</p>
          <details><summary>{r.rows.length} pilots</summary>{r.rows.map((p,k)=><p key={k}>{p.pilot} · {p.detail}</p>)}</details></>}
        {error&&<p role="alert">{error}</p>}
        {r&&<div className="eqmc-actions"><strong role="status">{message}</strong>
          {r.kind==='Observations'?<div className="eqmc-tabs">
            <button disabled={busy} onClick={()=>void run(i,true)}>Verify names</button>
            <button className="eqmc-open" disabled={busy||!ready} onClick={()=>void run(i)}>Import {ready||''} verified</button>
          </div>:<button className="eqmc-open" disabled={busy} onClick={()=>void run(i)}>
            {r.kind==='Resources'?'Open dashboard':'payload' in r?'Save to combat history':'Save summary here'}</button>}
        </div>}
      </section>;
    })}
    {!!history.length&&<section className="panel"><h3>Mining summaries on this device</h3>
      {history.map(({id,report:r})=><div className="eqmc-actions" key={id}><details>
        <summary>{r.title} · {r.summary}</summary>
        {r.rows.map((p,i)=><p key={i}>{p.pilot} · {p.detail}</p>)}</details>
        <button disabled={busy} onClick={()=>{if(window.confirm('Delete this saved summary from this device?'))void archive(userId,undefined,id).then(setHistory).catch(e=>setNotice(errorText(e)));}}><Trash2 size={15}/>Remove</button></div>)}
    </section>}
  </div>;
}
