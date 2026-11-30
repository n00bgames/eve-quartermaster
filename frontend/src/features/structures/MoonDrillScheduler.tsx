import {useState, type FormEvent} from "react";
import "./moonScheduling.css";
type Api = <T>(path:string,options?:RequestInit)=>Promise<T>;
type Draft = {structure_name:string;structure_id:number|null;moon:string;action:"start_extraction"|"fracture_chunk";scheduled_at:string;chunk_ready_at:string|null;status:"planned"|"completed"|"cancelled";roles:string[];details:string;version:number};
type Row = Draft & {id:number;event_id:number;can_manage:boolean};
type Listing = {rows:Row[];can_create:boolean;roles:string[]};
function localTime(value:string){const date=new Date(value);return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);}
const fresh=():Draft=>({structure_name:"",structure_id:null,moon:"",action:"fracture_chunk",scheduled_at:localTime(new Date(Date.now()+86400000).toISOString()),chunk_ready_at:null,status:"planned",roles:[],details:"",version:0});
const label=(action:Draft["action"])=>action==="fracture_chunk"?"Fracture moon chunk":"Start moon extraction";
function body(d:Draft){return {...d,scheduled_at:new Date(d.scheduled_at).toISOString(),chunk_ready_at:d.chunk_ready_at?new Date(d.chunk_ready_at).toISOString():null};}

export function MoonDrillScheduler({api}:{api:Api}){
 const [data,setData]=useState<Listing|null>(null),[draft,setDraft]=useState<Draft>(fresh),[editing,setEditing]=useState<number|null>(null),[error,setError]=useState(""),[notice,setNotice]=useState(""),[busy,setBusy]=useState(false);
 async function load(){try{setData(await api<Listing>("/structures/moon-schedules"));setError("");}catch(e){setError(e instanceof Error?e.message:"Unable to load moon schedules");}}
 async function save(event:FormEvent){event.preventDefault();setBusy(true);setError("");try{const result=await api<Row>(`/structures/moon-schedules${editing===null?"":`/${editing}`}`,{method:editing===null?"POST":"PUT",body:JSON.stringify(body(draft))});setNotice(`Calendar event updated: ${label(result.action)} · ${result.structure_name}`);setEditing(null);setDraft(fresh());await load();}catch(e){setError(e instanceof Error?e.message:"Unable to save schedule");}finally{setBusy(false);}}
 async function status(row:Row,value:Draft["status"]){setBusy(true);setError("");try{const {id,event_id:_event,can_manage:_manage,...values}=row;await api(`/structures/moon-schedules/${id}`,{method:"PUT",body:JSON.stringify({...values,status:value})});await load();setNotice(`Calendar event ${value}.`);}catch(e){setError(e instanceof Error?e.message:"Unable to update schedule");}finally{setBusy(false);}}
 return <details className="moon-drill-scheduler" onToggle={e=>{if(e.currentTarget.open&&!data)void load();}}><summary>Moon-drill plans &amp; calendar scheduling</summary><div className="stacked moon-scheduler-body">
  <div className="section-heading compact"><div><h4>Plan moon-drill firing</h4><p>Plan before your refinery is online. Each plan creates one linked calendar event.</p></div><button type="button" disabled={busy} onClick={()=>void load()}>Refresh schedules</button></div>
  <p className="muted">Choose whether you mean starting an extraction or fracturing its chunk. These are manual plans; EQM does not fire the drill, verify power/fuel or calculate a chunk-ready time. Set calendar notification delivery in your Profile. Only the owner and selected eligible roles can view the event.</p>
  {error&&<div role="alert" className="mini-alert">{error}</div>}{notice&&<div role="status" className="notice inline">{notice}</div>}
  {data&&<><div className="moon-schedule-list">{data.rows.map(row=><article key={row.id} className="moon-schedule-card"><div><strong>{label(row.action)} · {row.structure_name}</strong><p>{row.moon} · {new Date(row.scheduled_at).toLocaleString()} · {row.status}</p><a href={`/#events/${row.event_id}`}>Open calendar event</a></div>{row.can_manage&&<div className="button-row compact"><button type="button" disabled={busy} onClick={()=>{const {id,event_id:_event,can_manage:_manage,...value}=row;setDraft({...value,scheduled_at:localTime(row.scheduled_at),chunk_ready_at:row.chunk_ready_at?localTime(row.chunk_ready_at):null});setEditing(id);}}>Edit / reschedule</button>{row.status==="planned"&&<><button type="button" disabled={busy} onClick={()=>void status(row,"completed")}>Mark completed</button><button type="button" disabled={busy} onClick={()=>void status(row,"cancelled")}>Cancel plan</button></>}</div>}</article>)}{!data.rows.length&&<p>No moon-drill plans visible to your account yet.</p>}</div>
  {data.can_create?<form onSubmit={save} className="moon-schedule-form">
   <label>Structure name<input required maxLength={100} placeholder="Your Athanor" value={draft.structure_name} onChange={e=>setDraft({...draft,structure_name:e.target.value})}/></label>
   <label>Structure ID (optional)<input type="number" min={1} max={Number.MAX_SAFE_INTEGER} step={1} value={draft.structure_id??""} onChange={e=>setDraft({...draft,structure_id:e.target.value?Number(e.target.value):null})}/></label>
   <label>Moon / location<input required maxLength={150} value={draft.moon} onChange={e=>setDraft({...draft,moon:e.target.value})}/></label>
   <label>Drill action<select aria-label="Drill action" value={draft.action} onChange={e=>setDraft({...draft,action:e.target.value as Draft["action"]})}><option value="fracture_chunk">Fracture the chunk / moon pop</option><option value="start_extraction">Start the extraction</option></select></label>
   <label>Planned firing time (your local time)<input required type="datetime-local" value={draft.scheduled_at} onChange={e=>setDraft({...draft,scheduled_at:e.target.value})}/></label>
   <label>Known chunk-ready time (optional, local)<input type="datetime-local" value={draft.chunk_ready_at??""} onChange={e=>setDraft({...draft,chunk_ready_at:e.target.value||null})}/></label>
   <label className="moon-wide">Calendar briefing<textarea aria-label="Calendar briefing" maxLength={1000} value={draft.details} onChange={e=>setDraft({...draft,details:e.target.value})}/></label>
   <fieldset className="moon-wide"><legend>Visible to selected roles — both Structures and Calendar access required</legend><p>Leave all unchecked for owner only. Staff receive no automatic bypass.</p><div className="moon-role-options">{data.roles.filter(r=>r!=="host").map(role=><label className="check" key={role}><input type="checkbox" checked={draft.roles.includes(role)} onChange={e=>setDraft({...draft,roles:e.target.checked?[...draft.roles,role]:draft.roles.filter(r=>r!==role)})}/>{role.replace(/_/g," ")}</label>)}</div></fieldset>
   <div className="button-row compact moon-wide"><button disabled={busy} type="submit">{editing===null?"Create plan & calendar event":"Save plan & calendar event"}</button>{editing!==null&&<button type="button" onClick={()=>{setEditing(null);setDraft(fresh());}}>Cancel edit</button>}</div>
  </form>:<p>Structures and calendar event creation permissions are required to create a plan.</p>}
  </>}
 </div></details>;
}
