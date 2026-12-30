import {useState} from "react";
import type {Target} from "./types";
import "./fleetIntel.css";

type Rank = {name:string;count:number};
type Ship = {name:string;role:string;id:number};
type Stats = {days:number;start:string;end:string;kills:number;losses:number;destroyed:number|null;lost:number|null;
  missing:number;efficiency:number|null;engagements:number;fleets:number;median:number|null;capitals:number;
  structures:number;structures_lost:number;smartbombs:number;internal:number};
type WindowStats = Stats & {leading:Rank[];systems:Rank[]};
type Comp = {name:string;counts:number[];shares:(number|null)[];series:number[];trend:string;median:number;
  first:string;last:string;evidence:number[];ships:(Ship & {seen:number;typical:number;low:number;high:number})[]};
type Battle = {start:string;end:string;systems:string[];name:string;size:number;system_id:number;stats:Stats;
  confidence:string;timeline:{at:string;system:string;id:number;loss:boolean;hull:string;isk:number|null}[];
  partners:number[];enemies:number[];capitals:string[];capital_delay:number|null;structure:boolean;
  ships:(Ship & {count:number})[];evidence:number[]};
export type Fleet = {start:string;end:string;summary:string[];notice:string;confidence:string;limited:boolean;
  coverage:{month:string;status:string;checked_at:string|null;through:string|null}[];
  windows:WindowStats[];periods:WindowStats[];compositions:Comp[];pairs:{a:string;b:string;count:number}[];
  areas:(Rank & {region:string;space:string;hours:number[]})[];battles:Battle[];
  unknown_targets:number;structure_fights:number;structure_capitals:number;structure_groups:Rank[];structure_targets:Rank[];
  capital_systems:Rank[];delayed_capitals:number;median_delay:number|null;
  sizes:Rank[];regions:Rank[];space:Rank[];weekdays:Rank[];hours:Rank[];capitals:Rank[];
  capital_hours:Rank[];structure_hours:Rank[];targets:Rank[];structures:Rank[];
  partners:(Rank & {id:number})[];enemies:(Rank & {id:number})[];support:(Rank & {id:number})[]};
const stamp = (at:string)=>at.slice(0,16).replace("T"," ");
const number = (n:number|null)=>n==null?"—":n.toLocaleString("en-US");
const isk = (n:number|null)=>n==null?"—":n.toLocaleString("en-US",{notation:"compact",maximumFractionDigits:2});
const pct = (n:number|null)=>n==null?"—":n+"%";
const hour = (h:number|string)=>String(h).padStart(2,"0")+":00";
const tabs = ["Overview","Compositions","Operations","Engagements"] as const;

