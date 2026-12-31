import {useEffect,useState} from "react";
import {ListChecks,RefreshCw} from "lucide-react";
import {api} from "../../../lib/api";
import type {Order} from "./ShipOrders";

export type Project = {product:string;activity:string;runs:number;status:string;end:string|null;synced:string};
type Option = Project & {id:string;installer:string|null;selected:boolean};
type Options = {jobs:Option[];revision:number;warnings:string[];unavailable:number};
const timestamp = (s:string|null)=>s ? new Date(s).toISOString().slice(0,16).replace("T"," ")+" UTC" : "Unknown";
const timing = (p:Project)=>p.status==="paused"?"Paused":p.status==="cancelled"?"Cancelled":
  (["delivered","ready"].includes(p.status)?"Finished ":"Ends ")+timestamp(p.end);

// The sandbox receives only the rendered public rows. It has no scripts, credentials or link token.
function text(value:string){
  const span=document.createElement("span");
  span.textContent=value;
  return span.innerHTML;
}

export function ProjectFrame({projects}:{projects:Project[]}){
  const rows=projects.map(p=>`<article>
    <header><strong>${text(p.product)}</strong><b>${text(p.status)}</b></header>
    <div>${text(p.activity)} · ${text(p.runs.toLocaleString())} ${p.runs===1?"run":"runs"}</div>
    <div>${text(timing(p))}</div>
    <small>Last sync · ${text(timestamp(p.synced))}</small>
  </article>`).join("");
  const html=`<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <style>
      body{margin:0;color:#f1f4f8;background:#10151c;font:14px/1.55 system-ui,sans-serif;color-scheme:dark}
      article{padding:13px 16px;overflow-wrap:anywhere}
      article+article{border-top:1px solid #334150}
      header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:5px;margin-bottom:3px}
      strong{font-size:16px}b{color:#edbd59;background:#2c281f;border-radius:5px;padding:2px 9px;font-size:13px;text-transform:capitalize}
      small{color:#adb9c8;font-size:12px}div{color:#d8e2ea}
    </style></head><body>${rows}</body></html>`;
  return <div className="so-project-frame">
    <h3>Industry jobs · {projects.length}</h3>
    <iframe title="Selected Industry jobs" sandbox="" referrerPolicy="no-referrer" srcDoc={html}
      style={{height:Math.min(430,projects.length*132)}}/>
    <small>Selected by your builder. Times and statuses reflect the last EVE sync.</small>
  </div>;
}

type Props={order:Order;onChange:(next:Order)=>void};
export function ProjectPicker({order,onChange}:Props){
  const [open,setOpen]=useState(false);
  const [choices,setChoices]=useState<Options>();
  const [selected,setSelected]=useState<string[]>([]);
  const [query,setQuery]=useState("");
  const [onlySelected,setOnlySelected]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [reload,refresh]=useState(0);
  const path="/ship-orders/"+order.id+"/projects";
  useEffect(()=>{
    if(!open)return;
    const ac=new AbortController();
    setBusy(true);setError("");setChoices(undefined);
    api<Options>(path,{signal:ac.signal}).then(data=>{
      if(ac.signal.aborted)return;
      setChoices(data);setSelected(data.jobs.filter(j=>j.selected).map(j=>j.id));
    }).catch(e=>{if(!ac.signal.aborted)setError(e.message);})
      .finally(()=>{if(!ac.signal.aborted)setBusy(false);});
    return ()=>ac.abort();
  },[open,path,reload]);
  async function save(){
    if(!choices)return;
    setBusy(true);setError("");
    try{
      const next=await api<Order>(path,{method:"PUT",body:JSON.stringify({revision:choices.revision,ids:selected})});
      onChange(next);setOpen(false);setQuery("");setOnlySelected(false);
    }catch(e){setError(e instanceof Error?e.message:"Could not save the selected jobs.");}
    finally{setBusy(false);}
  }
  const visible=choices?.jobs.filter(p=>(!onlySelected||selected.includes(p.id))&&
    [p.product,p.activity,p.status,p.installer,p.id].join(" ").toLowerCase().includes(query.trim().toLowerCase()))??[];
  return <div className="so-stack so-picker">
    <div className="so-row">
      <button type="button" aria-expanded={open} disabled={busy} onClick={()=>setOpen(!open)}>
        <ListChecks size={16}/>{open?"Close job picker":"Select Industry jobs · "+(order.job?.project_count??0)}
      </button>
      {open&&<button disabled={busy} onClick={()=>refresh(n=>n+1)}><RefreshCw size={15}/>Reload synced jobs</button>}
    </div>
    {open&&<>
      <small>Choose active jobs or jobs finished in the last 30 days. Missing a build? Use Research Projects → Sync all projects, then reload here. Customers see the product, activity, runs, status and timing. Installer names, job IDs, facilities and costs stay private.</small>
      {error&&<p role="alert">{error}</p>}
      {busy&&!choices&&<p role="status">Loading synced jobs…</p>}
      {choices&&choices.revision!==order.revision&&<p role="alert">This order changed. Reopen the job before selecting builds.</p>}
      {choices&&<fieldset disabled={busy||choices.revision!==order.revision} className="so-stack">
        {choices.warnings.map(w=><small key={w} role="alert">{w}</small>)}
        {choices.unavailable>0&&<p role="alert">{choices.unavailable} unavailable jobs are hidden. Saving removes them.</p>}
        <div className="so-tools">
          <input type="search" className="so-grow" aria-label="Find synced jobs" placeholder="Search product, installer, status or job ID" value={query} onChange={e=>setQuery(e.target.value)}/>
          <button aria-pressed={onlySelected} onClick={()=>setOnlySelected(!onlySelected)}>Selected only · {selected.length}</button>
          <button disabled={!selected.length} onClick={()=>setSelected([])}>Clear selection</button>
        </div>
        <div className="so-project-list">
          {!visible.length&&<p>No matching jobs. Check the search and the latest Industry sync.</p>}
          {visible.map(p=><label key={p.id}>
            <input type="checkbox" checked={selected.includes(p.id)}
              onChange={e=>setSelected(e.target.checked?[...selected,p.id]:selected.filter(id=>id!==p.id))}/>
            <span><strong>{p.product}</strong><small>{p.activity} · {p.runs.toLocaleString()} runs · {p.installer||"Unknown installer"} · #{p.id}</small></span>
            <span><b>{p.status}</b><small>{timing(p)}</small></span>
          </label>)}
        </div>
        <div className="so-row">
          <small>{selected.length} / 250 selected · {order.job?.token?"Saving updates the existing customer link.":"These jobs will appear when you create a link."}</small>
          <button className="so-gold" disabled={selected.length>250} onClick={save}>Save selected jobs</button>
        </div>
      </fieldset>}
    </>}
  </div>;
}
