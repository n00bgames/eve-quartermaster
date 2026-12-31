import {useEffect, useState} from "react";
import {Check, Clipboard, ExternalLink, Factory, Link2, RefreshCw, Ship} from "lucide-react";
import {api} from "../../../lib/api";
import type {Order} from "./ShipOrders";
import {ProjectFrame,ProjectPicker,type Project} from "./LinkedProjects";
import {ComponentChecklist,ComponentList,HullProgress,type ComponentLine,type HullStage} from "./ComponentChecklist";
import {CustomerInvoice} from "./ShipInvoice";
import {PurchasePanel} from "./ShipPurchases";
import type {Invoice} from "./invoice";

const root = "/ship-orders";
const progress = ["queued", "building", "ready", "delivered"];
const labels:Record<string,string> = {queued:"Queued",building:"Building",ready:"Ready",delivered:"Delivered",cancelled:"Cancelled"};
const description:Record<string,string> = {
  queued:"Your builder has saved your plan. Construction is pending.",
  building:"Your builder has started work on your order.",
  ready:"Your order is ready. Contact your builder to arrange pickup.",
  delivered:"Your builder has marked this order as delivered.",
  cancelled:"Your builder has cancelled this order. Contact them with your reference for details."
};
type Tracking = Pick<Order,"reference"|"requester"|"hull"|"quantity"|"status"> & {projects?:Project[];components?:ComponentLine[];invoice?:Invoice;hulls?:HullStage[]};
const errorText = (e:unknown) => e instanceof Error ? e.message : "Could not update the job.";

export function CustomerJob({token}:{token:string}){
  const [job,setJob] = useState<Tracking>();
  const [error,setError] = useState("");
  const [refresh,setRefresh] = useState(0);
  const [busy,setBusy] = useState(true);
  useEffect(()=>{
    const ac = new AbortController();
    let pending = false;
    async function read(){
      if(pending)return;
      pending=true;
      setBusy(true);
      try {
        const current = await api<Tracking>(root+"/public/tracking", {
          method:"POST",body:JSON.stringify({token}),signal:ac.signal,cache:"no-store"
        });
        if(!ac.signal.aborted){setJob(current);setError("");}
      } catch {
        if(!ac.signal.aborted){
          setJob(undefined);
          setError("This job is unavailable. Try again or ask your builder for a current link.");
        }
      } finally {
        pending=false;
        if(!ac.signal.aborted)setBusy(false);
      }
    }
    const visible=()=>{if(!document.hidden)void read();};
    void read();
    const timer=window.setInterval(visible,60000);
    document.addEventListener("visibilitychange",visible);
    return ()=>{ac.abort();clearInterval(timer);document.removeEventListener("visibilitychange",visible);};
  },[token,refresh]);
  return <main className="so so-public">
    <section className="so-box so-tracker">
      <header className="so-row"><span className="so-kicker"><Factory size={17}/> EVE Quartermaster · Ship order</span><Ship size={26}/></header>
      {job && <div className="so-stack" aria-live="polite">
        <div><p>For {job.requester}</p><h1>{job.quantity} × {job.hull}</h1>
          <small>Order reference · {job.reference}</small></div>
        {job.status!=="cancelled" && <ol className="so-progress" aria-label="Order progress">
          {progress.map((stage,index)=>{
            const done=index<progress.indexOf(job.status);
            return <li key={stage} className={done?"done":""} aria-current={stage===job.status?"step":undefined}>
              <b>{done?<Check size={16}/>:index+1}</b>{labels[stage]}</li>;
          })}
        </ol>}
        <div className="so-update"><h2>{labels[job.status]}</h2><p>{description[job.status]}</p></div>
        {job.hulls?<HullProgress hulls={job.hulls} hull={job.hull} lines={job.components}/>:
          !!job.components?.length&&<ComponentList lines={job.components}/>}
        {!!job.projects?.length&&<ProjectFrame projects={job.projects}/>}
        {job.invoice&&<CustomerInvoice invoice={job.invoice} order={job}/>}
        {job.invoice?.actual&&<PurchasePanel invoice={job.invoice} token={token}/>}
      </div>}
      {error && <p role="alert">{error}</p>}
      <footer className="so-row"><small>Updated by the builder · Checks every minute</small>
        <button disabled={busy} onClick={()=>setRefresh(n=>n+1)}><RefreshCw size={15}/>{busy?"Checking…":"Refresh"}</button>
      </footer>
    </section>
  </main>;
}

