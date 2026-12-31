import {useEffect,useState} from "react";
import {ArrowDown,ArrowUp,ArrowUpToLine,CheckCircle2,Clipboard,ExternalLink,Factory,Link2,RefreshCw,Ship} from "lucide-react";
import {api} from "../../../lib/api";
import type {Blueprint} from "../../../types/inventory";
import {OrderPlan} from "./OrderPlan";
import "./orders.css";

export type Order = {id:number;reference:string;status:string;product_id:number;hull:string;quantity:number;
  requester:string;contact:string;notes:string;created:string;revision:number;job:{id:number;token:string|null;project_count:number}|null};
type Desk = {token:string|null; paused:boolean; can_plan:boolean; orders:Order[]};
type Hull = {id:number;name:string;group:string};
const root="/ship-orders";
const message=(e:unknown)=>e instanceof Error?e.message:"Could not load ship orders.";
const stages=["queued","building","ready","delivered","cancelled"];
const closed=(o:Order)=>["delivered","cancelled"].includes(o.status);

export function PublicShipOrder({token}:{token:string}){
  const [ships,setShips]=useState<Hull[]>();
  const [query,search]=useState("");
  const [chosen,choose]=useState<Hull>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [receipt,setReceipt]=useState<{reference:string;quantity:number}>();
  useEffect(()=>{
    const ac=new AbortController();
    api<{ships:Hull[]}>(root+"/public/catalog",{method:"POST",body:JSON.stringify({token}),signal:ac.signal})
      .then(data=>{if(!ac.signal.aborted)setShips(data.ships);})
      .catch(()=>{if(!ac.signal.aborted)setError("This link is unavailable. Ask the builder for a current link.");});
    return ()=>ac.abort();
  },[token]);
  const term=query.trim().toLowerCase();
  const matches=ships?.filter(s=>(s.name+" "+s.group).toLowerCase().includes(term)).slice(0,20)??[];
  async function send(form:HTMLFormElement){
    if(!chosen||busy)return;
    const fields=Object.fromEntries(new FormData(form));
    const quantity=Number(fields.quantity);
    setError("");setBusy(true);
    try{
      const result=await api<{reference:string}>(root+"/public/request",{method:"POST",
        body:JSON.stringify({...fields,quantity,token,product_id:chosen.id})});
      setReceipt({...result,quantity});
    }catch(e){setError(message(e));}finally{setBusy(false);}
  }
  return <main className="so so-public">
    <section className="so-box">
      <header className="so-row"><span className="so-kicker"><Factory size={17}/> EVE Quartermaster · Industry</span><Ship size={27}/></header>
      {receipt?<div className="so-stack"><CheckCircle2 size={36}/><h1>Request received</h1>
        <p>{receipt.quantity} × {chosen?.name}</p><strong>Reference {receipt.reference}</strong>
        <p>Keep this reference for follow-up with your builder. The builder will confirm price and delivery.</p>
        <button onClick={()=>{setReceipt(undefined);choose(undefined);search("");}}>Request another ship</button></div>
      :<><h1>Order a Ship</h1><p>Request a hull from your coalition builder. Price and delivery are confirmed separately.</p>
      {!ships&&!error&&<p>Loading ship catalog…</p>}
      {ships&&(!ships.length?<p>The ship catalog is empty. Ask the builder to check the SDE import.</p>:
        <form className="so-stack" onSubmit={e=>{e.preventDefault();void send(e.currentTarget);}}>
          <fieldset disabled={busy} className="so-stack">
            <div className="so-pair"><label>Hull<input type="search" value={query} placeholder="Find a ship or class" required autoComplete="off"
              onChange={e=>{search(e.target.value);choose(undefined);}}/></label>
              <label>Quantity<input name="quantity" type="number" required min={1} max={100} defaultValue={1}/></label></div>
            {!chosen&&term&&<div className="so-options">{matches.map(s=><button type="button" key={s.id}
              onClick={()=>{choose(s);search(s.name);}}>{s.name}<small>{s.group}</small></button>)}
              {!matches.length&&<p>No matching hull. Check the ship name.</p>}</div>}
            {chosen&&<div className="so-selected"><Ship size={18}/>{chosen.name} · {chosen.group}</div>}
            <label>Pilot name<input name="requester" required maxLength={80} placeholder="Your EVE character" pattern=".*\S.*"/></label>
            <label>Preferred contact (optional)<input name="contact" maxLength={120} placeholder="Discord name or EVE mail"/></label>
            <label>Order notes (optional)<textarea rows={3} name="notes" maxLength={500} placeholder="Pickup location, requested date or other details"/></label>
            <small>Only the builder receives this request. No EQM account is required. Anyone with this link can submit a request.</small>
            <button className="so-gold" disabled={!chosen||busy} type="submit">{busy?"Submitting…":"Submit ship request"}</button>
          </fieldset>
        </form>)}</>}
      {error&&<p role="alert">{error}</p>}
    </section>
  </main>;
}

