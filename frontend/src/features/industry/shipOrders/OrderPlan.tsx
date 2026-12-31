import {useEffect,useMemo,useRef,useState} from "react";
import {ArrowLeft,Plus,Save,X} from "lucide-react";
import {api} from "../../../lib/api";
import type {Blueprint} from "../../../types/inventory";
import {calculate,initialSettings,type BlueprintCopy,type Settings,type Snapshot} from "../../manufacturing/buildPlanner";
import {Storage,Results,durationText} from "../../manufacturing/BlueprintCalculator";
import {RecipeEditor,problem,type Manual} from "./RecipeEditor";
import type {Order} from "./ShipOrders";
import {JobAccess} from "./ShipJobs";

type Plan=Omit<Settings,"runs"|"deep"|"split">&{manual:Manual[];rootTE:number;componentTE:number;copies:Record<number,BlueprintCopy[]>;times:Record<number,number>};
type Loaded={data:Snapshot;order:Order;plan:Plan|null};
type Props={orderId:number;blueprints:Blueprint[];exit:()=>void;onMarket?:(text:string)=>void};
const defaults:Plan={rootME:0,rootTE:0,componentME:0,componentTE:0,selected:[],destination:"",modes:{},times:{},efficiencies:{},copies:{},manual:[]};
const pct=(label:string,n:number,max:number,set:(n:number)=>void)=><label>{label}
  <select value={n} onChange={e=>set(Number(e.target.value))}>{Array.from({length:max+1},(_,v)=><option key={v} value={v}>{v}%</option>)}</select></label>;

export function OrderPlan({orderId,blueprints,exit,onMarket}:Props){
  const url="/ship-orders/"+orderId;
  const editor=useRef<HTMLElement>(null);
  const [snapshot,setSnapshot]=useState<Snapshot>();
  const [plan,setPlan]=useState<Plan>(defaults);
  const [order,setOrder]=useState<Order>();
  const [selected,select]=useState(0);
  const [editing,edit]=useState(false);
  const [dirty,setDirty]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,notify]=useState("");
  function update(patch:Partial<Settings> & {manual?:Manual[]}){
    setPlan(p=>({...p,...patch}));setDirty(true);notify("");setError("");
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
      if(!ac.signal.aborted){load(r.data,r.plan??defaults);setOrder(r.order);select(r.order.product_id);}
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
  const settings=useMemo(()=>({...initialSettings,...plan,runs:Math.ceil((order?.quantity??1)/(root?.recipe?.output??1))}),[plan,root,order?.quantity]);
  const result=useMemo(()=>{
    if(!snapshot||!root?.recipe)return;
    try{return calculate(snapshot,settings);}catch{return;}
  },[snapshot,settings,root]);
  async function save(){
    if(!order)return;
    setBusy(true);setError("");
    try{
      const res=await api<Pick<Order,"revision"|"job">>(url+"/plan",{method:"PUT",body:JSON.stringify({revision:order.revision,plan})});
      setOrder({...order,...res});setDirty(false);notify("Plan saved for this order.");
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
  const available=blueprints.filter(b=>!b.research_shadow&&!b.active_use?.active&&
    (item.recipe?.blueprint_id?b.blueprint_type_id===item.recipe.blueprint_id:b.product_type_id===id));
  const items=[root,...snapshot.items.filter(i=>i.id!==root.id).sort((a,b)=>Number(!!b.recipe)-Number(!!a.recipe)||a.name.localeCompare(b.name))];
  const covered=copies.reduce((n,c)=>n+c.runs,0);
  async function apply(recipe:Manual|null){
    const manual=plan.manual.filter(r=>r.product!==id);
    if(recipe)manual.push(recipe);
    const modes={...plan.modes};
    if(recipe)modes[id]="build";else delete modes[id];
    const next={...plan,manual,modes};
    if(item?.recipe?.blueprint_id!==recipe?.blueprint_id&&copies.length){
      if(!confirm("Changing the blueprint clears the copies for this item. Continue?"))return;
      next.copies={...plan.copies,[id]:[]};
    }
    await rebuild(next);edit(false);setDirty(true);notify("Chain recalculated. Save the plan to keep these changes.");
  }
  return <div className="so so-stack">
    <header className="so-box so-row"><div><div className="so-kicker">Order {order.reference} · {order.requester}</div>
      <h2>{order.quantity} × {order.hull}</h2><small>{order.notes}</small></div>
      <div className="so-tools">{back}<button disabled={busy||editing||!result} className="so-gold" onClick={save}><Save size={16}/>{busy?"Working…":"Save plan"}</button></div>
    </header>
    {error&&<p role="alert">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {order.job?<section className="so-box so-stack">
      <div className="so-row"><h3>Industry job #{order.job.id} · {order.status}</h3>
        <button disabled={busy} onClick={()=>{if(confirmExit())window.location.hash="industry";}}>Open Industry</button></div>
      <JobAccess order={order} onChange={setOrder} disabled={busy} planChanged={dirty||editing}/>
    </section>:<small>Saving creates a private Industry job. You can share its status after saving.</small>}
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
            {available.map(b=><option key={b.id} value={b.id} disabled={b.is_copy&&(!b.runs_remaining||b.runs_remaining<1||copies.some(c=>c.source===b.id))}>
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
    {root.recipe&&<section className="bp-planner so-box"><fieldset disabled={busy||editing}>
      <div className="so-row"><h3>Manufacturing chain</h3>
        <button onClick={async()=>{setBusy(true);try{await rebuild(plan);}catch(e){setError(problem(e));}finally{setBusy(false);}}}>Refresh stock</button></div>
      <Storage data={snapshot} settings={settings} update={update}/>
      <Results data={snapshot} settings={settings} update={update} onMarket={onMarket?text=>{if(confirmExit())onMarket(text);}:undefined}
        onRecipe={material=>{select(material.id);edit(!material.recipe);editor.current?.scrollIntoView({block:"start"});}}/>
    </fieldset></section>}
  </div>;
}