function Evidence({ids}:{ids:number[]}) {
  return <div className="fi-links">{ids.map(id=><a key={id} href={`https://zkillboard.com/kill/${id}/`} target="_blank" rel="noreferrer">#{id}</a>)}</div>;
}
function Ranks({title,rows,utc=false}:{title:string;rows:Rank[];utc?:boolean}){
  const max=Math.max(1,...rows.map(r=>r.count));
  return <div className="fi-ranks"><h4>{title}</h4>{!rows.length&&<small>None observed</small>}{rows.map((r,i)=>
    <div key={i}><span>{utc?hour(r.name):r.name}</span><b>{number(r.count)}</b><i style={{width:100*r.count/max+"%"}}/></div>)}</div>;
}
function Overview({fleet:f}:{fleet:Fleet}){
  const rows:[string,(w:Stats)=>string][]=[
    ["Kills",w=>number(w.kills)],["Losses",w=>number(w.losses)],["ISK destroyed",w=>isk(w.destroyed)],["ISK lost",w=>isk(w.lost)],
    ["ISK efficiency",w=>pct(w.efficiency)],["Unpriced records",w=>number(w.missing)],["Engagements",w=>number(w.engagements)],
    ["Multi-pilot groups",w=>number(w.fleets)],["Median group size",w=>number(w.median)],["Capital engagements",w=>number(w.capitals)],
    ["Structures killed",w=>number(w.structures)],["Structures lost",w=>number(w.structures_lost)],["Smartbomb kills",w=>number(w.smartbombs)],
    ["Internal losses",w=>number(w.internal)]];
  const peak=Math.max(...f.periods.map(p=>p.engagements),1);
  return <div className="fi-columns">
    <div><h4>Rolling windows</h4><div className="fi-scroll"><table><thead><tr><th>Observed</th>{f.windows.map(w=><th key={w.days}>{w.days}d</th>)}</tr></thead>
      <tbody>{rows.map(([name,get])=><tr key={name}><th>{name}</th>{f.windows.map(w=><td key={w.days}>{get(w)}</td>)}</tr>)}</tbody></table></div>
      <small>Unpriced kills and losses leave efficiency unknown. Internal kills count as losses only.</small>
    </div>
    <div><h4>Engagements by 30-day period</h4><div className="fi-timeline">{f.periods.map(p=>
      <div key={p.start} title={stamp(p.start)+" – "+stamp(p.end)+" UTC"}><b>{number(p.engagements)}</b>
      <i style={{height:(p.engagements/peak)*112+"px"}}/><span>{p.start.slice(5,10)}</span></div>)}</div>
      <div className="fi-scroll"><table><thead><tr><th>Start UTC</th><th>Lead hull</th><th>Top system</th><th>K / L</th></tr></thead>
      <tbody>{f.periods.map(p=><tr key={p.start}><th>{p.start.slice(5,10)}</th><td>{p.leading[0]?.name??"—"}</td>
        <td>{p.systems[0]?.name??"—"}</td><td>{number(p.kills)} / {number(p.losses)}</td></tr>)}</tbody></table></div>
      <small>Independent periods, oldest first. Fights count at first contact. Individual kills count at their event time.</small>
    </div>
  </div>;
}
function Compositions({fleet:f}:{fleet:Fleet}){
  return <><h4>Recurring groups · {number(f.windows[0].fleets)} multi-pilot engagements</h4>
    <p>Grouped by the leading non-support hull. Shares use all multi-pilot engagements in each window. Trends compare the last two independent 30-day periods.</p>
    {f.compositions.map((c,i)=><details className="fi-group" key={c.name} open={i===0}>
      <summary><strong>{c.name}</strong> · {c.counts[0]} engagements · {c.median} median pilots <em>{c.trend}</em></summary>
      <div className="fi-shares">{c.counts.map((v,j)=><span key={j}>{f.windows[j].days}d <b>{pct(c.shares[j])}</b> ({v})</span>)}</div>
      <div className="fi-hulls">{c.ships.map(s=><div key={s.id}>
        <img width="42" height="42" alt="" loading="lazy" referrerPolicy="no-referrer" src={`https://images.evetech.net/types/${s.id}/icon?size=64`} onError={e=>e.currentTarget.hidden=true}/>
        <div><strong>{s.name}</strong><small>{s.role} · {s.seen}/{c.counts[0]} fights</small><small>Median {s.typical} · range {s.low}–{s.high}</small></div></div>)}</div>
      <small>When present · {stamp(c.first)} to {stamp(c.last)} UTC · recent examples</small><Evidence ids={c.evidence}/>
    </details>)}
    <Ranks title="Ships seen together · engagements" rows={f.pairs.map(p=>({name:p.a+" + "+p.b,count:p.count}))}/>
    <small>Each pilot counts once per fight, using the hull seen most often. The pair comparison uses up to 24 common hull types per fight. Support roles are inferred from hull class.</small>
  </>;
}
function Operations({fleet:f}:{fleet:Fleet}){
  const [focus,setFocus]=useState(0);
  const area=f.areas[focus]??f.areas[0];
  const max=Math.max(...f.areas.flatMap(a=>a.hours),1);
  return <><h4>Where they fight · PvP records by UTC hour</h4>
    <div className="fi-scroll"><div className="fi-heat"><div><b>System</b>{Array.from({length:24},(_,h)=><small key={h}>{String(h).padStart(2,"0")}</small>)}</div>
    {f.areas.map((a,i)=><button type="button" key={i} aria-pressed={area===a} onClick={()=>setFocus(i)}><span>{a.name}</span>
      {a.hours.map((n,h)=><i key={h} title={hour(h)+" UTC · "+number(n)} style={{background:`rgba(75,205,194,${0.05+0.95*n/max})`}}>{n||""}</i>)}</button>)}</div></div>
    {area&&<p><b>{area.name}</b> · {area.region} · {area.space} · {number(area.count)} records · peak {hour(area.hours.indexOf(Math.max(...area.hours)))} UTC</p>}
    <h4>Structure warfare and capital timing</h4>
    <p>{f.structure_fights} engagements include structure kills, {f.structure_capitals} with observed capitals.
      {f.unknown_targets>0&&" "+f.unknown_targets+" victim classes are unknown."}
      {f.delayed_capitals>0&&" In "+f.delayed_capitals+" fights the first capital appeared at least one minute after contact, with a median delay of "+f.median_delay+" minutes."}</p>
    <div className="fi-rank-grid">
      <Ranks title="Structure targets" rows={f.structure_targets}/><Ranks title="Structure fights · lead hull" rows={f.structure_groups}/>
      <Ranks title="Capital fights · first system" rows={f.capital_systems}/>
      <Ranks title="Regions" rows={f.regions}/><Ranks title="Space" rows={f.space}/><Ranks title="Victim hulls" rows={f.targets}/>
      <Ranks title="Structure kills" rows={f.structures}/><Ranks title="Weekdays" rows={f.weekdays}/><Ranks title="Peak UTC hours" rows={f.hours} utc/>
      <Ranks title="Observed pilots per fight" rows={f.sizes}/><Ranks title="Capital engagements" rows={f.capitals}/>
      <Ranks title="Capital fights · start UTC" rows={f.capital_hours} utc/><Ranks title="Structure events · UTC" rows={f.structure_hours} utc/>
      <Ranks title="Co-attackers · fights" rows={f.partners}/><Ranks title="Opponents · fights" rows={f.enemies}/><Ranks title="Capital co-attackers" rows={f.support}/>
    </div></>;
}
function Engagements({fleet:f}:{fleet:Fleet}){
  const [filter,setFilter]=useState("All");
  const bs=f.battles.filter(b=>filter==="All"||(filter==="Capitals"?b.capitals.length:b.structure));
  const org=(id:number)=>[...f.partners,...f.enemies,...f.support].find(r=>r.id===id)?.name??String(id);
  return <><h4>Reconstructed engagements · latest {f.battles.length}</h4>
    <label>Show <select value={filter} onChange={e=>setFilter(e.target.value)}>{["All","Capitals","Structures"].map(v=><option key={v}>{v}</option>)}</select></label>
    {!bs.length&&<p>No matches among these engagements.</p>}
    {bs.map((b,i)=><details className="fi-group" key={b.evidence[0]} open={i===0}>
      <summary><strong>{b.systems.join(" → ")}</strong> · {stamp(b.start)} UTC · {b.name} · {b.stats.kills} K / {b.stats.losses} L</summary>
      <p>{stamp(b.start)} – {stamp(b.end)} UTC · {b.size||"Unknown"} observed pilots · {isk(b.stats.destroyed)} ISK destroyed · {isk(b.stats.lost)} ISK lost
        {b.stats.missing>0&&` · ${b.stats.missing} unpriced`}{b.structure&&" · Structure involved"}</p>
      <p>{b.ships.map(s=>s.count+" × "+s.name).join(" · ")||"No identified hulls"}</p>
      {!!b.capitals.length&&<p>{b.capitals.join(", ")} · first observed at +{b.capital_delay} min</p>}
      <p>Co-attackers · {b.partners.map(org).join(", ")||"Unknown"}<br/>Opponents · {b.enemies.map(org).join(", ")||"Unknown"}</p>
      <a target="_blank" rel="noreferrer" href={`https://zkillboard.com/related/${b.system_id}/${stamp(b.start).replace(/\D/g,"")}/`}>Open related battle on zKill ↗</a>
      <small>{b.confidence} · first 40 killmails</small>
      <div className="fi-scroll"><table><thead><tr><th>Time UTC</th><th>System</th><th>Side</th><th>Victim hull</th><th>ISK</th></tr></thead>
        <tbody>{b.timeline.map(e=><tr key={e.id}><th><a href={`https://zkillboard.com/kill/${e.id}/`} target="_blank" rel="noreferrer">{stamp(e.at)}</a></th>
          <td>{e.system}</td><td>{e.loss?"Loss":"Kill"}</td><td>{e.hull}</td><td>{isk(e.isk)}</td></tr>)}</tbody></table></div>
    </details>)}</>;
}
export function FleetIntel({fleet:f,target}:{fleet:Fleet;target:Target}){
  const [tab,setTab]=useState<typeof tabs[number]>("Overview");
  const checked=f.coverage.filter(r=>r.status==="checked").length;
  function download(){
    const url=URL.createObjectURL(new Blob([JSON.stringify({target,fleet:f},null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download=`fleet-${target.kind}-${target.eve_id}.json`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <section className="fi panel" aria-label="Fleet intelligence">
    <div className="fi-head"><div><span className="eyebrow">{target.name} · 180 DAYS</span><h3>Fleet intelligence</h3></div>
      <button type="button" onClick={download}>Export JSON</button></div>
    <details className="fi-coverage"><summary>{stamp(f.start)} – {stamp(f.end)} UTC · {checked}/{f.coverage.length} months checked · {f.confidence} confidence</summary>
      {f.coverage.map(r=><small key={r.month}>{r.month} · {r.status}{r.checked_at&&" · checked "+stamp(r.checked_at)}{r.through&&" · through "+stamp(r.through)} UTC</small>)}
      <small>Confidence reflects feed coverage, identified victim classes and group sample size. Checked months can still have missing killmails.</small>
      <small>Fights require an overlapping pilot or opponent within 30 minutes in the same system, or two shared pilots across a gate within 10 minutes. Each fight lasts at most six hours.</small></details>
    {(checked<f.coverage.length||f.limited)&&<p className="fi-warning">{f.limited?"Analysis cap reached. ":""}Partial history. Counts are observed only. Changes in tactics remain unconfirmed.</p>}
    <p className="fi-brief">{f.summary.join(" ")}</p>
    <div className="fi-nav">{tabs.map(t=><button type="button" key={t} aria-pressed={t===tab} onClick={()=>setTab(t)}>{t}</button>)}</div>
    {tab==="Overview"?<Overview fleet={f}/>:tab==="Operations"?<Operations fleet={f}/>:tab==="Engagements"?<Engagements fleet={f}/>:<Compositions fleet={f}/>}
    <small className="fi-note">{f.notice}</small>
  </section>;
}
