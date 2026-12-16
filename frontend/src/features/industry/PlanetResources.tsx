import {useEffect,useRef,useState} from "react";
import {Download,Globe2,History,RefreshCw,Upload} from "lucide-react";
import type {PlanetResourceRow,ResourceTable,SurveyHistory,SurveyPreview} from "./piResourceTypes";
import {surveyCsv,surveyTemplateCsv} from "./piResourceTypes";
import "./piResources.css";

type Api=<T>(path:string,options?:RequestInit)=>Promise<T>;
const endpoint="/planetary-industry/resources";
const stamp=(n:number|null)=>n ? new Date(n*1000).toLocaleString() : "Not imported";
const errorText=(e:unknown)=>e instanceof Error ? e.message : "The request failed. Please try again.";
const roman=(value:number)=>{
  const parts:[[number,string],...Array<[number,string]>]=[[100,"C"],[90,"XC"],[50,"L"],[40,"XL"],[10,"X"],[9,"IX"],[5,"V"],[4,"IV"],[1,"I"]];
  let remaining=value,result="";
  for(const [unit,symbol] of parts){while(remaining>=unit){result+=symbol;remaining-=unit;}}
  return result;
};
const planetLabel=(planet:PlanetResourceRow)=>planet.number ? `${planet.system} ${roman(planet.number)}` : planet.name;

