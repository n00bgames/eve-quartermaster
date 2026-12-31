import {useRef,useState} from "react";
import {ImagePlus,Plus,ReceiptText,X} from "lucide-react";
import {api} from "../../../lib/api";
import {cents,money,type Invoice,type Actual,type Receipt} from "./invoice";
import type {Order} from "./ShipOrders";

type Owner={order:Order;busy:boolean;setBusy:(value:boolean)=>void;changed:(revision:number,next:Invoice)=>void};
type Props={invoice:Invoice;owner?:Owner;token?:string};
type Entry={index:number;quantity:string;paid:string};
const clean=(value:string)=>value.trim().replace(/,/g,"");
const errorText=(e:unknown)=>e instanceof Error?e.message:"Could not update purchases.";
const blank=():Entry=>({index:-1,quantity:"",paid:""});
const isk=(n:string|bigint)=>money(n)+" ISK";
const sum=(rows:Receipt["lines"])=>rows.reduce((n,l)=>n+BigInt(l.paid),0n);

async function change(owner:Owner,suffix:string,body:object){
  const result=await api<{revision:number;shared:Invoice}>("/ship-orders/"+owner.order.id+"/purchases"+suffix,{
    method:suffix?"DELETE":"POST",body:JSON.stringify({...body,revision:owner.order.revision})
  });
  owner.changed(result.revision,result.shared);
}

