import {useEffect,useMemo,useRef,useState} from "react";
import {ArrowLeft,Plus,Save,X} from "lucide-react";
import {api} from "../../../lib/api";
import type {Blueprint} from "../../../types/inventory";
import type {BlueprintCopy,Settings,Snapshot} from "../../manufacturing/buildPlanner";
import {editHull,hullBuilds,splitHulls,type Plan} from "./hullBuilds";
import {emptyDraft,type Draft,type Invoice} from "./invoice";
import {InvoiceEditor} from "./ShipInvoice";
import {PurchasePanel} from "./ShipPurchases";
import {Storage,Results,durationText} from "../../manufacturing/BlueprintCalculator";
import {RecipeEditor,problem,type Manual} from "./RecipeEditor";
import type {Order} from "./ShipOrders";
import {JobAccess} from "./ShipJobs";

type Loaded={data:Snapshot;order:Order;plan:Plan|null;invoice:Draft|null;shared:Invoice|null};
type Props={orderId:number;blueprints:Blueprint[];exit:()=>void;onMarket?:(text:string)=>void};
const defaults:Plan={rootME:0,rootTE:0,componentME:0,componentTE:0,selected:[],destination:"",modes:{},times:{},efficiencies:{},copies:{},manual:[],other_builds:[]};
const pct=(label:string,n:number,max:number,set:(n:number)=>void)=><label>{label}
  <select value={n} onChange={e=>set(Number(e.target.value))}>{Array.from({length:max+1},(_,v)=><option key={v} value={v}>{v}%</option>)}</select></label>;

