import {useState} from "react";
import {EyeOff,Plus,ReceiptText,RefreshCw,X} from "lucide-react";
import {api} from "../../../lib/api";
import {BUILTIN_MARKET_HUBS,type MarketAppraisal} from "../../../types/market";
import {cents,materialGroups,money,orderPreview,priceDifference,reconcilePurchases,type Build,type Chain,type Draft,type Invoice,type Rate} from "./invoice";
import type {Order} from "./ShipOrders";
import type {Material} from "../../manufacturing/buildPlanner";
import {materialChanges,quotedPreview} from "./invoice";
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

function PriceHeading(){
  return <div className="inv-line inv-label">
    <span>Material · quantity</span><span>Acquisition Cost</span><span>Market Price</span>
    <span>Charge to Customer</span><span>Line total</span>
  </div>;
}

type PaidRate={average:bigint;bought:number};
function paidRates(invoice:Invoice|null){
  const rates=new Map<string,PaidRate>();
  if(!invoice?.actual)return rates;
  for(const line of invoice.actual.lines){
    if(!line.bought)continue;
    const n=BigInt(line.bought);
    rates.set(invoice.lines[line.index].name,{bought:line.bought,average:(BigInt(line.paid)+n/2n)/n});
  }
  return rates;
}

type PriceProps={
  name:string;group:string;quantity:number;amount:bigint|null;unit:bigint|null;
  market:bigint|null;source?:string;cost:bigint|null;paid?:PaidRate;
  editor?:{rate:Rate;change:(patch:Partial<Rate>)=>void};
};

function PriceRow({name,group,quantity,amount,unit,market,source,cost,paid,editor}:PriceProps){
  const stock=group==="On hand";
  const costKey=stock?"stock_cost":"purchase_cost";
  const difference=priceDifference(unit,market);
  const [cleared,setCleared]=useState(false);
  const label=(field:string)=>name+" "+field+" · "+group;
  return <div className="inv-line">
    <div>{name}<small>× {quantity.toLocaleString()}</small></div>
    <div data-label="Acquisition Cost">
      {paid?<>{money(paid.average)}<small>Avg. · {paid.bought.toLocaleString()} bought</small></>:
        editor?<input aria-label={label("Acquisition Cost")} inputMode="decimal" maxLength={22}
          placeholder={stock&&unit!==null?money(unit):"Optional"} value={editor.rate[costKey]??""}
          onChange={e=>editor.change({[costKey]:clean(e.target.value)})}/>:
        cost!==null?money(cost):stock&&unit!==null?money(unit):"—"}
      {!paid&&stock&&cost===null&&unit!==null&&<small>Quoted rate</small>}
      {!paid&&!stock&&cost!==null&&<small>Planned</small>}
    </div>
    <div data-label="Market Price">
      {market===null?"—":money(market)}
      {market!==null&&source&&<small>{source}</small>}
    </div>
    <div data-label="Charge to Customer">
      {editor?<><input aria-label={label("Charge to Customer")} placeholder="Unit price" inputMode="decimal"
        value={cleared?"":editor.rate.price||editor.rate.market||""} maxLength={22}
        onFocus={e=>e.currentTarget.select()} onBlur={()=>setCleared(false)}
        onChange={e=>{const price=clean(e.target.value);setCleared(!price);editor.change({price});}}/>
        {editor.rate.price&&market!==null&&<button className="inv-reset" aria-label={label("Use market")}
          onClick={()=>editor.change({price:""})}>Use market</button>}</>:money(unit!)}
      {difference&&<small className={unit!<market!?"inv-discount":unit!>market!?"inv-over":""}>{difference}</small>}
    </div>
    <b data-label="Line total">{amount===null?"—":money(amount)}</b>
  </div>;
}

export function CustomerInvoice({invoice,order}:{invoice:Invoice;order:Pick<Order,"reference"|"quantity"|"hull">}){
  const paid=paidRates(invoice);
  return <section className="inv inv-customer">
    <div className="so-row"><h3><ReceiptText size={18}/>Estimate</h3><span className="so-kicker">{order.reference}</span></div>
    <small>{order.quantity} × {order.hull} · Shared {stamp(invoice.shared_at)} · Prices in ISK per unit</small>
    {materialGroups(invoice.lines).map(group=><section key={group.label} aria-label={group.label}>
      <SourceHeading {...group}/>
      <PriceHeading/>
      {group.rows.map(({line,quantity,amount})=>{
        const cost=group.label==="On hand"?line.stock_cost:line.purchase_cost;
        return <PriceRow key={line.name} name={line.name} group={group.label} quantity={quantity} amount={amount}
          unit={BigInt(line.unit)} market={line.market?BigInt(line.market):null} source={line.benchmark}
          cost={cost?BigInt(cost):null} paid={group.label==="To buy"?paid.get(line.name):undefined}/>;
      })}
    </section>)}
    <div className="so-row inv-sub"><span>Materials subtotal</span><strong>{money(invoice.materials)}</strong></div>
    <Breakdown hulls={invoice.hull_totals} builds={invoice.builds} at={invoice.breakdown_at}/>
    {!!invoice.charges.length&&<div className="inv-heading">Other charges</div>}
    {invoice.charges.map((line,i)=><div key={i} className="so-row inv-item"><span>{line.name}</span><b>{money(line.total)}</b></div>)}
    <div className="so-row inv-total"><strong>Estimated total</strong><b>{money(invoice.total)} ISK</b></div>
  </section>;
}