export function ShipOrders({orderId,blueprints,onMarket}:{orderId?:number;blueprints:Blueprint[];onMarket?:(text:string)=>void}){
  const [desk,setDesk]=useState<Desk>();
  const [history,setHistory]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [copied,setCopied]=useState(false);
  async function load(path="",method="GET",body?:unknown){
    setBusy(true);setError("");setCopied(false);
    try{setDesk(await api<Desk>(root+path,{method,body:body?JSON.stringify(body):undefined}));}
    catch(e){setError(message(e));}finally{setBusy(false);}
  }
  useEffect(()=>{if(!orderId)void load();},[orderId]);
  useEffect(()=>{
    if(orderId||busy||error)return;
    const timer=window.setInterval(()=>{if(!document.hidden)void load();},60000);
    return ()=>clearInterval(timer);
  },[orderId,busy,error]);
  const url=desk?.token?window.location.origin+window.location.pathname+"#order-a-ship/"+desk.token:"";
  const active=desk?.orders.filter(o=>!closed(o))??[];
  const rows=history?desk?.orders.filter(closed)??[]:active;
  function move(i:number,destination:number){
    const previous=active.map(o=>o.id),ids=[...previous];
    ids.splice(destination,0,...ids.splice(i,1));
    void load("/priority","PUT",{previous,ids});
  }
  if(orderId)return <OrderPlan key={orderId} orderId={orderId} blueprints={blueprints} onMarket={onMarket}
    exit={()=>{window.location.hash="ship-orders";}}/>;
  return <div className="so so-stack">
    <section className="so-box so-stack">
      <div className="so-row"><h3><Link2 size={18}/> Coalition order link</h3>
        <span className="so-state">{!url?"Private":desk?.paused?"Intake paused":"Accepting requests"}</span></div>
      <small>Anyone with the link can request a ship without signing in. Your queue, blueprints and inventory stay private. Verify the pilot before building.</small>
      {desk&&(!url?<button className="so-gold" disabled={busy} onClick={()=>load("/link/create","POST")}>Create public order link</button>:
        <div className="so-tools">
          <input aria-label="Public order link" readOnly value={url} onFocus={e=>e.target.select()}/>
          <button disabled={busy||desk.paused} className="so-gold" onClick={async()=>{
            try{await navigator.clipboard.writeText(url);setCopied(true);}catch{setError("Select the link and copy it manually.");}
          }}><Clipboard size={15}/>{copied?"Copied":"Copy link"}</button>
          {!desk.paused&&<a href={url} target="_blank" rel="noreferrer"><ExternalLink size={15}/>Preview</a>}
          <button disabled={busy} onClick={()=>load("/link/"+(desk.paused?"resume":"pause"),"POST")}>{desk.paused?"Resume":"Pause"}</button>
          <button disabled={busy} onClick={()=>{if(confirm("Replace the link? The old address will stop accepting orders immediately."))void load("/link/rotate","POST");}}>Replace link</button>
        </div>)}
    </section>
    <section className="so-box so-stack">
      <div className="so-row"><div className="so-tools">
        <button aria-pressed={!history} onClick={()=>setHistory(false)}>Build queue · {active.length}</button>
        <button aria-pressed={history} onClick={()=>setHistory(true)}>History</button>
      </div><button disabled={busy} onClick={()=>load()}><RefreshCw size={15}/>Refresh</button></div>
      {error&&<p role="alert">{error}</p>}
      {desk&&<small>{history?"Latest 100 delivered or cancelled requests. Reopen one to return it to the queue.":"Top priority first. Use the arrows to move an order. New requests appear at the end."}</small>}
      {desk&&!rows.length&&<p>{history?"No closed orders.":"No active requests. Share the link with coalition members to start your queue."}</p>}
      {rows.map((o,i)=><article key={o.id} className="so-order">
        {!history&&<div className="so-rank"><b>{String(i+1).padStart(2,"0")}</b>
          <button aria-label={"Move "+o.hull+" to top"} disabled={!i||busy} onClick={()=>move(i,0)}><ArrowUpToLine size={15}/></button>
          <button aria-label={"Move "+o.hull+" up"} disabled={!i||busy} onClick={()=>move(i,i-1)}><ArrowUp size={15}/></button>
          <button aria-label={"Move "+o.hull+" down"} disabled={i===rows.length-1||busy} onClick={()=>move(i,i+1)}><ArrowDown size={15}/></button>
        </div>}
        <div className="so-description"><h3>{o.quantity} × {o.hull}</h3><div>{o.requester}{o.contact&&" · "+o.contact}</div>
          <small>{o.reference} · {new Date(o.created).toISOString().slice(0,16).replace("T"," ")} UTC</small>
          {o.job&&<small className="so-kicker">Industry job #{o.job.id} · {o.job.token?"Customer link active":"Private"}</small>}
          {o.notes&&<p>{o.notes}</p>}</div>
        <div className="so-tools"><select disabled={busy} aria-label={o.hull+" status"} value={o.status}
          onChange={e=>load("/"+o.id+"/status","PUT",{status:e.target.value,revision:o.revision})}>
          {stages.map(s=><option key={s} value={s}>{s[0].toUpperCase()+s.slice(1)}</option>)}</select>
          {desk?.can_plan&&<button className="so-gold" disabled={busy} onClick={()=>{window.location.hash="ship-orders/"+o.id;}}><Factory size={16}/>{o.job?"Open job":"Plan build"}</button>}
        </div>
      </article>)}
      {desk&&!desk.can_plan&&<p>Manufacturing access is required for build plans.</p>}
    </section>
  </div>;
}
