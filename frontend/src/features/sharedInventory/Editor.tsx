import {useEffect, useState} from "react";
import {Eye, ShieldCheck, PackageOpen, Ship} from "lucide-react";
import {api} from "../../lib/api";
import {InventoryView, type Report} from "./InventoryView";

type Can = {key:string;label:string};
export type Draft = {title:string; recipient:string; recipient_id:number|null; pilot_id:number; facility_id:number;
  cans:Can[]; hulls:boolean; excluded:number[]};
type Pilot = {id:number;name:string};
type Facility = Pilot & {cans:{key:string;name:string}[]; counts:Record<number,number>};
type Catalog = {facilities:Facility[]; classes:(Pilot & {subcaps_excluded:boolean})[]};
type Preview = {report:Report; recipient:string; recipient_id:number};
type Props = {pilots:Pilot[]; initial?:Draft; id?:number; cancel:()=>void; saved:(id:number)=>void};
export const root = "/shared-inventory";
export const failure = (e:unknown)=> e instanceof Error?e.message:"Could not load inventory.";

export function Editor({pilots,initial,id,cancel,saved}:Props){
  const [draft,setDraft] = useState<Draft>(initial??{title:"",recipient:"",recipient_id:null,pilot_id:pilots[0]?.id??0,
    facility_id:0,cans:[],hulls:false,excluded:[]});
  const [catalog,setCatalog] = useState<Catalog>();
  const [names,setNames] = useState<Record<string,string>>({});
  const [loaded,setLoaded] = useState(false);
  const [preview,setPreview] = useState<Preview>();
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [allClasses,setAllClasses] = useState(false);
  const place = catalog?.facilities.find(p=>p.id===draft.facility_id);
  const classes = catalog?.classes??[];
  const excluded = new Set(draft.excluded);
  const visibleClasses = classes.filter(c=>allClasses||place?.counts[c.id]||excluded.has(c.id));
  const hullCount = Object.entries(place?.counts??{}).reduce((n,[k,v])=>n+(excluded.has(Number(k))?0:v),0);
  const missing = draft.cans.filter(c=>!place?.cans.some(a=>a.key===c.key));
  function change(patch:Partial<Draft>){setDraft(d=>({...d,...patch}));setError("");}
  function location(pilot_id:number,facility_id:number){
    if(draft.cans.length && !window.confirm("Clear selected cans and change hangar?"))return;
    if(draft.pilot_id!==pilot_id)setCatalog(undefined);
    change({pilot_id,facility_id,cans:[],hulls:false});
    setNames({});setLoaded(false);
  }
  useEffect(()=>{
    if(!draft.pilot_id)return;
    const ac=new AbortController();
    api<Catalog>(root+"/pilots/"+draft.pilot_id,{signal:ac.signal}).then(data=>{
      if(ac.signal.aborted)return;
      setCatalog(data);
      setDraft(d=>({...d,facility_id:d.facility_id || data.facilities[0]?.id || 0}));
    }).catch(e=>{if(!ac.signal.aborted)setError(failure(e));});
    return ()=>ac.abort();
  },[draft.pilot_id]);

  async function run(action:()=>Promise<void>){
    setError("");setBusy(true);
    try{await action();}catch(e){setError(failure(e));}finally{setBusy(false);}
  }
  function lookup(){
    void run(async()=>{
      const labels=await api<Record<string,string>>(root+"/pilots/"+draft.pilot_id+"/names/"+draft.facility_id,{method:"POST"});
      setNames(labels);setLoaded(true);
    });
  }
  function review(){
    void run(async()=>setPreview(await api<Preview>(root+"/preview",{method:"POST",body:JSON.stringify(draft)})));
  }
  function save(){
    if(!preview)return;
    void run(async()=>{
      const result=await api<{id:number}>(id?root+"/"+id:root,{method:id?"PUT":"POST",
        body:JSON.stringify({...draft,recipient:preview.recipient,recipient_id:preview.recipient_id})});
      saved(result.id);
    });
  }
  const unique = new Set([...draft.cans.map(c=>c.label.trim().toLowerCase()),...(draft.hulls?["ships"]:[])]);
  const duplicate = unique.size!==draft.cans.length+Number(draft.hulls);
  const valid = place && !missing.length && !duplicate && draft.title.trim() && draft.recipient.trim() &&
    (draft.cans.length || draft.hulls) && draft.cans.every(c=>c.label.trim());
  if(preview)return <>
    <div className="si-card si-line"><div><div className="si-caption"><Eye size={16}/>Recipient preview</div>
      <h3>{preview.recipient} · EQM #{preview.recipient_id}</h3>
      <small>Read-only access includes future syncs. Prices depend on Market access.</small></div>
      <div className="si-actions"><button disabled={busy} onClick={()=>{setPreview(undefined);setError("");}}>Back to edit</button>
        <button className="si-primary" disabled={busy} onClick={save}><ShieldCheck size={16}/>{id?"Save changes":"Confirm share"}</button></div>
    </div>
    {error&&<p role="alert">{error}</p>}<InventoryView report={preview.report}/>
  </>;
  return <fieldset className="si-editor" disabled={busy}>
    <section className="si-card">
      <header className="si-line"><h2>{id?"Edit share":"New inventory share"}</h2><button onClick={cancel}>Cancel</button></header>
      <div className="si-fields">
        <label>Share title<input maxLength={80} value={draft.title} placeholder="Staging supplies" onChange={e=>change({title:e.target.value})}/></label>
        <label>Recipient · exact EQM display name<input disabled={!!id} maxLength={120} value={draft.recipient} placeholder="Fellow EQM user" onChange={e=>change({recipient:e.target.value,recipient_id:null})}/></label>
        <label>Pilot<select value={draft.pilot_id} onChange={e=>location(Number(e.target.value),0)}>
          {!pilots.some(p=>p.id===draft.pilot_id)&&<option value={draft.pilot_id}>Choose a linked pilot</option>}
          {pilots.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>Personal hangar<select value={draft.facility_id} onChange={e=>location(draft.pilot_id,Number(e.target.value))}>
          {!place&&<option value={draft.facility_id}>{!catalog?"Loading…":"Choose a hangar"}</option>}
          {catalog?.facilities.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      </div>
      {!id&&<details><summary>Multiple accounts with the same name?</summary>
        <label>Recipient’s EQM account number<input type="number" min="1" max="2147483647" value={draft.recipient_id??""} onChange={e=>change({recipient_id:Number(e.target.value)||null})}/></label>
        <small>They can find it at the top of Shared Inventory.</small></details>}
      {!pilots.length && <p>Link a pilot and sync personal assets to start sharing.</p>}
      {catalog&&!catalog.facilities.length&&<p>No assembled cans or ships found. Sync this pilot’s personal assets and check the static data import.</p>}
    </section>
    {place&&<>
      <section className="si-card">
        <header className="si-line"><h3><PackageOpen size={19}/>Hangar cans · {draft.cans.length}/10</h3>
          {!!place.cans.length&&<button onClick={lookup}>{loaded?"Refresh EVE names":"Load EVE names"}</button>}</header>
        <p>Each can becomes a tab. Only the tab label and direct items are shared. Nested cans and their contents stay private.</p>
        {loaded&&!Object.keys(names).length&&<small>No custom names returned by EVE.</small>}
        {!place.cans.length&&<small>No assembled cans at this facility.</small>}
        {missing.map(c=><div key={c.key} className="si-line">{c.label} is unavailable<button onClick={()=>change({cans:draft.cans.filter(a=>a.key!==c.key)})}>Remove</button></div>)}
        <div className="si-cans">{place.cans.map(c=>{
          const checked=draft.cans.find(a=>a.key===c.key);
          return <div key={c.key} className={checked?"si-picked":""}>
            <label className="si-check"><input type="checkbox" checked={!!checked} disabled={!checked&&draft.cans.length>=10}
              onChange={e=>change({cans:e.target.checked?[...draft.cans,{key:c.key,label:(names[c.key]||"Can "+(place.cans.indexOf(c)+1)).slice(0,80)}]:draft.cans.filter(a=>a.key!==c.key)})}/>
              <span>{names[c.key]||c.name}<small>{names[c.key]?c.name+" · ":""}#{c.key}</small></span></label>
            {checked&&<label>Tab label<input maxLength={80} value={checked.label} onChange={e=>change({cans:draft.cans.map(a=>a.key===c.key?{...a,label:e.target.value}:a)})}/></label>}
          </div>;
        })}</div>
      </section>
      <section className="si-card">
        <div className="si-line"><label className="si-check"><input type="checkbox" checked={draft.hulls} onChange={e=>change({hulls:e.target.checked})}/><Ship size={19}/>Share ships in this hangar</label>
          {draft.hulls&&<b>{hullCount.toLocaleString()} hulls included</b>}</div>
        <p>Only hulls stored directly in the hangar. Capsules, fittings, cargo and ship names stay private.</p>
        {draft.hulls&&<>
          <div className="si-line"><h4>Exclude ship classes</h4><div className="si-actions">
            <button onClick={()=>change({excluded:[...new Set([...draft.excluded,...classes.filter(c=>c.subcaps_excluded).map(c=>c.id)])]})}>Exclude capitals & shuttles</button>
            <button onClick={()=>change({excluded:[]})}>Clear exclusions</button></div></div>
          <p>Checked classes stay hidden after sync. Other classes, including future arrivals, will be visible.</p>
          <div className="si-classes">{visibleClasses.map(c=><label className="si-check" key={c.id}>
            <input type="checkbox" checked={excluded.has(c.id)} onChange={e=>change({excluded:e.target.checked?[...draft.excluded,c.id]:draft.excluded.filter(i=>i!==c.id)})}/>
            {c.name} ({place.counts[c.id]??0})</label>)}</div>
          <button onClick={()=>setAllClasses(!allClasses)}>{allClasses?"Show current and excluded classes":"Show all classes"}</button>
        </>}
      </section>
    </>}
    {duplicate&&<p role="alert">Give each tab a different name, including Ships.</p>}
    {error&&<p role="alert">{error}</p>}
    <div className="si-card si-line"><small>Review exactly what you’re sharing before granting access.</small>
      <button className="si-primary" disabled={!valid} onClick={review}><Eye size={16}/>{busy?"Loading…":"Preview share"}</button></div>
  </fieldset>;
}