function Breakdown({hulls,builds,at}:{hulls:string[];builds:Build[];at?:string}){
  const detail=<><HullTotals totals={hulls}/><BuildCosts builds={builds}/></>;
  if(!at||(!hulls.length&&!builds.length))return detail;
  return <details className="inv-costs"><summary>Historical breakdown · {stamp(at)}</summary>
    <small>These original hull and build figures predate the price revision. Only the material lines above and other charges determine this estimate.</small>
    {detail}</details>;
}

function QuoteChanges({shared,bill}:{shared:Invoice;bill:ReturnType<typeof orderPreview>}){
  const previous=new Map(shared.lines.map(line=>[line.name,line]));
  const rows=bill.lines.flatMap(line=>{
    const old=previous.get(line.item.name);
    previous.delete(line.item.name);
    if(line.total===null)return [];
    const difference=line.total-BigInt(old?.total??"0");
    const price=line.unit===null?"—":money(line.unit);
    if(!difference&&old&&old.quantity===line.quantity)return [];
    return [{name:line.item.name,difference,
      note:(old?old.quantity.toLocaleString()+" × "+money(old.unit):"New")+" → "+line.quantity.toLocaleString()+" × "+price}];
  });
  for(const old of previous.values())rows.push({name:old.name,difference:-BigInt(old.total),note:"Removed"});
  const fees=bill.extras-(BigInt(shared.total)-BigInt(shared.materials));
  if(fees)rows.push({name:"Other charges",difference:fees,note:"Combined fees"});
  if(!rows.length)return null;
  const abs=(value:bigint)=>value<0n?-value:value;
  rows.sort((a,b)=>abs(a.difference)>abs(b.difference)?-1:abs(a.difference)<abs(b.difference)?1:0);
  return <details className="inv-delta">
    <summary>Compare with shared estimate · {rows.length} {rows.length===1?"change":"changes"}</summary>
    <small>Quantity × charge per unit, before → after. Largest changes first.</small>
    {rows.map((row,i)=><div key={i} className="so-row inv-item">
      <div>{row.name}<small>{row.note}</small></div>
      <strong>{row.difference<0n?"−":row.difference>0n?"+":""}{money(abs(row.difference))} ISK</strong>
    </div>)}
  </details>;
}

type Props={
  items:Material[];
  chains:Chain[];order:Order;draft:Draft;shared:Invoice|null;
  busy:boolean;setBusy:(value:boolean)=>void;update:(draft:Draft)=>void;
  save:(quantities?:Record<number,number>,stock?:Record<number,number>,keep?:boolean)=>void;hide:()=>void;
};
type Basis="sell"|"buy"|"split";
const clean=(s:string)=>s.replace(/,/g,"").trim();

