import {useState} from "react";
import {EyeOff,Plus,ReceiptText,RefreshCw,X} from "lucide-react";
import {api} from "../../../lib/api";
import {BUILTIN_MARKET_HUBS,type MarketAppraisal} from "../../../types/market";
import {materialGroups,money,orderPreview,type Build,type Chain,type Draft,type Invoice} from "./invoice";
import type {Order} from "./ShipOrders";
import "./invoice.css";

function HullTotals({totals}:{totals:string[]}){
  if(!totals.length)return null;
  return <div className="inv-hulls">{totals.map((amount,i)=><div key={i}>
    <small>Hull #{i+1} · materials</small><strong>{money(amount)} ISK</strong></div>)}</div>;
}

function BuildCosts({builds}:{builds:Build[]}){
  if(!builds.length)return null;
  return <details className="inv-costs">
    <summary>Built components · {builds.length} included in materials</summary>
    <small>Input costs include subassemblies and batch rounding. These figures overlap and are shown for reference.</small>
    {builds.map(build=><div className="so-row" key={build.name}><span>{build.name} × {build.quantity.toLocaleString()}</span>
      <b>{build.total===null?"Pending":money(build.total)+" ISK"}</b></div>)}
  </details>;
}

function stamp(iso:string){
  return <time dateTime={iso}>{new Date(iso).toISOString().slice(0,16).replace("T"," ")} UTC</time>;
}

function SourceHeading({label,subtotal}:{label:string;subtotal:bigint|null}){
  return <div className="so-row inv-source">
    <strong>{label}</strong><b>{subtotal===null?"Awaiting prices":money(subtotal)+" ISK"}</b>
  </div>;
}

export function CustomerInvoice({invoice,order}:{invoice:Invoice;order:Pick<Order,"reference"|"quantity"|"hull">}){
  return <section className="inv inv-customer">
    <div className="so-row"><h3><ReceiptText size={18}/>Estimate</h3><span className="so-kicker">{order.reference}</span></div>
    <small>{order.quantity} × {order.hull} · Shared {stamp(invoice.shared_at)}</small>
    {materialGroups(invoice.lines).map(group=><section key={group.label} aria-label={group.label}>
      <SourceHeading {...group}/>
      {group.rows.map(({line,quantity,amount})=><div className="so-row inv-item" key={line.name}>
        <div>{line.name}<small>{quantity.toLocaleString()} × {money(line.unit)} ISK</small></div>
        <b>{money(amount!)}</b>
      </div>)}
    </section>)}
    <div className="so-row inv-sub"><span>Materials subtotal</span><strong>{money(invoice.materials)}</strong></div>
    <HullTotals totals={invoice.hull_totals}/>
    <BuildCosts builds={invoice.builds}/>
    {!!invoice.charges.length&&<div className="inv-heading">Other charges</div>}
    {invoice.charges.map((line,i)=><div key={i} className="so-row inv-item"><span>{line.name}</span><b>{money(line.total)}</b></div>)}
    <div className="so-row inv-total"><strong>Estimated total</strong><b>{money(invoice.total)} ISK</b></div>
  </section>;
}

type Props={
  chains:Chain[];order:Order;draft:Draft;shared:Invoice|null;
  busy:boolean;setBusy:(value:boolean)=>void;update:(draft:Draft)=>void;
  save:(quantities?:Record<number,number>,stock?:Record<number,number>)=>void;hide:()=>void;
};
type Basis="sell"|"buy"|"split";
const clean=(s:string)=>s.replace(/,/g,"").trim();

export function InvoiceEditor({chains,order,draft,shared,busy,setBusy,update,save,hide}:Props){
  const [hub,setHub]=useState("jita");
  const [basis,setBasis]=useState<Basis>("sell");
  const [feedback,message]=useState("");
  const bill=orderPreview(chains,draft);
  const {charges,prices}=draft;
  const targets=bill.lines.filter(l=>!l.rate?.price||l.rate.source);
  function change(next:Partial<Draft>){message("");update({...draft,...next});}
  async function appraise(){
    setBusy(true);
    const next={...prices};
    let count=0;
    const source=BUILTIN_MARKET_HUBS.find(h=>h.key===hub)!.label+" · "+basis;
    try{
      for(let offset=0;offset<targets.length;offset+=25){
        message("Appraising "+(offset+1)+"–"+Math.min(offset+25,targets.length)+" of "+targets.length+"…");
        const batch=targets.slice(offset,offset+25);
        const items=batch.map(({item,quantity})=>({item_name:item.name,quantity}));
        const result=await api<MarketAppraisal>("/manufacturing/appraise",{method:"POST",body:JSON.stringify({items,hub_keys:[hub]})});
        for(const {item} of batch){
          const quote=result.items.find(q=>q.matched&&q.type_id===item.id)?.hubs[hub]?.[basis];
          if(quote!=null&&Number.isFinite(quote)&&quote>0){
            next[item.id]={price:quote.toLocaleString("en-US",{useGrouping:false,minimumFractionDigits:2,maximumFractionDigits:2}),source};
            count++;
          }
        }
      }
      message(count+" of "+targets.length+" prices updated from "+source+"."+(count<targets.length?" Missing quotes left unchanged. Check each source.":""));
    }catch{
      message("Appraisal interrupted. "+count+" prices updated. Retry or enter prices manually.");
    }finally{
      if(count)update({...draft,prices:next});
      setBusy(false);
    }
  }
  function charge(index:number,patch:Partial<Draft["charges"][number]>){
    change({charges:charges.map((c,i)=>i===index?{...c,...patch}:c)});
  }
  return <fieldset className="inv inv-editor so-stack" disabled={busy}>
    <div className="so-row">
      <div><span className="so-kicker">Order {order.reference} · {order.quantity} × {order.hull}</span>
        <h2>Customer estimate</h2></div>
      <div className="so-tools">
        <label>Market hub<select value={hub} onChange={e=>setHub(e.target.value)}>
          {BUILTIN_MARKET_HUBS.map(h=><option key={h.key} value={h.key}>{h.label}</option>)}</select></label>
        <label>Price basis<select value={basis} onChange={e=>setBasis(e.target.value as Basis)}>
          <option value="sell">Lowest sell</option><option value="buy">Highest buy</option><option value="split">Buy/sell split</option>
        </select></label>
        <button onClick={appraise} disabled={!targets.length}><RefreshCw size={15}/>Pull appraisal</button>
      </div>
    </div>
    <small>Choose stock sources in the manufacturing chain. Only the quantities used are billed. Each item has one unit price across both sections. Manual prices stay fixed until cleared.</small>
    {feedback&&<small role="status">{feedback}</small>}
    <div>
      {materialGroups(bill.lines).map(group=><section key={group.label} aria-label={group.label}>
        <SourceHeading {...group}/>
        <div className="inv-line inv-label"><span>Materials & components</span><span>Quantity</span><span>ISK per unit</span><span>Amount (ISK)</span></div>
        {group.rows.map(({line:{item,rate},quantity,amount})=><div className="inv-line" key={item.id}>
          <div>{item.name}<small>{rate?.source||(rate?.price?"Manual":"Awaiting price")}</small></div>
          <span>× {quantity.toLocaleString()}</span>
          <input aria-label={item.name+" ISK per unit · "+group.label} placeholder="Unit price" inputMode="decimal" value={rate?.price??""} maxLength={22}
            onChange={e=>change({prices:{...prices,[item.id]:{price:clean(e.target.value),source:""}}})}/>
          <b>{amount===null?"—":money(amount)}</b>
        </div>)}
      </section>)}
      <div className="so-row inv-sub"><span>Materials subtotal</span><strong>{money(bill.materials)} ISK</strong></div>
    </div>
    <HullTotals totals={bill.hullTotals}/>
    <BuildCosts builds={bill.builds}/>
    <div className="so-row"><h3>Other charges</h3>
      <button disabled={charges.length>=20} onClick={()=>change({charges:[...charges,{label:"",amount:""}]})}><Plus size={15}/>Add charge</button>
    </div>
    <div className="inv-charges">{charges.map((c,i)=><div key={i}>
      <input placeholder="Description" aria-label={"Charge "+(i+1)+" description"} maxLength={80} value={c.label} onChange={e=>charge(i,{label:e.target.value})}/>
      <input placeholder="ISK" aria-label={"Charge "+(i+1)+" ISK"} inputMode="decimal" maxLength={22} value={c.amount} onChange={e=>charge(i,{amount:clean(e.target.value)})}/>
      <button aria-label={"Remove charge "+(i+1)} onClick={()=>change({charges:charges.filter((_,k)=>k!==i)})}><X size={15}/></button>
    </div>)}</div>
    <div className="so-row inv-total">
      <div><strong>{bill.ready?"Estimated total":"Partial estimate"}</strong><small>Includes {money(bill.extras)} ISK in other charges</small></div>
      <b>{money(bill.total)} ISK</b>
    </div>
    {bill.invalid?<p role="alert">Enter non-negative prices with up to 15 digits and two decimal places.</p>:
      bill.unnamed?<p role="alert">Give each priced charge a description.</p>:
      bill.unresolved?<p role="alert">Add missing recipes or switch those items to Buy.</p>:
      !!bill.missing&&<small>{bill.missing} unpriced. Pull an appraisal or enter unit prices before sharing. Enter 0 to waive a line.</small>}
    <div className="so-row">
      <div className="so-description">
        <strong>{shared?(shared.hidden?"Hidden estimate":"Customer estimate")+" · "+money(shared.total)+" ISK":"Private draft"}</strong>
        <small>{shared&&<>Saved {stamp(shared.shared_at)}. </>}{shared?.actual?.receipts.length?"Purchases lock this estimate. Draft edits stay private.":order.job?.token?"Share the estimate to update the customer link.":"Create a customer link above after saving to give access."} Blank amounts are omitted.</small>
      </div>
      <div className="so-tools">
        {shared&&<button onClick={hide}><EyeOff size={15}/>{shared.hidden?"Show estimate & purchases":"Hide estimate & purchases"}</button>}
        <button disabled={bill.invalid} onClick={()=>save()}>Save draft</button>
        <button className="so-gold" disabled={!bill.ready||!!shared?.actual?.receipts.length} onClick={()=>save(
          Object.fromEntries(bill.lines.map(l=>[l.item.id,l.quantity])),
          Object.fromEntries(bill.lines.filter(l=>l.on_hand).map(l=>[l.item.id,l.on_hand])))}>
          {shared?"Update customer estimate":"Save & share estimate"}</button>
      </div>
    </div>
  </fieldset>;
}