function PurchaseForm({invoice,actual,owner}:{invoice:Invoice;actual:Actual;owner:Owner}){
  const [entries,setEntries]=useState<Entry[]>([blank()]);
  const [image,setImage]=useState("");
  const [error,setError]=useState("");
  const [progress,setProgress]=useState("");
  const [working,setWorking]=useState(false);
  const open=actual.lines.filter(l=>l.required>l.bought);
  const remaining=new Map(open.map(l=>[l.index,l.required-l.bought]));
  const rows=entries.map(e=>{
    const quantity=Number(e.quantity),left=remaining.get(e.index)??0;
    const amount=cents(e.paid);
    const valid=/^\d+$/.test(e.quantity)&&quantity>0&&quantity<=left&&amount!==null;
    remaining.set(e.index,left-quantity);
    return {quantity,index:e.index,amount,valid,paid:e.paid};
  });
  const valid=rows.length>0&&rows.every(row=>row.valid);
  const total=rows.reduce((n,row)=>n+(row.amount??0n),0n);
  const update=(i:number,patch:Partial<Entry>)=>setEntries(entries.map((e,k)=>i===k?{...e,...patch}:e));
  async function attach(file:File){
    setError("");setProgress("");setImage("");
    if(!["image/png","image/jpeg","image/webp"].includes(file.type)||file.size>5*1024*1024){
      setError("Choose a PNG, JPEG or WebP screenshot up to 5 MB.");return;
    }
    setWorking(true);
    try{
      const url=await new Promise<string>((resolve,reject)=>{
        const reader=new FileReader();
        reader.onload=()=>resolve(String(reader.result));
        reader.onerror=()=>reject(Error("Could not load the screenshot."));
        reader.readAsDataURL(file);
      });
      const picture=new Image();
      picture.src=url;await picture.decode();
      if(picture.naturalWidth*picture.naturalHeight>20000000)throw Error("Crop the screenshot to 20 megapixels or less.");
      setImage(url);
    }catch{setError("Check the image format and crop the screenshot to 20 megapixels or less.");}
    finally{setWorking(false);}
  }
  async function scan(){
    setWorking(true);setError("");setProgress("Reading the wallet locally…");
    try{
      const {startOCR,readWallet}=await import("../../manufacturing/walletOCR");
      const {validate}=await import("../../manufacturing/marketPurchases");
      const worker=await startOCR(setProgress);
      try{
        const trades=await readWallet(worker,image);
        const found:Entry[]=[];
        for(const trade of trades){
          if(!trade.selected)continue;
          const purchase=validate(trade);
          if(typeof purchase==="string")continue;
          const match=open.find(l=>invoice.lines[l.index].name.toLowerCase()===purchase.item.toLowerCase());
          if(!match)continue;
          const paid=BigInt(purchase.quantity)*cents(purchase.price)!;
          found.push({index:match.index,quantity:String(purchase.quantity),paid:clean(money(paid))});
        }
        if(found.length)setEntries(found.slice(0,150));
        setProgress(found.length?Math.min(found.length,150)+" matching "+(found.length===1?"row":"rows")+". Check quantities and amounts against the screenshot before sharing.":"No matching wallet purchases found. Enter the amounts below.");
      }finally{await worker.terminate();}
    }catch{setProgress("");setError("Could not read this screenshot. Enter the purchase amounts manually.");}
    finally{setWorking(false);}
  }
  async function submit(){
    if(!valid||working||owner.busy)return;
    owner.setBusy(true);setError("");
    try{
      await change(owner,"",{entries:rows.map(({index,quantity,paid})=>({index,quantity,paid})),image:image.split(",")[1]});
      setEntries([blank()]);setImage("");setProgress("Purchase recorded.");
    }catch(e){setError(errorText(e));}finally{owner.setBusy(false);}
  }
  return <fieldset className="so-stack purchase-form" tabIndex={0} disabled={working||owner.busy}
    onPaste={e=>{const file=e.clipboardData.files[0];if(file&&!working&&!owner.busy){e.preventDefault();void attach(file);}}}>
    <div><h3><ImagePlus size={17}/>Record a purchase</h3>
      <small>Choose or paste a screenshot here. Crop private details first. Anyone with the customer link can see the entire image and confirmed rows.</small></div>
    <div className="so-tools">
      {image?<><button disabled={entries.some(e=>e.index!==-1||e.paid||e.quantity)} onClick={scan}>Read wallet screenshot</button>
        <button onClick={()=>{setImage("");setProgress("");}}>Remove screenshot</button></>:<>
        <input type="file" aria-label="Purchase screenshot" accept="image/png,image/jpeg,image/webp" onChange={e=>{
          const file=e.target.files?.[0];e.target.value="";if(file)void attach(file);
        }}/>
        <small>Optional · PNG, JPEG or WebP · 5 MB</small></>}
    </div>
    {image&&<img className="purchase-preview" src={image} alt="Purchase screenshot preview"/>}
    {progress&&<small role="status">{progress}</small>}
    {entries.map((entry,i)=>{
      const estimate=invoice.lines[entry.index];
      return <div key={i} className="purchase-edit">
        <label>Estimated item<select aria-label={"Purchase "+(i+1)+" item"} value={entry.index} onChange={e=>{
          const index=Number(e.target.value);
          const needed=open.find(l=>l.index===index)!;
          const prior=entries.reduce((n,row,k)=>n+(i!==k&&index===row.index?Number(row.quantity)||0:0),0);
          update(i,{index,quantity:String(Math.max(0,needed.required-needed.bought-prior)),paid:""});
        }}>
          <option disabled value={-1}>Select an item</option>
          {open.map(l=><option key={l.index} value={l.index}>{invoice.lines[l.index].name} · {(l.required-l.bought).toLocaleString()} left</option>)}
        </select></label>
        <label>Quantity<input aria-label={"Purchase "+(i+1)+" quantity"} inputMode="numeric" maxLength={21} value={entry.quantity}
          onChange={e=>update(i,{quantity:clean(e.target.value)})}/></label>
        <label>Total paid (ISK)<input aria-label={"Purchase "+(i+1)+" paid"} inputMode="decimal" maxLength={22}
          value={entry.paid} onChange={e=>update(i,{paid:clean(e.target.value)})}/></label>
        <button aria-label={"Clear purchase "+(i+1)} onClick={()=>setEntries(entries.length===1?[blank()]:entries.filter((_,k)=>k!==i))}><X size={15}/></button>
        {estimate&&<small>Estimated unit price · {isk(estimate.unit)}
          {rows[i].valid&&<> · Estimated for this quantity · {isk(BigInt(estimate.unit)*BigInt(rows[i].quantity))}</>}
          {(remaining.get(entry.index)??0)<0?" · Quantity exceeds the outstanding amount":""}</small>}
      </div>;
    })}
    <div className="so-row"><button disabled={entries.length>=150} onClick={()=>setEntries([...entries,blank()])}><Plus size={15}/>Add item</button>
      <button className="so-gold" disabled={!valid} onClick={submit}>Record & share{valid?" · "+isk(total):""}</button></div>
    {error&&<p role="alert">{error}</p>}
  </fieldset>;
}