export function InvoiceEditor({chains,items,order,draft,shared,busy,setBusy,update,save,hide}:Props){
  const [hub,setHub]=useState("jita");
  const [basis,setBasis]=useState<Basis>("sell");
  const [feedback,message]=useState("");
  const [rebuild,setRebuild]=useState(false);
  const live=orderPreview(chains,draft);
  const quoted=quotedPreview(shared,items,draft,live);
  const keeping=!!quoted&&!rebuild;
  const bill=keeping?quoted:live;
  const planRevision=reconcilePurchases(live.lines,shared);
  const changes=shared?.actual?materialChanges(shared,planRevision.lines):[];
  const historical=keeping&&shared?(shared.breakdown_at??(bill.lines.some((l,i)=>l.unit!==BigInt(shared.lines[i].unit))?shared.shared_at:undefined)):undefined;
  const delta=shared&&bill.ready?bill.total-BigInt(shared.total):null;
  const revision=reconcilePurchases(bill.lines,shared);
  const {charges,prices}=draft;
  const targets=bill.lines;
  const paid=paidRates(shared);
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
        for(const {item,rate} of batch){
          const quote=result.items.find(q=>q.matched&&q.type_id===item.id)?.hubs[hub]?.[basis];
          if(quote!=null&&Number.isFinite(quote)&&quote>0){
            const market=quote.toLocaleString("en-US",{useGrouping:false,minimumFractionDigits:2,maximumFractionDigits:2});
            if(!cents(market))continue;
            next[item.id]={...rate,market,source};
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
    {shared?.actual&&<div className="inv-basis so-stack">
      <label>Estimate materials<select value={keeping?"quoted":"plan"} onChange={e=>setRebuild(e.target.value==="plan")}>
        <option value="quoted" disabled={!quoted}>Keep quoted quantities and stock · {shared.lines.length} lines</option>
        <option value="plan">Rebuild from current plan and stock · {live.lines.length} lines</option>
      </select></label>
      <small>{keeping?"Update prices and fees without replacing the quoted materials. Finished components in your hangar won’t remove their inputs.":"The current manufacturing plan and hangar stock will replace the quoted quantities."}</small>
      {!quoted&&<p role="alert">The saved material names cannot all be matched to this recipe. Check the changes before updating.</p>}
      {!!changes.length&&<details><summary>Current plan differs from the quote · {changes.length} material {changes.length===1?"change":"changes"}</summary>
        <small>Quoted quantity → current plan. Stock and build choices can change which inputs appear.</small>
        {changes.map(line=><div key={line}>{line}</div>)}
      </details>}
      {keeping&&planRevision.conflict&&<small>Quoted quantities cover your receipts. Rebuilding would leave some purchases uncovered.</small>}
      {keeping&&planRevision.conflict&&<details><summary>Purchases affected by rebuilding</summary><small>{planRevision.conflict}</small></details>}
    </div>}
    <small>Prices are in ISK per unit. Customer charges follow the appraisal for each item across both sections. Choose Use market to clear an override. All three prices appear on the customer link when shared.</small>
    <small>Blank stock costs use the quoted charge. Confirmed purchases show the average paid per unit and replace planned costs.</small>
    {feedback&&<small role="status">{feedback}</small>}
    <div>
      {materialGroups(revision.lines).map(group=><section key={group.label} aria-label={group.label}>
        <SourceHeading {...group}/>
        <PriceHeading/>
        {group.rows.map(({line:{item,rate,unit},quantity,amount})=><PriceRow key={item.id}
          name={item.name} group={group.label} quantity={quantity} amount={amount} unit={unit}
          source={rate.source} market={cents(rate.market)} cost={cents((group.label==="On hand"?rate.stock_cost:rate.purchase_cost)??"")}
          paid={group.label==="To buy"?paid.get(item.name):undefined}
          editor={{rate,change:patch=>change({prices:{...prices,[item.id]:{...rate,...patch}}})}}/>)}
      </section>)}
      <div className="so-row inv-sub"><span>Materials subtotal</span><strong>{money(bill.materials)} ISK</strong></div>
    </div>
    <Breakdown hulls={bill.hullTotals} builds={bill.builds} at={historical}/>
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
    {delta!==null&&<div className="so-row inv-comparison">
      <span>{keeping?"Keeping quoted materials":"Using current plan"} · {bill.lines.length} lines</span>
      <strong>{delta===0n?"Matches the shared estimate":money(delta<0n?-delta:delta)+" ISK "+(delta<0n?"below":"above")+" the shared estimate"}</strong>
    </div>}
    {shared&&bill.ready&&<QuoteChanges shared={shared} bill={bill}/>}
    {revision.conflict&&<div role="alert">{revision.conflict}You can still save a private draft.
      {quoted&&<button onClick={()=>setRebuild(false)}>Keep quoted quantities</button>}
    </div>}
    <div className="so-row">
      <div className="so-description">
        <strong>{shared?(shared.hidden?"Hidden estimate":"Customer estimate")+" · "+money(shared.total)+" ISK":"Private draft"}</strong>
        <small>{shared&&<>Saved {stamp(shared.shared_at)}. </>}{shared?.hidden?"Updating keeps the estimate hidden.":order.job?.token?"Share the estimate to update the customer link.":"Create a customer link above after saving to give access."}</small>
        {!!revision.receipts&&<small>Updates keep all purchase records and screenshots. {revision.overlaps>0&&"Stock already covered by purchases is counted once."}</small>}
      </div>
      <div className="so-tools">
        {shared&&<button onClick={hide}><EyeOff size={15}/>{shared.hidden?"Show estimate & purchases":"Hide estimate & purchases"}</button>}
        <button disabled={bill.invalid} onClick={()=>save()}>Save draft</button>
        <button className="so-gold" disabled={!bill.ready||!!revision.conflict} onClick={()=>save(
          Object.fromEntries(bill.lines.map(l=>[l.item.id,l.quantity])),
          Object.fromEntries(bill.lines.filter(l=>l.on_hand).map(l=>[l.item.id,l.on_hand])),keeping)}>
          {shared?"Update customer estimate":"Save & share estimate"}</button>
      </div>
    </div>
  </fieldset>;
}
