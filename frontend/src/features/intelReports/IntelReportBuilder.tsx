import {useEffect,useRef,useState} from "react";
import type {ApiClient,Kind,Result,Saved,Snapshot,Target} from "./types";
import {IntelReportView,utc} from "./IntelReportView";
import {ReportDownload} from "../localScan/ReportDownload";
type Progress={id:string;status:string;page:number;coverage:{pending:string[];total:number};imported_count:number;reused_count:number};
const org=(kind:Kind)=>kind==="corporation"||kind==="alliance";
const defaultStart=(kind:Kind)=>date(new Date(Date.now()-(org(kind)?179:7)*86400000));
const post=(value:unknown):RequestInit=>({method:"POST",body:JSON.stringify(value)});
const date=(d:Date)=>d.toISOString().slice(0,10);
const initial=()=>new URLSearchParams(location.hash.split("?")[1]??"");

export function IntelReportBuilder({api}:{api:ApiClient}) {
 const [kind,setKind]=useState<Kind>((initial().get("kind") as Kind)||"system"),[name,setName]=useState("");
 const [selected,setSelected]=useState<Target|null>(null),[matches,setMatches]=useState<Target[]>([]);
 const [from,setFrom]=useState(()=>defaultStart(kind)),[to,setTo]=useState(date(new Date()));
 const [result,setResult]=useState<Result|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [publicLink,setPublicLink]=useState(false),[anonymous,setAnonymous]=useState(true),[retention,setRetention]=useState("24h");
 const [snapshot,setSnapshot]=useState<Snapshot|null>(null),[saved,setSaved]=useState<{rows:Saved[];total:number}>({rows:[],total:0}),[offset,setOffset]=useState(0),[revoke,setRevoke]=useState<string|null>(null);
 const [job,setJob]=useState<string|null>(null),[progress,setProgress]=useState<Progress|null>(null);
 const sequence=useRef(0),loadedWindow=useRef<{from_at:string;to_at:string}|null>(null);
 function dates(){return {from_at:`${from}T00:00:00Z`,to_at:new Date(Date.parse(`${to}T00:00:00Z`)+86400000).toISOString()};}
 async function work(action:()=>Promise<void>){setBusy(true);setError("");setNotice("");try{await action();}catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}}
 async function history(){setSaved(await api(`/intel-reports/snapshots?offset=${offset}&limit=25`));}
 async function load(target:Target,window=dates(),collect=false) {const request=++sequence.current;const value=await api<Result>(`/intel-reports/report?${new URLSearchParams({kind:target.kind,eve_id:String(target.eve_id),...window})}`);if(request===sequence.current){loadedWindow.current=window;setResult(value);setSnapshot(null);setKind(value.public_report.target.kind);setSelected(value.public_report.target);setName(value.public_report.target.name);
   if(collect){
     setJob(null);setProgress(null);
     if(org(target.kind)){
       try{
         const queued=await api<{id?:string}>("/intel-reports/fleet-history",post({kind:target.kind,eve_id:target.eve_id,to_at:value.public_report.window.to_at}));
         if(request===sequence.current)setJob(queued.id??null);
       }catch(e){if(request===sequence.current)setNotice("Cached report loaded. Fleet history unavailable · "+String(e));}
     }
   }
 }}
 useEffect(()=>{
   if(!job||!result||snapshot)return;
   let stopped=false,timer:number;
   const target=result.public_report.target;
   async function check(){
     try{
       const state=await api<Progress>("/intel/collections/"+job);
       if(stopped)return;
       setProgress(state);
       if(["queued","running"].includes(state.status)){timer=window.setTimeout(check,5000);return;}
       setJob(null);
       setNotice("Fleet collection "+state.status+". Showing retained results.");
       const request=sequence.current;
       const fresh=await api<Result>("/intel-reports/report?"+new URLSearchParams({kind:target.kind,eve_id:String(target.eve_id),...(loadedWindow.current??result!.public_report.window)}));
       if(request===sequence.current)setResult(fresh);
     }catch(e){if(!stopped){setJob(null);setNotice("History status unavailable. Run again to check retained results. "+String(e));}}
   }
   void check();
   return()=>{stopped=true;window.clearTimeout(timer);};
 },[api,job,result,snapshot]);
 useEffect(()=>{void history().catch(e=>setError(String(e)));},[api,offset]);
 useEffect(()=>{const params=initial(),id=Number(params.get("id")),kind=params.get("kind") as Kind;if(id&&["character","corporation","alliance","system"].includes(kind))void work(async()=>{await load({kind,eve_id:id,name:""},dates());});return()=>{sequence.current++;};},[]);
 async function run(target=selected){if(!target)return;await work(async()=>{await load(target,dates(),true);if(target.kind==="system"){try{const value=await api<{notice:string}>("/intel-reports/activity",post({kind:target.kind,eve_id:target.eve_id}));setNotice(value.notice);await load(target);}catch(e){setNotice(`Stored report loaded; latest ESI activity unavailable: ${e instanceof Error?e.message:String(e)}`);}}});}
 async function resolve(){await work(async()=>{const value=await api<{rows:Target[];notice:string}>("/intel-reports/resolve",post({kind,name}));setMatches(value.rows);setSelected(null);setNotice(value.notice||(!value.rows.length?"No exact public identity found. Check the name or use a cached match.":"Choose the intended target, then run the report."));});}
 async function refreshKills(){if(!result)return;const r=result.public_report;await work(async()=>{const value=await api<Result["refresh"]>("/intel-reports/refresh",post({kind:r.target.kind,eve_id:r.target.eve_id}));setNotice(`${value.cached?"Using the current refresh/cache status. ":""}${value.status??"Unavailable"}: ${value.imported??0} imported, ${value.reused??0} reused, ${value.failed??0} failed. ${value.notice??""}`);await load(r.target,loadedWindow.current??r.window);});}
 async function save(){if(!result)return;const r=result.public_report;await work(async()=>{const value=await api<Snapshot>("/intel-reports/snapshots",post({kind:r.target.kind,eve_id:r.target.eve_id,...r.window,is_private:!publicLink,anonymous,retention}));sequence.current++;setJob(null);setResult({...result,public_report:value.report});setSnapshot(value);await history();setNotice(value.is_private?"Private combat snapshot saved. Internal sightings and notes were excluded.":"Public combat snapshot created. Anyone with its link can read it until expiry or revocation. Internal sightings and notes were excluded.");});}
 const link=snapshot?.share_path?new URL(snapshot.share_path,location.href).href:null;
 return <section className="intel-report-builder">
  <header className="panel"><span className="eyebrow">INTELLIGENCE / REPORTS</span><h2>Intel Reports</h2><p>Systems, characters, corporations and alliances. Run a report, pull recent public killmails and save a shareable snapshot.</p></header>
  {error&&<div className="mini-alert" role="alert">{error}</div>}{notice&&<div className="notice inline" role="status">{notice}</div>}
  <section className="panel"><div className="intel-report-controls"><label>Target type<select aria-label="Target type" value={kind} disabled={busy} onChange={e=>{setKind(e.target.value as Kind);setFrom(defaultStart(e.target.value as Kind));setSelected(null);setMatches([]);setName("");}}>{["system","character","corporation","alliance"].map(v=><option key={v} value={v}>{v[0].toUpperCase()+v.slice(1)}</option>)}</select></label><label>Target name<input value={name} maxLength={255} disabled={busy} placeholder={kind==="system"?"e.g. Tama":"Exact public name"} onChange={e=>{setName(e.target.value);setSelected(null);setMatches([]);}} onKeyDown={e=>{if(e.key==="Enter"&&name.trim())void resolve();}}/></label><button disabled={busy||!name.trim()} onClick={()=>void resolve()}>Find target</button></div>
   {!!matches.length&&<div className="intel-report-matches" aria-label="Resolved targets">{matches.map(t=><button className={selected?.eve_id===t.eve_id?"selected":""} key={`${t.kind}:${t.eve_id}`} disabled={busy} onClick={()=>{setSelected(t);setName(t.name);}}>{t.name}<small>{t.kind} · {t.eve_id}</small></button>)}</div>}
   <div className="intel-report-controls"><label>From (UTC)<input type="date" value={from} disabled={busy} onChange={e=>setFrom(e.target.value)}/></label><label>Through (UTC)<input type="date" value={to} disabled={busy} onChange={e=>setTo(e.target.value)}/></label><button className="intel-primary" disabled={busy||!selected||!from||!to||from>to} onClick={()=>void run()}>{busy?"Working…":"Run report"}</button></div><p className="muted">{org(kind)?"Up to 180 days. Running a report adds a public dossier if needed and queues 180 days of fleet history ending on the Through date. Cached evidence appears first.":"Up to 90 days. Pull recent public killmails below. System reports also check the latest ESI activity feed."}</p>
  </section>
  {result&&<>
   {job&&<section className="panel" role="status"><strong>Collecting fleet history</strong>{progress&&<><p>{progress.coverage.total-progress.coverage.pending.length} of {progress.coverage.total} pending months checked · {progress.coverage.pending[0]} · page {progress.page} · {progress.imported_count} imported · {progress.reused_count} reused</p><progress value={progress.coverage.total-progress.coverage.pending.length} max={progress.coverage.total}/></>}<p>Cached evidence is shown below. This report updates when collection finishes.</p></section>}
   <section className="panel"><div className="intel-report-controls"><ReportDownload path={snapshot?"/intel-reports/snapshots/"+snapshot.token+"/pdf":"/intel-reports/pdf"} filename="eqm-intel-report.pdf" body={snapshot?undefined:{kind:result.public_report.target.kind,eve_id:result.public_report.target.eve_id,...result.public_report.window}}/>
   <button disabled={busy} onClick={()=>void refreshKills()}>Pull recent zKill killmails</button>{result.public_report.target.kind==="system"&&<button disabled={busy} onClick={()=>void work(async()=>{const r=result.public_report;const value=await api<{notice:string}>("/intel-reports/activity",post({kind:r.target.kind,eve_id:r.target.eve_id}));await load(r.target,loadedWindow.current??r.window);setNotice(value.notice);})}>Refresh ESI activity</button>}</div><p className="muted">Up to 10 zKill pages (up to 2,000 distinct references) per pull, stopping when the feed ends. Full pulls are cached for one hour; partial pulls can be retried after the displayed cooldown. Upstream data is delayed and incomplete. Latest pull: {result.refresh.finished_at?utc(result.refresh.finished_at):"Not pulled"}{result.refresh.next_refresh_at?` · next refresh after ${utc(result.refresh.next_refresh_at)}`:""}.</p>{result.refresh.pages!=null&&<p className="muted">Latest pull coverage: {result.refresh.pages}/{result.refresh.page_limit??10} pages · {result.refresh.discovered??0} unique references · {result.refresh.imported??0} imported · {result.refresh.reused??0} reused · {result.refresh.failed??0} failed.</p>}</section>
   <section className="panel"><h3>Save / share this report</h3><p className="muted">Saves the displayed target/date window as an immutable public-data snapshot. Notes, priority flags, Local Scan/manual sightings and private ESI are excluded.</p><div className="intel-report-controls"><label className="check"><input type="checkbox" checked={publicLink} disabled={busy} onChange={e=>setPublicLink(e.target.checked)}/> Public share link</label><label className="check"><input type="checkbox" checked={anonymous} disabled={busy} onChange={e=>setAnonymous(e.target.checked)}/> Anonymous creator</label><label>Keep snapshot<select aria-label="Keep snapshot" value={retention} disabled={busy} onChange={e=>setRetention(e.target.value)}>{["30m","1h","2h","12h","24h","3days","7days","30days","permanent"].map(v=><option key={v}>{v}</option>)}</select></label><button disabled={busy} onClick={()=>void save()}>{publicLink?"Create public snapshot":"Save private snapshot"}</button></div>{link&&<div className="intel-report-share"><label>Public report link<input readOnly value={link}/></label><a href={link} target="_blank" rel="noreferrer">Open public report</a><button onClick={()=>void navigator.clipboard.writeText(link).then(()=>setNotice("Public report link copied.")).catch(()=>setNotice("Copy the URL from the public report link field."))}>Copy link</button></div>}{snapshot&&<p className="muted">Snapshot {snapshot.is_private?"private":"public"} · expires {snapshot.expires_at?utc(snapshot.expires_at):"never (until revoked)"}.</p>}</section>
   <IntelReportView key={result.public_report.target.kind+result.public_report.target.eve_id} report={result.public_report} sightings={result.internal_sightings}/>
  </>}
  <section className="panel"><h3>My saved Intel snapshots</h3><p className="muted">Only your snapshots appear here. Revocation removes a private snapshot or disables its public link.</p><div className="intel-report-history">{saved.rows.map(row=><article key={row.token}><div><strong>{row.target.name}</strong><small>{row.target.kind} · {row.is_private?"Private":"Public"} · {utc(row.created_at)} · expires {row.expires_at?utc(row.expires_at):"never"}</small></div><button disabled={busy} onClick={()=>void work(async()=>{const value=await api<Snapshot>(`/intel-reports/snapshots/${row.token}`);sequence.current++;setJob(null);loadedWindow.current=value.report.window;setSelected(value.report.target);setKind(value.report.target.kind);setName(value.report.target.name);setFrom(value.report.window.from_at.slice(0,10));setTo(date(new Date(Date.parse(value.report.window.to_at)-1)));setResult({public_report:value.report,internal_sightings:null,refresh:{status:null,finished_at:null,imported:null,reused:null,failed:null,notice:null,next_refresh_at:null}});setSnapshot(value);setNotice("Saved immutable combat snapshot opened. Run a fresh report to see current evidence and internal observations.");})}>Open snapshot</button>{row.share_path&&<a href={row.share_path} target="_blank" rel="noreferrer">Public link</a>}<button disabled={busy} onClick={()=>setRevoke(row.token)}>Revoke / delete</button>{revoke===row.token&&<div role="alert"><p>Delete this snapshot and revoke its link?</p><button disabled={busy} onClick={()=>void work(async()=>{await api(`/intel-reports/snapshots/${row.token}`,{method:"DELETE"});setRevoke(null);if(snapshot?.token===row.token){setSnapshot(null);setResult(null);}await history();setNotice("Snapshot deleted; public access revoked.");})}>Confirm revoke</button><button onClick={()=>setRevoke(null)}>Keep snapshot</button></div>}</article>)}</div>{!saved.rows.length&&<p className="muted">No saved snapshots.</p>}<div className="intel-report-controls"><button disabled={!offset||busy} onClick={()=>setOffset(v=>Math.max(0,v-25))}>Previous snapshots</button><span>{offset+saved.rows.length} / {saved.total}</span><button disabled={offset+saved.rows.length>=saved.total||busy} onClick={()=>setOffset(v=>v+25)}>Next snapshots</button></div></section>
 </section>;
}