function ReceiptRow({invoice,owner,token,receipt}:{receipt:Receipt}&Props){
  const [image,setImage]=useState("");
  const [error,setError]=useState("");
  const [loading,setLoading]=useState(false);
  const dialog=useRef<HTMLDialogElement>(null);
  async function show(){
    setError("");setLoading(true);
    const suffix="/purchases/"+receipt.id+"/image";
    try{
      const result=await api<{data_url:string}>("/ship-orders/"+(owner?owner.order.id:"public")+suffix,
        owner?{cache:"no-store"}:{method:"POST",cache:"no-store",body:JSON.stringify({token})});
      setImage(result.data_url);dialog.current?.showModal();
    }catch(e){setError(errorText(e));}finally{setLoading(false);}
  }
  async function remove(){
    if(!owner||!confirm("Remove this purchase and its attached screenshot from the order? The actual total will be recalculated."))return;
    setError("");owner.setBusy(true);
    try{await change(owner,"/"+receipt.id,{});}catch(e){setError(errorText(e));}finally{owner.setBusy(false);}
  }
  return <article className="purchase-record">
    <div className="so-row"><small>{receipt.recorded_at.slice(0,16).replace("T"," ")} UTC</small>
      <strong>{isk(sum(receipt.lines))}</strong></div>
    {receipt.lines.map((line,i)=><div className="so-row" key={i}>
      <span>{invoice.lines[line.index].name} × {line.quantity.toLocaleString()}</span><span>{isk(line.paid)}</span>
    </div>)}
    <div className="so-tools">
      {receipt.image&&<button disabled={loading} onClick={show}>{loading?"Opening…":"View screenshot"}</button>}
      {owner&&<button disabled={owner.busy} onClick={remove}>Remove purchase</button>}
    </div>
    {error&&<p role="alert">{error}</p>}
    <dialog aria-label="Purchase screenshot" ref={dialog} onClose={()=>setImage("")}>
      <div className="so-row"><strong>Purchase screenshot</strong><button onClick={()=>dialog.current?.close()}>Close</button></div>
      {image&&<img src={image} alt="Purchase screenshot"/>}
    </dialog>
  </article>;
}

export function PurchasePanel({invoice,owner,token}:Props){
  const a=invoice.actual;
  if(!a)return owner?<p>Update the customer estimate to include stock quantities before recording purchases.</p>:null;
  const difference=BigInt(a.total)-BigInt(invoice.total);
  const finished=a.lines.filter(l=>l.required===l.bought).length;
  return <section className={"inv purchases so-stack"+(owner?" so-box":"")}>
    <div className="so-row"><h3><ReceiptText size={18}/>Actual costs</h3>
      <span className="so-kicker">{a.complete?"Complete":finished+" of "+a.lines.length+" items purchased"}</span>
    </div>
    {invoice.hidden&&<small>Estimate and purchases are hidden from the customer.</small>}
    <div className="purchase-totals">
      <div className="so-row"><span>On hand at estimated rates</span><b>{isk(a.stock)}</b></div>
      <div className="so-row"><span>Confirmed purchases</span><b>{isk(a.purchased)}</b></div>
      <div className="so-row"><span>Other charges</span><b>{isk(a.extras)}</b></div>
      <div className="so-row inv-total"><strong>{a.complete?"Final actual total":"Actual so far"}</strong><b>{isk(a.total)}</b></div>
      <div className="so-row"><span>Original estimate</span><b>{isk(invoice.total)}</b></div>
      <small>{a.complete?(difference===0n?"Matches the estimate":isk(difference<0n?-difference:difference)+(difference<0n?" below":" above")+" the estimate"):
        "Outstanding purchases are excluded until recorded."}</small>
    </div>
    {!!a.lines.length&&<div className="purchase-lines">
      {a.lines.map(l=>{
        const line=invoice.lines[l.index];
        return <div className="so-row inv-item" key={l.index}>
          <div>{line.name}<small>{l.bought.toLocaleString()} of {l.required.toLocaleString()} units purchased</small></div>
          <div><b>{l.bought?isk(l.paid):"Pending"}</b><small>Estimate · {isk(BigInt(l.required)*BigInt(line.unit))}</small></div>
        </div>;
      })}
    </div>}
    {owner&&!invoice.hidden&&!a.complete&&<PurchaseForm key={invoice.shared_at} owner={owner} actual={a} invoice={invoice}/>}
    {!!a.receipts.length&&<div><h3>Purchase records</h3>
      {a.receipts.map(receipt=><ReceiptRow key={receipt.id} receipt={receipt} invoice={invoice} owner={owner} token={token}/>)}
    </div>}
  </section>;
}
