import {useEffect, useState} from "react";
import {CheckCircle2, ChevronDown, Circle, ClipboardCheck, Eye, EyeOff} from "lucide-react";
import {api} from "../../../lib/api";
import type {Order} from "./ShipOrders";

export type ComponentLine = {name:string;quantity:number;completed_at:string|null;hull_number?:number;type_id?:number};
export type HullStage={stage:string;updated:string|null};
const stages={queued:"Queued",building:"Building",ready:"Finished",delivered:"Delivered"};
type BuilderLine = ComponentLine & {type_id:number};
type Checklist = {revision:number;visible:boolean|null;components:BuilderLine[];hulls:HullStage[]|null};
type Change = {type_id:number;complete:boolean;hull_number?:number}|{visible:boolean}|{hull_number:number;stage:string};

function completion(iso:string|null){
  return iso ? <time dateTime={iso}>{new Date(iso).toISOString().slice(0,19).replace("T"," ")} UTC</time> : "Pending";
}

export function ComponentList<T extends ComponentLine>({lines,toggle}:{lines:T[];toggle?:(item:T)=>void}){
  const done=lines.filter(line=>line.completed_at).length;
  return <section className="so-components">
    <header className="so-row">
      <h3>Hull components</h3><span aria-live="polite">{done} of {lines.length} complete</span>
    </header>
    <progress aria-label="Completed component types" max={lines.length||1} value={done}/>
    <ul>
      {lines.map(line=>{
        const content=<>
          {toggle?<input type="checkbox" aria-label={"Complete "+line.name} checked={!!line.completed_at}
            onChange={()=>toggle(line)}/>:line.completed_at?<CheckCircle2 aria-label="Complete" size={18}/>:<Circle size={18}/>}
          <span>{line.name} <b>× {line.quantity.toLocaleString()}</b></span>
          <small>{completion(line.completed_at)}</small>
        </>;
        return <li key={line.name} className={line.completed_at?"is-done":""}>
          {toggle?<label>{content}</label>:<div>{content}</div>}
        </li>;
      })}
    </ul>
  </section>;
}

export function HullProgress<T extends ComponentLine>({hulls,hull,lines,change}:{hulls:HullStage[];hull:string;lines?:T[];change?:(action:Change)=>void}){
  const finished=hulls.filter(h=>h.stage==="ready"||h.stage==="delivered").length;
  return <section className="so-stack so-hull-progress">
    <div className="so-row"><h3>Individual builds</h3><span className="so-kicker">{finished} of {hulls.length} finished</span></div>
    {hulls.map((h,i)=>{
      const title=hull+" #"+(i+1);
      const label=stages[h.stage as keyof typeof stages];
      return <article key={i}>
        <div className="so-row"><strong>{title}</strong>
          {change?<select aria-label={title+" progress"} value={h.stage} onChange={e=>change({hull_number:i+1,stage:e.target.value})}>
            {Object.entries(stages).map(([key,text])=><option key={key} value={key}>{text}</option>)}
          </select>:<span className="so-state">{label}</span>}
        </div>
        {h.updated&&<small>Updated {completion(h.updated)}</small>}
        {lines&&<ComponentList lines={lines.filter(l=>l.hull_number===i+1)}
          toggle={change?line=>change({type_id:line.type_id!,hull_number:i+1,complete:!line.completed_at}):undefined}/>}
      </article>;
    })}
  </section>;
}

type Props = {order:Order;onChange:(next:Order)=>void;locked?:boolean};
export function ComponentChecklist({order,onChange,locked}:Props){
  const [open,setOpen]=useState(false);
  const [data,setData]=useState<Checklist>();
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState("");
  const url="/ship-orders/"+order.id+"/components";
  const current=data?.revision===order.revision?data:undefined;
  useEffect(()=>{
    if(!open||current)return;
    const ac=new AbortController();
    setError("");
    api<Checklist>(url,{signal:ac.signal}).then(next=>{
      if(ac.signal.aborted)return;
      if(next.revision!==order.revision)setError("This order has changed. Refresh the order before checking off components.");
      else setData(next);
    }).catch(e=>{if(!ac.signal.aborted)setError(e.message);});
    return ()=>ac.abort();
  },[url,open,current,order.revision]);
  async function change(patch:Change){
    if(!current||saving||locked)return;
    setError("");setSaving(true);
    try{
      const next=await api<Checklist>(url,{method:"PUT",body:JSON.stringify({revision:current.revision,...patch})});
      setData(next);
      onChange({...order,revision:next.revision});
    }catch(e){setError(e instanceof Error?e.message:"Could not update the checklist.");}
    finally{setSaving(false);}
  }
  return <div className="so-checklist so-stack">
    <div className="so-row">
      <button type="button" disabled={saving} aria-expanded={open} onClick={()=>setOpen(!open)}>
        <ClipboardCheck size={16}/>Component checklist<ChevronDown size={15}/>
      </button>
      {open&&current&&<button type="button" disabled={saving||locked} onClick={()=>change({visible:!current.visible})}>
        {current.visible?<><EyeOff size={16}/>Hide from customer</>:<><Eye size={16}/>Show on customer link</>}
      </button>}
    </div>
    {open&&<>
      {error&&<p role="alert">{error}</p>}
      {!current&&!error&&<p role="status">Loading saved components…</p>}
      {current&&<>
        <small>{locked?"Save your plan changes before updating the checklist.":current.visible===null?
          "Checking the first component shares the full list, quantities and completion times on the customer link.":
          current.visible?"The customer link shows the full list. Uncheck a component to clear its completion time.":
          "Hidden from the customer. Checking components will keep this list private."}</small>
        <fieldset disabled={saving||locked}>
          {current.hulls?<><small>Each ship’s stage is visible on the link even when component lists are hidden.</small>
            <HullProgress hulls={current.hulls} hull={order.hull} lines={current.components} change={change}/></>:
            <ComponentList lines={current.components} toggle={line=>change({type_id:line.type_id,complete:!line.completed_at})}/>}
        </fieldset>
        <small>Mark each line when the full quantity is ready. Changes save immediately in EVE time (UTC). Order status is separate.</small>
      </>}
    </>}
  </div>;
}