export function OrderPlan({orderId,blueprints,exit,onMarket}:Props){
  const url="/ship-orders/"+orderId;
  const editor=useRef<HTMLElement>(null);
  const [snapshot,setSnapshot]=useState<Snapshot>();
  const invoiceRef=useRef<HTMLElement>(null);
  const [saved,setPlan]=useState<Plan>(defaults);
  const [index,setIndex]=useState(0);
  const plan=index?{...saved,...saved.other_builds[index-1]}:saved;
  const [draft,setDraft]=useState(emptyDraft);
  const [shared,setShared]=useState<Invoice|null>(null);
  const [order,setOrder]=useState<Order>();
  const [selected,select]=useState(0);
  const [editing,edit]=useState(false);
  const [dirty,setDirty]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,notify]=useState("");
  function update(patch:Partial<Settings> & {manual?:Manual[]}){
    setPlan(editHull(saved,index,{...plan,...patch}));setDirty(true);notify("");setError("");
  }
  function load(data:Snapshot,saved:Plan){
    const keys=new Set(data.sources.map(s=>s.key));
    const filtered=saved.selected.filter(k=>keys.has(k));
    setPlan({...saved,selected:filtered,destination:keys.has(saved.destination)?saved.destination:""});
    if(filtered.length<saved.selected.length)notify("Unavailable stock sources were removed. Check inventory before saving.");
    setSnapshot(data);
  }
  useEffect(()=>{
    const ac=new AbortController();
    api<Loaded>(url+"/plan",{signal:ac.signal}).then(r=>{
      if(!ac.signal.aborted){load(r.data,{...defaults,...r.plan});setOrder(r.order);select(r.order.product_id);
        setDraft(r.invoice??emptyDraft);setShared(r.shared);}
    }).catch(e=>{if(!ac.signal.aborted)setError(problem(e));});
    return ()=>ac.abort();
  },[url]);
  useEffect(()=>{
    if(!dirty&&!editing)return;
    const warn=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=true;};
    window.addEventListener("beforeunload",warn);
    return ()=>window.removeEventListener("beforeunload",warn);
  },[dirty,editing]);
  const root=snapshot?.items.find(i=>i.id===snapshot.root);
  const builds=useMemo(()=>snapshot?hullBuilds(snapshot,saved,order?.quantity??1):[],[snapshot,saved,order?.quantity]);
  const active=builds[index],result=active?.result;
  const valid=!!builds.length&&builds.every(b=>b.result);
  async function save(publish_quantities?:Record<number,number>,publish_stock?:Record<number,number>,keep_quoted_materials=false){
    if(!order)return;
    setBusy(true);setError("");
    try{
      const prices=Object.fromEntries(Object.entries(draft.prices).filter(([k,r])=>
        (r.price||r.market||r.stock_cost||r.purchase_cost)&&snapshot?.items.some(i=>i.id===Number(k))));
      const res=await api<Pick<Order,"revision"|"job">&{shared:Invoice|null}>(url+"/plan",{method:"PUT",
        body:JSON.stringify({revision:order.revision,plan:saved,invoice:{...draft,prices},publish_quantities,publish_stock,keep_quoted_materials})});
      setOrder({...order,revision:res.revision,job:res.job});setShared(res.shared);setDirty(false);
      notify(publish_quantities?"Estimate saved for the customer link.":"Plan saved for this order.");
    }catch(e){setError(problem(e));}finally{setBusy(false);}
  }
  async function hide(){
    if(!order||!shared)return;
    setBusy(true);setError("");
    try{
      const res=await api<{revision:number;shared:Invoice}>(url+"/invoice/"+(shared.hidden?"show":"hide"),{method:"PUT",body:JSON.stringify({revision:order.revision})});
      setOrder({...order,revision:res.revision});setShared(res.shared);notify(res.shared.hidden?"Estimate and purchases hidden.":"Estimate and purchases visible on the customer link.");
    }catch(e){setError(problem(e));}finally{setBusy(false);}
  }
  async function rebuild(next:Plan){
    const data=await api<Snapshot>(url+"/chain",{method:"POST",body:JSON.stringify({manual:next.manual})});
    load(data,next);setError("");
  }
  const confirmExit=()=>!(dirty||editing)||window.confirm("Leave this plan and discard unsaved changes?");
  const back=<button disabled={busy} onClick={()=>{if(confirmExit())exit();}}><ArrowLeft size={16}/>Queue</button>;
  const item=snapshot?.items.find(i=>i.id===selected);
  if(!snapshot||!root||!item||!order)return <div className="so so-box">{back}<p role="status">{error||"Loading the manufacturing chain…"}</p></div>;
  const isRoot=item.id===root.id;
  const id=item.id;
  const copies=plan.copies[id]??[];
  const changeCopies=(next:BlueprintCopy[])=>update({copies:{...plan.copies,[id]:next}});
  const changeCopy=(index:number,patch:Partial<BlueprintCopy>)=>changeCopies(copies.map((c,i)=>i===index?{...c,...patch}:c));
  const me=isRoot?plan.rootME:plan.efficiencies[id]??plan.componentME;
  const te=isRoot?plan.rootTE:plan.times[id]??plan.componentTE;
  function efficiency(m:number,t:number){
    update(isRoot?{rootME:m,rootTE:t}:{efficiencies:{...plan.efficiencies,[id]:m},times:{...plan.times,[id]:t}});
  }
  const job=result?.jobs.find(j=>j.item.id===id);
  const assigned=new Set([saved,...saved.other_builds].flatMap(b=>Object.values(b.copies).flat().map(c=>c.source)));
  const available=blueprints.filter(b=>!b.research_shadow&&!b.active_use?.active&&
    (item.recipe?.blueprint_id?b.blueprint_type_id===item.recipe.blueprint_id:b.product_type_id===id));
  const items=[root,...snapshot.items.filter(i=>i.id!==root.id).sort((a,b)=>Number(!!b.recipe)-Number(!!a.recipe)||a.name.localeCompare(b.name))];
  const covered=copies.reduce((n,c)=>n+c.runs,0);
  async function apply(recipe:Manual|null){
    const manual=plan.manual.filter(r=>r.product!==id);
    if(recipe)manual.push(recipe);
    const modes={...plan.modes};
    if(recipe)modes[id]="build";else delete modes[id];
    let next=editHull(saved,index,{...plan,manual,modes});
    const clearCopies=item?.recipe?.blueprint_id!==recipe?.blueprint_id||(!recipe&&item?.recipe?.manual);
    if(clearCopies&&[saved,...saved.other_builds].some(b=>b.copies[id]?.length)){
      if(!confirm("Changing the shared blueprint clears this item’s copies on every hull. Continue?"))return;
    }
    function reconcile<T extends Plan["other_builds"][number]>(b:T){
      const changed={...b,copies:{...b.copies},modes:{...b.modes}};
      if(clearCopies)delete changed.copies[id];
      if(!recipe&&changed.modes[id]==="build")delete changed.modes[id];
      return changed;
    }
    next={...reconcile(next),other_builds:next.other_builds.map(reconcile)};
    await rebuild(next);edit(false);setDirty(true);notify("Chain recalculated. Save the plan to keep these changes.");
  }
  return <div className="so so-stack">
    <header className="so-box so-row"><div><div className="so-kicker">Order {order.reference} · {order.requester}</div>
      <h2>{order.quantity} × {order.hull}</h2><small>{order.notes}</small></div>
      <div className="so-tools">{back}<button disabled={!valid} onClick={()=>invoiceRef.current?.scrollIntoView({block:"start"})}>Invoice</button>
        <button disabled={busy||editing||!valid} className="so-gold" onClick={()=>save()}><Save size={16}/>{busy?"Working…":"Save plan"}</button></div>
    </header>
    {error&&<p role="alert">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {order.job?<section className="so-box so-stack">
      <div className="so-row"><h3>Industry job #{order.job.id} · {order.status}</h3>
        <button disabled={busy} onClick={()=>{if(confirmExit())window.location.hash="industry";}}>Open Industry</button></div>
      <JobAccess order={order} onChange={setOrder} disabled={busy} planChanged={dirty||editing}/>
    </section>:<small>Saving creates a private Industry job. You can share its status after saving.</small>}
    {order.quantity>1&&<section className="so-box so-stack so-hull-picker">
      {saved.other_builds.length?<><div className="so-row">
        <h3>Individual builds</h3>
        <div className="so-tools">{builds.map((b,i)=><button key={i} disabled={busy||editing} aria-pressed={index===i} onClick={()=>setIndex(i)}>
          {order.hull} #{i+1}{!b.result?" · Check plan":""}</button>)}</div>
      </div><small>Each hull has its own copies, efficiencies and sourcing. Recipes and stock sources are shared. Stock is allocated in hull order. Save all builds together.</small></>:
      <div className="so-row"><div className="so-description"><h3>Batch of {order.quantity} hulls</h3>
        <small>Split for individual BPCs and customer progress. Hull #1 keeps the copies. Other builds inherit settings and start without copies.</small></div>
        <button disabled={busy||editing} onClick={()=>{
          if(!confirm("Saving keeps the builds separate. Checked components carry over when the combined quantity still matches. The shared invoice stays unchanged until updated. Split this batch?"))return;
          setPlan(splitHulls(saved,order.quantity));setDirty(true);notify("");setError("");
        }}>Split into individual builds</button></div>}
    </section>}
    <section className="so-box so-stack" ref={editor} style={{scrollMarginTop:150}}>
      <div className="so-row"><h3>Blueprints & recipes</h3><small>{dirty?"Unsaved changes":"Order settings"} · {items.filter(i=>i.recipe).length} recipes · {plan.manual.length} manual</small></div>
      {!root.recipe&&<p role="alert">No manufacturing recipe was found for {root.name}. Enter the base inputs below to start the chain.</p>}
      <div className="so-tools">
        <label className="so-grow">Hull, component or material<select disabled={editing||busy} value={id} onChange={e=>select(Number(e.target.value))}>
          {items.map(i=><option key={i.id} value={i.id}>{i.name} · {i.recipe?.manual?"Manual":i.recipe?"SDE recipe":"No recipe"}</option>)}</select></label>
        {!editing&&<button disabled={busy} onClick={()=>edit(true)}>{item.recipe?"Edit recipe":"Enter recipe"}</button>}
      </div>
      {editing?<RecipeEditor key={id} item={item} data={snapshot} apply={apply} cancel={()=>edit(false)}/>:item.recipe?<fieldset disabled={busy} className="so-stack">
        <div className="so-row"><strong>{item.recipe.blueprint}</strong><small>{item.recipe.output} per run · {durationText(item.recipe.seconds??null)} base · {job?job.runs.toLocaleString()+" runs needed":"No scheduled runs"}</small></div>
        <div className="so-tools">
          {!copies.length&&<>{pct("Blueprint ME",me,10,m=>efficiency(m,te))}{pct("Blueprint TE",te,20,t=>efficiency(me,t))}</>}
          {pct("Default parts ME",plan.componentME,10,componentME=>update({componentME}))}
          {pct("Default parts TE",plan.componentTE,20,componentTE=>update({componentTE}))}
          {!isRoot&&<button onClick={()=>{const efficiencies={...plan.efficiencies},times={...plan.times};delete efficiencies[id];delete times[id];update({efficiencies,times});}}>Use defaults</button>}
        </div>
        <div className="so-tools">
          <label className="so-grow">From Industry<select value="" disabled={!available.length} onChange={e=>{
            const bp=available.find(b=>b.id===Number(e.target.value))!;
            if(bp.is_copy)changeCopies([...copies,{source:bp.id,runs:bp.runs_remaining!,me:bp.material_efficiency,te:bp.time_efficiency}]);
            else{if(copies.length&&!confirm("Replace planned copies with this original?"))return;changeCopies([]);efficiency(bp.material_efficiency,bp.time_efficiency);}
          }}><option value="" disabled>{available.length?"Choose an original or copy":"No matching available blueprints"}</option>
            {available.map(b=><option key={b.id} value={b.id} disabled={b.is_copy&&(!b.runs_remaining||b.runs_remaining<1||assigned.has(b.id))}>
              {b.is_copy?"BPC · "+(b.runs_remaining??0)+" runs":"BPO"} · {b.owner_name} · {b.material_efficiency}/{b.time_efficiency} · #{b.id}</option>)}</select></label>
          <button onClick={()=>changeCopies([...copies,{runs:Math.max(1,(job?.runs??1)-covered),me,te}])}><Plus size={15}/>Add BPC</button>
        </div>
        {copies.map((c,i)=><div key={i} className="so-tools so-copy">
          <b>BPC {i+1}{c.source?" · #"+c.source:""}</b>
          <label>Runs left<input aria-label={"BPC "+(i+1)+" runs"} min={1} type="number" value={c.runs||""} onChange={e=>changeCopy(i,{runs:Number(e.target.value)})}/></label>
          {pct("ME",c.me,10,me=>changeCopy(i,{me}))}{pct("TE",c.te,20,te=>changeCopy(i,{te}))}
          <small>{job?.lots.find(l=>l.label==="BPC "+(i+1))?.runs??0} allocated</small>
          <button aria-label={"Remove BPC "+(i+1)} onClick={()=>changeCopies(copies.filter((_,k)=>k!==i))}><X size={15}/></button>
        </div>)}
        <small>{copies.length?"Copies are used in listed order. Each copy rounds materials separately.":"Without copies the planner assumes sufficient blueprint runs."} ME changes materials. TE changes job time. Plans do not reserve copies or stock across orders.</small>
      </fieldset>:<p>No manufacturing recipe. {isRoot?"Select Enter recipe to continue.":"This input is purchased unless you add a recipe or exclude it."}</p>}
    </section>
    {active&&<section className="bp-planner so-box"><fieldset disabled={busy||editing}>
      <div className="so-row"><h3>Manufacturing chain</h3>
        <button onClick={async()=>{setBusy(true);try{await rebuild(saved);}catch(e){setError(problem(e));}finally{setBusy(false);}}}>Refresh stock</button></div>
      <Storage data={active.snapshot} settings={active.settings} update={update}/>
      <Results data={active.snapshot} settings={active.settings} update={update} onMarket={onMarket?text=>{if(confirmExit())onMarket(text);}:undefined}
        onRecipe={material=>{select(material.id);edit(!material.recipe);editor.current?.scrollIntoView({block:"start"});}}/>
    </fieldset></section>}
    {valid&&<section className="so-box" ref={invoiceRef} style={{scrollMarginTop:140}}>
      <InvoiceEditor key={shared?.shared_at??"new"} chains={builds.map(b=>b.result!)} items={snapshot.items} draft={draft} order={order} shared={shared}
        busy={busy||editing} setBusy={setBusy} save={save} hide={hide}
        update={d=>{setDraft(d);setDirty(true);notify("");setError("");}}/>
      {error&&<p role="alert">{error}</p>}
      {notice==="Plan saved for this order."&&<small role="status">Draft saved.</small>}
      {notice.startsWith("Estimate")&&<small role="status">{notice}</small>}
      {!shared&&<small> Share the estimate to start recording actual purchases and screenshots.</small>}
    </section>}
    {shared&&<PurchasePanel invoice={shared} owner={{order,busy:busy||editing,setBusy,
      changed:(revision,next)=>{setOrder({...order,revision});setShared(next);notify("");setError("");}}}/>}
  </div>;
}