type AccessProps = {order:Order;onChange:(order:Order)=>void;disabled?:boolean;planChanged?:boolean};
export function JobAccess({order,onChange,disabled,planChanged}:AccessProps){
  const [busy,setBusy]=useState(false);
  const [copied,setCopied]=useState("");
  const [error,setError]=useState("");
  if(!order.job)return null;
  const token=order.job.token;
  const link=window.location.origin+window.location.pathname+"#ship-job/"+token;
  async function change(action:"create"|"rotate"|"revoke"){
    if(action!=="create"&&!confirm(action==="rotate"?"Replace this customer link? The old link will stop working.":"Stop sharing this job? The customer link will stop working."))return;
    setBusy(true);setError("");setCopied("");
    try{
      onChange(await api<Order>(root+"/"+order.id+"/tracking/"+action,{
        method:"POST",body:JSON.stringify({revision:order.revision})
      }));
    }catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  return <fieldset disabled={busy||disabled} className="so-stack so-access">
    <div className="so-row">
      <div className="so-description"><strong><Link2 size={15}/> {token?"Customer link active":"Private job"}</strong>
        <small>Anyone with this link can see the pilot name, hulls, quantity, reference, progress, selected Industry jobs and any shared checklist, estimate, purchases and screenshots. Only share it with your customer.</small>
      </div>
      {!token && <button onClick={()=>change("create")}>Create customer link</button>}
    </div>
    {token && <div className="so-tools">
      <input aria-label="Customer job link" readOnly value={link} onFocus={e=>e.target.select()}/>
      <button className="so-gold" onClick={async()=>{
        try{await navigator.clipboard.writeText(link);setCopied(link);setError("");}
        catch{setError("Select the customer link and copy it manually.");}
      }}><Clipboard size={15}/>{copied===link?"Copied":"Copy customer link"}</button>
      <a href={link} target="_blank" rel="noreferrer"><ExternalLink size={15}/>Preview</a>
      <button onClick={()=>change("rotate")}>Replace link</button>
      <button onClick={()=>change("revoke")}>Revoke link</button>
    </div>}
    {error&&<p role="alert">{error}</p>}
    <ComponentChecklist order={order} onChange={onChange} locked={planChanged}/>
    <ProjectPicker order={order} onChange={onChange}/>
  </fieldset>;
}

export function IndustryJobs(){
  const [jobs,setJobs]=useState<Order[]>([]);
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState("");
  const [filter,setFilter]=useState("");
  const [limit,setLimit]=useState(5);
  const [expanded,setExpanded]=useState<number>();
  async function load(order?:Order,status?:string){
    setBusy(true);setError("");
    try{
      if(order)await api(root+"/"+order.id+"/status",{method:"PUT",body:JSON.stringify({revision:order.revision,status})});
      setJobs(await api<Order[]>(root+"/jobs"));
    }catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  useEffect(()=>{void load();},[]);
  const matches=jobs.filter(o=>[o.hull,o.requester,o.reference].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
  return <div className="so">
    <section className="so-box so-stack so-jobs">
      <header className="so-row">
        <div className="so-description"><h3><Factory size={18}/> Ship jobs · {jobs.length}</h3>
          <small>Active builds and shared history. Save a ship plan to create a job. Status changes appear on the customer's link.</small>
        </div>
        <div className="so-tools">
          {jobs.length>1&&<input aria-label="Filter jobs" placeholder="Pilot, hull or reference" value={filter} onChange={e=>{setFilter(e.target.value);setLimit(5);}}/>}
          <button disabled={busy} onClick={()=>load()}><RefreshCw size={15}/>Refresh</button>
        </div>
      </header>
      {error&&<p role="alert">{error}</p>}
      {jobs.length>0&&!matches.length&&<p>No matching jobs.</p>}
      {matches.slice(0,limit).map(o=><article key={o.id} className="so-stack so-job">
        <div className="so-row">
          <div className="so-description"><span className="so-kicker">Job #{o.job?.id} · {o.reference}</span>
            <h2>{o.quantity} × {o.hull}</h2><span>{o.requester}</span></div>
          <div className="so-tools">
            <select aria-label={o.hull+" job status"} disabled={busy} value={o.status} onChange={e=>load(o,e.target.value)}>
              {Object.entries(labels).map(([key,name])=><option key={key} value={key}>{name}</option>)}
            </select>
            {jobs.length>1&&<button aria-expanded={expanded===o.id} onClick={()=>setExpanded(expanded===o.id?undefined:o.id)}>
              <Link2 size={15}/>{o.job?.token?"Manage link":"Share job"}
            </button>}
            <a className="so-gold" href={"#ship-orders/"+o.id}>Open plan</a>
          </div>
        </div>
        {(jobs.length===1||expanded===o.id)&&<JobAccess order={o} disabled={busy} onChange={updated=>setJobs(list=>list.map(row=>row.id===updated.id?updated:row)
          .filter(row=>row.job?.token||!["delivered","cancelled"].includes(row.status)))}/>}
      </article>)}
      {matches.length>limit&&<button onClick={()=>setLimit(n=>n+10)}>Show more jobs · {matches.length-limit} remaining</button>}
    </section>
  </div>;
}