export function PlanetResources({api}:{api:Api}) {
  const [data,setData]=useState<ResourceTable|null>(null),[error,setError]=useState<string|null>(null),[loading,setLoading]=useState(false);
  const [q,setQ]=useState(""),[kind,setKind]=useState(""),[region,setRegion]=useState(""),[center,setCenter]=useState(""),[jumps,setJumps]=useState("3");
  const [resource,setResource]=useState(""),[minimum,setMinimum]=useState(""),[coverage,setCoverage]=useState("all"),[metric,setMetric]=useState("density"),[measured,setMeasured]=useState(true);
  const [sort,setSort]=useState("system"),[direction,setDirection]=useState("asc"),[offset,setOffset]=useState(0),[reload,setReload]=useState(0),[busy,setBusy]=useState(false),[message,setMessage]=useState("");
  const [editor,setEditor]=useState(false),[selected,setSelected]=useState<PlanetResourceRow|null>(null),[text,setText]=useState(""),[values,setValues]=useState<Record<string,string>>({});
  const [scope,setScope]=useState<"personal"|"shared">("personal"),[observed,setObserved]=useState(new Date().toISOString().slice(0,10)),[notes,setNotes]=useState(""),[preview,setPreview]=useState<SurveyPreview|null>(null);
  const [reportedSize,setReportedSize]=useState(""),[sizeBasis,setSizeBasis]=useState("unspecified"),[pocoTax,setPocoTax]=useState("");
  const [history,setHistory]=useState<{name:string;rows:SurveyHistory[]}|null>(null);
  const request=useRef<AbortController|null>(null),autoRefresh=useRef(false),editorRevision=useRef(0);
  const fileInput=useRef<HTMLInputElement|null>(null);
  const editorPanel=useRef<HTMLElement|null>(null),historyPanel=useRef<HTMLElement|null>(null);
  useEffect(()=>{
    const controller=new AbortController();request.current?.abort();request.current=controller;
    const timer=window.setTimeout(()=>{
      setLoading(true);setError(null);
      const params=new URLSearchParams({q,planet_type:kind,region,center,jumps,resource,coverage,metric,sort,direction,offset:String(offset),limit:"50"});
      if(minimum!==""&&resource)params.set("minimum",minimum);
      void api<ResourceTable>(endpoint+"?"+params,{signal:controller.signal}).then(result=>{if(!controller.signal.aborted)setData(result);})
        .catch(e=>{if(!controller.signal.aborted)setError(errorText(e));}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    },250);
    return ()=>{window.clearTimeout(timer);controller.abort();};
  },[api,q,kind,region,center,jumps,resource,minimum,coverage,metric,sort,direction,offset,reload]);
  useEffect(()=>{
    if(!data?.provider.refreshing)return;
    const timer=window.setTimeout(()=>setReload(n=>n+1),4000);return()=>window.clearTimeout(timer);
  },[data]);
  useEffect(()=>{
    if(!data?.capabilities.refresh||autoRefresh.current||data.provider.refreshing||data.provider.next_refresh_at>Date.now()/1000)return;
    autoRefresh.current=true;void refreshCommunity();
  },[data]);
  useEffect(()=>{
    if(!editor)return;
    requestAnimationFrame(()=>editorPanel.current?.scrollIntoView({behavior:"smooth",block:"start"}));
  },[editor]);
  useEffect(()=>{
    if(!history)return;
    requestAnimationFrame(()=>historyPanel.current?.scrollIntoView({behavior:"smooth",block:"start"}));
  },[history]);
  function filter(set:(v:string)=>void,value:string){set(value);setOffset(0);}
  function column(value:string){setDirection(sort===value&&direction==="desc"?"asc":"desc");setSort(value);setOffset(0);}
  function invalidate(){editorRevision.current++;setPreview(null);setMessage("");}
  async function refreshCommunity(){
    setBusy(true);setError(null);
    try{const result=await api<ResourceTable['provider']>(endpoint+"/refresh",{method:"POST",body:"{}"});setMessage(result.error??(result.refreshing?"Another refresh is running; showing saved observations.":"Community cache checked. Local surveys are preserved."));setReload(n=>n+1);}
    catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  function openEditor(planet:PlanetResourceRow|null){invalidate();setSelected(planet);setEditor(true);setValues({});setReportedSize("");setSizeBasis("unspecified");setPocoTax("");setText("");setNotes("");setScope("personal");setError(null);}
  async function inspect(){
    const revision=editorRevision.current;setBusy(true);setError(null);setPreview(null);
    try{const result=await api<SurveyPreview>(endpoint+"/surveys/preview",{method:"POST",body:JSON.stringify({text:selected?surveyCsv(selected.planet_id,values,reportedSize,sizeBasis,pocoTax):text,scope,observed_on:observed,notes})});if(revision===editorRevision.current)setPreview(result);}
    catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  async function apply(){
    if(!preview)return;setBusy(true);setError(null);
    try{const result=await api<{applied:number;observations:number;sizes?:number;poco_taxes?:number}>(`${endpoint}/surveys/${preview.id}/apply`,{method:"POST",body:"{}"});setMessage(`Saved ${result.observations} resource observations, ${result.sizes??0} reported sizes, and ${result.poco_taxes??0} POCO tax values. Survey history retained.`);setPreview(null);setEditor(false);setReload(n=>n+1);}
    catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  async function clear(){
    if(!selected||!data)return;setBusy(true);setError(null);
    try{await api(`${endpoint}/${selected.planet_id}/clear`,{method:"POST",body:JSON.stringify({scope,revision:data.revisions[scope]})});setMessage("Override cleared. Inherited observations restored; history retained.");setEditor(false);setPreview(null);setReload(n=>n+1);}
    catch(e){setError(errorText(e));}finally{setBusy(false);}
  }
  async function showHistory(planet:PlanetResourceRow){
    setError(null);try{const result=await api<{surveys:SurveyHistory[]}>(`${endpoint}/${planet.planet_id}/history`);setHistory({name:planet.name,rows:result.surveys});}catch(e){setError(errorText(e));}
  }
  function downloadTemplate(){
    if(!data)return;const body=surveyTemplateCsv(data.resources);
    const url=URL.createObjectURL(new Blob([body],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="eqm-planet-survey-template.csv";a.click();URL.revokeObjectURL(url);
  }
  async function importFile(file:File){
    if(file.size>1000000){setError("Use a file smaller than 1 MB.");return;}
    openEditor(null);const revision=editorRevision.current;setBusy(true);
    try{const value=await file.text();if(revision===editorRevision.current){setText(value);invalidate();}}
    catch{setError("Could not read the selected file.");}finally{setBusy(false);}
  }
  const names=Object.fromEntries((data?.resources??[]).map(r=>[r.key,r.name]));
  return <section className="pi-resource-page" aria-label="Planet resource database">
    <div className="section-heading"><div><h3><Globe2 size={20}/>Planet Resources</h3><p>Compare resource surveys across planets. Unknown means unobserved, not zero yield.</p></div><div className="button-row compact">
      <button type="button" onClick={()=>setReload(n=>n+1)} disabled={loading}><RefreshCw size={15}/>Reload saved data</button>
      {data?.capabilities.refresh&&<button type="button" onClick={()=>void refreshCommunity()} disabled={busy}><RefreshCw size={15}/>{busy?"Checking…":"Check community data"}</button>}
      {data?.capabilities.personal&&<button type="button" onClick={()=>openEditor(null)}><Upload size={15}/>Paste surveys</button>}
      {data?.capabilities.personal&&<><button type="button" disabled={busy} onClick={()=>fileInput.current?.click()}><Upload size={15}/>Import CSV/TSV</button><input ref={fileInput} hidden type="file" aria-label="Import planet survey file" accept=".csv,.tsv,text/csv,text/tab-separated-values" onChange={e=>{const file=e.target.files?.[0];if(file)void importFile(file);e.target.value="";}}/></>}
      <button type="button" disabled={!data} onClick={downloadTemplate}><Download size={15}/>Download CSV template</button>
    </div></div>
    {error&&<p className="mini-alert" role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
    <p className="muted">Download the CSV template, fill one row per planet, then choose Import CSV/TSV to review before saving. Blank readings preserve existing data; use 0 only for a measured zero. POCO Tax % is your customs-office export/import tax observation, not an SDE value.</p>
    {data&&<div className="pi-resource-source"><strong>Community data: {stamp(data.provider.fetched_at)}</strong><span>{data.provider.refreshing?"Refresh in progress":data.provider.stale?"Stale or not imported":"Saved snapshot"} · next check {stamp(data.provider.next_refresh_at||null)}</span>
      <span>{data.provider.summary?`${data.provider.summary.matched.toLocaleString()} provider planets matched · ${data.provider.summary.unresolved.toLocaleString()} unresolved`:"No community snapshot imported yet"}</span>
      {!!data.provider.summary?.rejected&&<span role="status">{data.provider.summary.rejected.toLocaleString()} invalid provider rows excluded; any earlier saved observations were retained.</span>}
      {data.provider.error&&<p role="alert">{data.provider.error}</p>}
      <small>Source: <a href={data.provider.url} target="_blank" rel="noreferrer">eveindustry.net community observations</a>. Survey dates are unknown; import time is not a survey date. Your surveys take priority over shared surveys and community data.</small>
    </div>}
    <div className="pi-resource-filters">
      <label>Search<input aria-label="Search planet resources" placeholder="System, planet, type, constellation or region" value={q} onChange={e=>filter(setQ,e.target.value)}/></label>
      <label>Planet type<select aria-label="Planet type" value={kind} onChange={e=>filter(setKind,e.target.value)}><option value="">All types</option>{["Barren","Gas","Ice","Lava","Oceanic","Plasma","Storm","Temperate"].map(k=><option key={k}>{k}</option>)}</select></label>
      <label>Region<select aria-label="Region" value={region} onChange={e=>filter(setRegion,e.target.value)}><option value="">All regions</option>{data?.regions.map(r=><option key={r}>{r}</option>)}</select></label>
      <label>Near system<input aria-label="Nearby system" placeholder="Exact system name, or leave blank" value={center} onChange={e=>filter(setCenter,e.target.value)}/></label>
      <label>Maximum gate jumps<input type="number" min="0" max="20" value={jumps} onChange={e=>filter(setJumps,e.target.value)}/></label>
      <label>Resource<select aria-label="Resource" value={resource} onChange={e=>{filter(setResource,e.target.value);setMinimum("");}}><option value="">Any P0</option>{data?.resources.map(r=><option key={r.key} value={r.key}>{r.name}</option>)}</select></label>
      <label>Minimum surveyed density %<input type="number" min="0" max="100" disabled={!resource} value={minimum} onChange={e=>filter(setMinimum,e.target.value)}/></label>
      <label>Coverage<select aria-label="Coverage" value={coverage} onChange={e=>filter(setCoverage,e.target.value)}><option value="all">All SDE planets</option><option value="observed">Has surveys</option><option value="missing">Needs surveys</option></select></label>
      <label>Resource sort uses<select aria-label="Resource sort uses" value={metric} onChange={e=>filter(setMetric,e.target.value)}><option value="density">Surveyed density %</option><option value="measured">Community yield index</option></select></label>
    </div>
    <div className="pi-resource-type-chips" aria-label="Filter by planet type">{["", "Barren", "Gas", "Ice", "Lava", "Oceanic", "Plasma", "Storm", "Temperate"].map(t=><button type="button" key={t} aria-pressed={kind===t} className={`pi-planet-tag pi-planet-${t.toLowerCase()}`} onClick={()=>filter(setKind,t)}>{t||"All types"}</button>)}</div>
    <p className="pi-resource-help">The shading compares surveyed density on a fixed 0–100% scale. SDE radius and diameter are canonical geometry. Reported size preserves your source’s units and basis without replacing the SDE.</p>
    <p className="pi-resource-help">Click a column to sort. Personal and shared survey dates appear on hover. <label><input type="checkbox" checked={measured} onChange={e=>setMeasured(e.target.checked)}/>Show ⚡ community yield indices and sample counts</label> These indices are not density percentages or guaranteed output. Your ECU projections remain in Colonies &amp; supply.</p>
    {loading&&<p role="status">Loading saved planet observations…</p>}
    {data&&<><p>{data.total.toLocaleString()} matching planets · {data.catalog_planets.toLocaleString()} in the local SDE</p>
      {!data.catalog_planets&&<p className="mini-alert">Planet data is missing. Import the SDE before surveying or matching community planets.</p>}
      <div className="pi-resource-scroll" role="region" aria-label="Planet resource comparison" tabIndex={0}><table className="pi-resource-table"><thead><tr>
        {[['system','System'],['number','Planet (full name)'],['planet_type','Type'],['radius_km','Radius (SDE km)'],['diameter_km','Diameter (SDE km)'],['reported_size_km','Reported size (km)'],['constellation','Constellation'],['region','Region'],['jumps','Jumps'],...(data.resources.map(r=>[r.key,r.name])),['poco_tax_percent','POCO Tax %']].map(([key,name])=><th key={key} scope="col" aria-sort={sort===key?(direction==='asc'?'ascending':'descending'):'none'}><button type="button" onClick={()=>column(key)}>{data.resources.find(r=>r.key===key)?.type_id&&<img className="pi-resource-icon" alt="" src={`https://images.evetech.net/types/${data.resources.find(r=>r.key===key)!.type_id}/icon?size=32`}/>}<span>{name}</span> {sort===key?(direction==='asc'?'↑':'↓'):'↕'}</button></th>)}<th className="pi-resource-actions" scope="col">Edit / history</th>
      </tr></thead><tbody>{data.planets.map(p=><tr key={p.planet_id}><th scope="row">{p.system}</th><td title={`${p.name} · ID ${p.planet_id}`}><strong>{planetLabel(p)}</strong><small>Planet ID {p.planet_id}</small>{data.capabilities.personal&&<button type="button" className="pi-inline-edit" onClick={()=>openEditor(p)}>Edit values</button>}</td><td><span className={`pi-planet-tag pi-planet-${p.planet_type.toLowerCase()}`}>{p.type_id&&<img className="pi-resource-icon" alt="" src={`https://images.evetech.net/types/${p.type_id}/icon?size=32`}/>} {p.planet_type}</span></td><td>{p.radius_km?.toLocaleString()??'—'}</td><td>{p.diameter_km?.toLocaleString()??'—'}</td><td title={p.reported_size?`${p.reported_size.source} / ${p.reported_size.basis} / ${p.reported_size.notes}`:'No reported size'}>{p.reported_size_km?.toLocaleString()??'—'}{p.reported_size&&<small>{p.reported_size.basis==='unspecified'?'Basis unspecified':p.reported_size.basis}</small>}</td><td>{p.constellation??'Unknown'}</td><td>{p.region??'Unknown'}</td><td>{p.jumps??'—'}</td>
        {data.resources.map(r=>{const cell=p.cells[r.key],d=cell?.density;return <td key={r.key} style={d?{backgroundColor:`hsl(${Math.max(0,Math.min(100,d.value))*1.45} 65% 35% / .24)`}:undefined} className={d&&d.source!=='community'?'pi-resource-local':''}>
          {d?<span className="pi-density" title={`${d.source==='personal'?'Personal':d.source==='shared'?'Shared':'Community'} survey · ${d.observed_on??'observation date unknown'}${d.notes?' · '+d.notes:''}${d.source==='community'?' · fetched '+stamp(p.provider_fetched_at)+(p.provider_stale?' (stale)':''):''}`}>{d.value.toLocaleString(undefined,{maximumFractionDigits:2})}%{d.source!=='community'&&<small>{d.source==='personal'?'Mine':'Shared'}</small>}</span>:<span title={cell?'No survey recorded':'Not available on this planet type'}>{cell?'—':'N/A'}</span>}
        {measured&&cell?.measured&&<small className="pi-yield-index" title="Third-party normalized pooled extraction output; not a surveyed density">⚡ {cell.measured.index.toLocaleString()} index · n={cell.measured.samples}</small>}
          </td>;})}<td title={p.poco_tax?p.poco_tax.source+' observation · '+p.poco_tax.observed_on:'No local POCO tax recorded'}>{p.poco_tax_percent!=null?`${p.poco_tax_percent.toLocaleString(undefined,{maximumFractionDigits:2})}%`:'—'}{p.poco_tax&&<small>{p.poco_tax.source==='personal'?'Mine':'Shared'}</small>}</td><td className="pi-resource-actions">{data.capabilities.personal&&<button type="button" onClick={()=>openEditor(p)}>Edit planet survey</button>}<button type="button" onClick={()=>void showHistory(p)}><History size={14}/>History</button></td></tr>)}</tbody></table></div>
      {!data.planets.length&&<p>No planets match these filters. Try a broader search or add surveys for an unobserved planet.</p>}
      <div className="button-row"><button type="button" disabled={!offset||loading} onClick={()=>setOffset(Math.max(0,offset-50))}>Previous</button><span>{data.total?offset+1:0}–{Math.min(offset+50,data.total)} of {data.total.toLocaleString()}</span><button type="button" disabled={offset+50>=data.total||loading} onClick={()=>setOffset(offset+50)}>Next</button></div>
    </>}
    {editor&&data&&<section ref={editorPanel} className="pi-resource-editor" aria-label="Survey editor" tabIndex={-1}><div className="section-heading"><h4>{selected?`Edit ${planetLabel(selected)}`:'Import or paste planet surveys'}</h4><button type="button" onClick={()=>{invalidate();setEditor(false);}}>Close editor</button></div>
      <p>Enter one planet’s scan here. Each P0 resource has its own field, so you can correct Base Metals, Microorganisms, or any other resource independently. Blank cells preserve existing values; zero is a measured zero.</p>
      <div className="pi-resource-filters"><label>Visibility<select aria-label="Visibility" value={scope} onChange={e=>{setScope(e.target.value as typeof scope);invalidate();}}><option value="personal">Personal — only me</option>{data.capabilities.shared&&<option value="shared">Shared — everyone with PI access</option>}</select></label>
        <label>Survey date<input type="date" value={observed} onChange={e=>{setObserved(e.target.value);invalidate();}}/></label>
        <label>Notes<input maxLength={500} value={notes} onChange={e=>{setNotes(e.target.value);invalidate();}}/></label></div>
      {selected&&<div className="pi-resource-filters"><label>Reported size (km)<input aria-label="Reported size (km)" type="number" min="0" max="10000000" step="any" value={reportedSize} placeholder={selected.reported_size_km?.toString()??"Optional"} onChange={e=>{setReportedSize(e.target.value);invalidate();}}/></label><label>Reported size basis<select aria-label="Reported size basis" value={sizeBasis} onChange={e=>{setSizeBasis(e.target.value);invalidate();}}><option value="unspecified">Unspecified by source</option><option value="radius">Radius</option><option value="diameter">Diameter</option></select></label><label>POCO Tax %<input aria-label="POCO Tax percent" type="number" min="0" max="100" step="0.01" value={pocoTax} placeholder={selected.poco_tax_percent!=null?String(selected.poco_tax_percent):"Optional"} onChange={e=>{setPocoTax(e.target.value);invalidate();}}/></label></div>}
      {selected?<div className="pi-resource-filters">{selected.resources.map(k=><label key={k}>{names[k]} %<input aria-label={`Survey ${names[k]}`} type="number" min="0" max="100" step="any" placeholder={selected.cells[k]?.density?`Current: ${selected.cells[k].density!.value}%`:'Unobserved'} value={values[k]??''} onChange={e=>{setValues(v=>({...v,[k]:e.target.value}));invalidate();}}/></label>)}</div>:<><p>Paste CSV or spreadsheet columns: <code>System, Planet, Aqueous Liquids, …</code>, or <code>Planet ID, Resource, Density</code>. Planet numbers may be Roman or numeric. Maximum 1,000 rows; optional Planet Type, Reported Size km, Size Basis, Observed On and Notes columns. Use unspecified for an unknown size basis. Blank densities preserve previous readings; they never become zero.</p><label>Load a CSV or TSV file<input type="file" accept=".csv,.tsv,text/csv,text/tab-separated-values" onChange={e=>{const file=e.target.files?.[0];if(file)void importFile(file);e.target.value="";}}/></label><textarea aria-label="Survey CSV or spreadsheet" rows={8} value={text} onChange={e=>{setText(e.target.value);invalidate();}}/></>}
      <div className="button-row"><button type="button" disabled={busy||!observed} onClick={()=>void inspect()}>Preview survey changes</button>{selected&&((scope==='personal'&&selected.personal_override)||(scope==='shared'&&selected.shared_override))&&<button type="button" disabled={busy} onClick={()=>void clear()}>Clear {scope} override; use inherited values</button>}</div>
      {preview&&<section aria-label="Survey import preview"><h4>Review {preview.observations} resource observations / {preview.sizes??0} sizes / {preview.poco_taxes??0} POCO taxes · {preview.scope==='personal'?'Personal':'Shared'}</h4><p>Review these observations before saving. This preview expires in 15 minutes.</p><div className="pi-resource-scroll"><table><thead><tr><th>Planet</th><th>Observed</th><th>Values</th><th>Reported size</th><th>POCO Tax</th><th>Notes</th></tr></thead><tbody>{preview.rows.slice(0,100).map((r,i)=><tr key={i}><td>{r.name}</td><td>{r.observed_on}</td><td>{Object.entries(r.densities).map(([k,v])=>`${names[k]}: ${v}%`).join(' · ')}</td><td>{r.reported_size_km!=null?`${r.reported_size_km.toLocaleString()} km / ${r.size_basis}`:'—'}</td><td>{r.poco_tax_percent!=null?`${r.poco_tax_percent}%`:r.poco_tax_basis==='inherit'?'Clear':'—'}</td><td>{r.notes}</td></tr>)}</tbody></table></div>{preview.rows.length>100&&<p>First 100 rows shown; {preview.rows.length} rows will be saved.</p>}<button type="button" disabled={busy} onClick={()=>void apply()}>Apply reviewed surveys</button></section>}
    </section>}
    {history&&<section ref={historyPanel} className="pi-resource-editor" aria-label="Survey history" tabIndex={-1}><div className="section-heading"><h4>{history.name} — latest 50 visible survey changes</h4><button type="button" onClick={()=>setHistory(null)}>Close history</button></div>{!history.rows.length&&<p>No local surveys yet. Community observation dates are not supplied by the provider.</p>}{history.rows.map(r=><article key={r.id}><strong>{r.scope==='personal'?'Personal':'Shared'} · observed {r.observed_on}</strong><p>{Object.entries(r.densities).map(([k,v])=>`${names[k]??k}: ${v===null?'override cleared':v+'%'}`).join(' · ')}</p><p>{r.size_basis==='inherit'?'Reported size override cleared':r.reported_size_km!=null?`Reported size: ${r.reported_size_km.toLocaleString()} km / ${r.size_basis}`:''}{r.poco_tax_basis==='inherit'?' · POCO tax override cleared':r.poco_tax_percent!=null?` · POCO tax: ${r.poco_tax_percent}%`:''}</p><small>{r.notes} · saved {new Date(r.created_at).toLocaleString()}</small></article>)}</section>}
  </section>;
}
