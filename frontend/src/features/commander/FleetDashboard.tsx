import {useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {Activity, Crosshair, Expand, Minimize2, Truck, Pickaxe, Cpu, History, Link2} from 'lucide-react';
import {api} from '../../lib/api';
import type {Frame} from './resources';
import './fleet.css';

type Session={id:number;started:number;expires:number;received:number|null;samples:number;state:'waiting'|'live'|'offline'|'stale'};
type Laser={UpSeconds:number;DownSeconds:number;AllOffSeconds:number;CycleSeconds:number;Learned:boolean;UptimePercent:number|null};
type MiningRate={VolumeM3:number|null;ActiveM3PerSecond:number|null;SessionM3PerSecond:number|null};
const speed=(v:number|null|undefined)=>v==null?'—':v>0&&v<0.01?'<0.01':v.toFixed(2);
type MiningRates={Total:MiningRate;ByOre:Record<string,MiningRate>};
type Miner={Rates?:MiningRates|null;Pilot:string;Role:string;Units:number;BonusUnits:number;Cycles:number|null;Recent:number|null;Warning:boolean;Lasers:Laser|null;Ores:Record<string,number>};
type Trip={Trips:number;Completed:number;Jumps:number;TotalSeconds:number|null;Last:string|null;Origin:string|null;Destination:string|null;Elapsed:number|null;Gap:boolean};
type Recorder={Slot:number;Pilot:string;State:string;Dealt:number;Taken:number;OutgoingHits:number;IncomingHits:number;LargestOutgoing:number|null;LargestIncoming:number|null;Unclassified:number;CombatSeconds:number|null;Hauling:Trip|null};
type Timing={Pilot:string;TrackedSeconds:number;IdleSeconds:number;UnknownSeconds:number;LaserSeconds:number;IdleLaserSeconds:number};
type Manual={ActiveSeconds:number;SharedPauseSeconds:number;UnknownSeconds:number;ExcludedSeconds:number;Pilots:Timing[]};
type Sample={Manual?:Manual|null;Sequence:number;Finished:boolean;Resource:Frame|null;Mining:{Rates?:MiningRates|null;Pilots:Miner[];ActiveSeconds:number;Running:boolean}|null;Recorders:Recorder[]};
type Counter={Label:string;Context:string|null;Value:number|null};
type Feed={session:Session|null;frame:Sample|null;counters:Counter[]};
type Point={at:number;data:Sample};
type Page={session:Session;frames:Point[];more:boolean};
const root='/commander/dashboard';
const num=(n:number|null)=>n==null?'—':n.toLocaleString();
const pct=(n:number|null)=>n==null?'—':n.toFixed(1)+'%';
const gb=(n:number|null)=>n==null?'—':(n/1024).toFixed(1)+' GiB';
const stamp=(seconds:number)=>new Date(seconds*1000).toISOString().slice(5,19).replace('T',' ')+' UTC';
function duration(t:number|null) {
  return t==null?'—':[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(n=>String(n).padStart(2,'0')).join(':');
}
function Metrics({items}:{items:[string,string][]}){
  return <div className="fleet-metrics">{items.map(([label,value])=><div key={label}><small>{label}</small><b>{value}</b></div>)}</div>
}

function Mine({data}:{data:NonNullable<Sample['Mining']>}){
  const miners=data.Pilots, lasers=miners.filter(p=>p.Lasers), total=miners.reduce((v,p)=>v+p.Units,0);
  const sum=(key:'UpSeconds'|'DownSeconds')=>lasers.reduce((v,p)=>v+p.Lasers![key],0);
  const down=sum('DownSeconds'),tracked=down+sum('UpSeconds');
  return <article className="fleet-wide">
    <h3><Pickaxe/> Moon mining <small>{miners.length} pilots · {data.Running?'Tracking':'Stopped'}</small></h3>
    <Metrics items={[['Fleet units',num(total)],['Drone units',num(miners.filter(p=>!p.Lasers).reduce((v,p)=>v+p.Units,0))],
      ['Active time',duration(data.ActiveSeconds)],['Laser downtime',pct(tracked?100*down/tracked:null)]]}/>
    <div className="fleet-scroll"><table><thead><tr>{['Pilot','Recent','Units','Active m³/s','Session m³/s','Cycles','Cycle','Up','Down','Down %','Up %'].map(c=><th key={c}>{c}</th>)}</tr></thead>
    <tbody>{miners.map(p=>{
      const l=p.Lasers, warn=p.Warning||(l&&p.Recent!=null&&p.Recent<2);
      return <tr key={p.Pilot}><td>{p.Pilot}</td>
        <td className={warn?'warn':'aqua'}>{p.Warning?'Check log':!l?'Drones':p.Recent==null?'—':p.Recent+' / 2'}</td>
        <td>{num(p.Units)}</td><td className="aqua">{speed(p.Rates?.Total.ActiveM3PerSecond)}</td>
        <td>{speed(p.Rates?.Total.SessionM3PerSecond)}</td><td>{num(p.Cycles)}</td><td>{l?l.CycleSeconds+'s':'—'}</td>
        <td>{duration(l?.UpSeconds??null)}</td><td>{duration(l?.DownSeconds??null)}</td>
        <td>{pct(l?.UptimePercent==null?null:100-l.UptimePercent)}</td><td>{pct(l?.UptimePercent??null)}</td></tr>
    })}</tbody></table></div>
    <details><summary>Ore breakdown &amp; timing</summary>
      <p>Active m³/s counts overlapping cycles once per pilot or ore. Drone timing uses estimated flight intervals. Session m³/s includes breaks from the start of tracking. Pilots with later logs start at log time. Both include bonuses.</p>
      <div className="fleet-scroll"><table><thead><tr>{['Pilot','Ore','Units','Volume (m³)','Active m³/s','Session m³/s'].map(c=><th key={c}>{c}</th>)}</tr></thead>
        <tbody>{data.Rates&&Object.entries(data.Rates.ByOre).map(([ore,r])=>
          <tr key={ore}><td><b>Fleet</b></td><td>{ore}</td><td>{num(miners.reduce((n,p)=>n+(p.Ores[ore]??0),0))}</td>
            <td>{r.VolumeM3?.toLocaleString()??'—'}</td><td className="aqua">{speed(r.ActiveM3PerSecond)}</td>
            <td>{speed(r.SessionM3PerSecond)}</td></tr>)}</tbody>
        <tbody>{miners.flatMap(p=>Object.entries(p.Ores).map(([ore,units])=>{
          const rate=p.Rates?.ByOre[ore];
          return <tr key={JSON.stringify([p.Pilot,ore])}><td>{p.Pilot}</td><td>{ore}</td><td>{num(units)}</td>
            <td>{rate?.VolumeM3?.toLocaleString()??'—'}</td><td className="aqua">{speed(rate?.ActiveM3PerSecond)}</td>
            <td>{speed(rate?.SessionM3PerSecond)}</td></tr>
        }))}</tbody>
      </table></div>
      <p>Each normal laser yield counts as one cycle. Up and down sum time across both lasers and exclude shared breaks.</p>
      {miners.map(p=><p key={p.Pilot}><b>{p.Pilot}</b> · {num(p.BonusUnits)} bonus
        {p.Lasers&&' · Both off '+duration(p.Lasers.AllOffSeconds)+(p.Lasers.Learned?' · Learned cycle':' · Manual or initial cycle')}</p>)}
    </details></article>
}

function Pilot({r}:{r:Recorder}){
  const t=r.Hauling;
  const dps=(n:number)=>r.CombatSeconds&&r.CombatSeconds>1?(n/r.CombatSeconds).toFixed(1):'—';
  return <article><h3>{t?<Truck/>:<Crosshair/>}{t?'Hauling':'Combat'} <small>{r.State}</small></h3>
    <strong>{r.Pilot}</strong>
    {t?<><Metrics items={[['Jumps',num(t.Jumps)],['Trips done',t.Completed+' / '+t.Trips],['Current / last',duration(t.Elapsed)],['Total docked trips',duration(t.TotalSeconds)]]}/>
      <p>{t.Last??'Awaiting undock'} · {t.Origin?t.Origin+' → ':''}{t.Destination??'No route yet'}{t.Gap?' · Missing leg':''}</p>
      <p>Damage dealt {num(r.Dealt)} · Taken {num(r.Taken)}</p></>:
      <Metrics items={[['Damage dealt',num(r.Dealt)],['Damage taken',num(r.Taken)],['Outgoing DPS',dps(r.Dealt)],['Incoming DPS',dps(r.Taken)]]}/>}
    <details><summary>Hit statistics</summary>
      <p>Hits out / in {num(r.OutgoingHits)} / {num(r.IncomingHits)} · Largest {num(r.LargestOutgoing)} / {num(r.LargestIncoming)} · Unclassified {num(r.Unclassified)}</p>
      <p>Combat span {duration(r.CombatSeconds)} · DPS includes pauses between hits.</p>
    </details></article>
}

function Resources({f}:{f:Frame}){
  const total=f.Clients.reduce((n,c)=>n+c.Resident,0);
  return <article className="fleet-wide"><h3><Cpu/> Client resources <small>{f.Clients.length} clients · {f.Clients.filter(c=>c.State==='Background').length} background</small></h3>
    <Metrics items={[['EVE RAM',gb(total)],['Available',gb(f.Available)],['System commit',gb(f.Commit)],['Dedicated GPU',gb(f.Video)]]}/>
    <div className="fleet-slots">{f.Clients.map(c=><div key={c.Slot} className={c.State}>
      <b>#{c.Slot} · {c.State}</b><span>{gb(c.Resident)} · {pct(c.Cpu)} CPU</span></div>)}</div>
    <details><summary>Memory, graphics &amp; paging</summary>
      <p>{gb(f.Ram)} RAM · {gb(f.Limit)} commit limit · {gb(f.Shared)} shared GPU · Commander {num(f.Commander)} MiB · Pages/s {num(f.PagesIn)} in / {num(f.PagesOut)} out</p>
      <div className="fleet-scroll"><table><thead><tr>{['Slot','RAM MiB','Private RAM','Commit','GPU','Shared','Faults/s'].map(x=><th key={x}>{x}</th>)}</tr></thead>
      <tbody>{f.Clients.map(c=><tr key={c.Slot}>{[c.Slot,c.Resident,c.PrivateResident,c.Private,c.Video,c.Shared,c.Faults].map((v,i)=><td key={i}>{num(v)}</td>)}</tr>)}</tbody></table></div>
    </details></article>
}

function Snapshot({frame,counters}:{frame:Sample;counters:Counter[]}){
  return <div className="fleet-grid">
    {!!counters.length&&<div className="fleet-wide fleet-counters">{counters.map((g,i)=><div key={i}>{g.Label} · {g.Context??'—'} <b>{num(g.Value)}</b></div>)}</div>}
    {frame.Manual&&<article className="fleet-wide"><details><summary>Saved mining report · {duration(frame.Manual.ActiveSeconds)} active · {frame.Manual.Pilots.length} pilots</summary>
      <p>Shared pause {duration(frame.Manual.SharedPauseSeconds)} · Unknown {duration(frame.Manual.UnknownSeconds)} · Excluded {duration(frame.Manual.ExcludedSeconds)}</p>
      {frame.Manual.Pilots.map((p,i)=><p key={i}><b>{p.Pilot}</b> · Tracked {duration(p.TrackedSeconds)} · Idle {duration(p.IdleSeconds)} · Unknown {duration(p.UnknownSeconds)} · Laser downtime {duration(p.IdleLaserSeconds)} / {duration(p.LaserSeconds)} ({pct(p.LaserSeconds?100*p.IdleLaserSeconds/p.LaserSeconds:null)})</p>)}
    </details></article>}
    {frame.Mining&&<Mine data={frame.Mining}/>}
    {frame.Recorders.map(r=><Pilot r={r} key={r.Slot}/>)}
    {!frame.Mining&&!frame.Manual&&!frame.Recorders.length&&<p className="fleet-wide">Start Moon mining, Record combat or Recorder 2 in Commander to see pilot statistics.</p>}
    {frame.Resource?<Resources f={frame.Resource}/>:<p className="fleet-wide warn">Resource sample unavailable</p>}
  </div>
}

function Library({open}:{open:(frames:Frame[],name:string)=>void}){
  const [rows,setRows]=useState<Session[]>([]);
  const [points,setPoints]=useState<Point[]>([]);
  const [selected,setSelected]=useState<Session>();
  const [index,setIndex]=useState(0);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const running=useRef<AbortController|null>(null);
  async function request(action:(signal:AbortSignal)=>Promise<void>){
    running.current?.abort();
    const ctl=new AbortController(); running.current=ctl; setLoading(true);setError('');
    try{await action(ctl.signal)}
    catch{if(!ctl.signal.aborted)setError('Could not read or update this history. Please retry.')}
    finally{if(!ctl.signal.aborted)setLoading(false)}
  }
  function list(older=false){
    void request(async signal=>{
      const next=await api<Session[]>(root+'/sessions'+(older?'?before='+rows[rows.length-1].id:''),{signal});
      if(!signal.aborted)setRows(older?[...rows,...next]:next)
    });
  }
  useEffect(()=>{list();return ()=>running.current?.abort()},[]);
  function review(s:Session){
    setSelected(s);setPoints([]);setIndex(0);
    void request(async signal=>{
      let after=0;
      const frames:Point[]=[];
      while(!signal.aborted){
        const page:Page=await api<Page>(root+'/sessions/'+s.id+'?after='+after,{signal});
        if(signal.aborted)return;
        frames.push(...page.frames);
        if(!page.more||frames.length>=s.samples)break;
        after=frames[frames.length-1].data.Sequence;
      }
      setPoints(frames);setIndex(Math.max(0,frames.length-1));
    });
  }
  const current=points[index];
  return <><article><h3><History/> Session history <small>Private to your account</small></h3>
    {selected?<div className="fleet-tools"><button onClick={()=>{setSelected(undefined);setPoints([]);list()}}>All sessions</button>
      {current&&<><span>{stamp(current.at)} · {index+1} / {points.length}</span>
        <button disabled={!points.some(p=>p.data.Resource)} onClick={()=>open(points.flatMap(p=>p.data.Resource?[p.data.Resource]:[]),'Session '+stamp(selected.started))}><Activity/> Focus profile</button>
        <input type="range" aria-label="Session timeline" min={0} max={points.length-1} value={index} onChange={e=>setIndex(Number(e.target.value))}/></>}
      {!loading&&!error&&!current&&<p>No samples were received.</p>}
    </div>:<>
      <p>Choose a session to replay its snapshots or compare resource use by focus state. Sessions remain in your account until deleted.</p>
      {rows.map(s=><div className="fleet-row" key={s.id}><button onClick={()=>review(s)}>{stamp(s.started)}</button>
        <span>{num(s.samples)} samples · {s.state}</span>
        {s.state==='offline'&&<button disabled={loading} onClick={()=>{
          if(window.confirm('Permanently delete this session and all its dashboard samples?'))void request(async signal=>{
            await api(root+'/sessions/'+s.id,{method:'DELETE',signal});if(!signal.aborted)setRows(rows.filter(x=>x.id!==s.id))})
        }}>Delete</button>}</div>)}
      {!loading&&!rows.length&&<p>No saved sessions yet.</p>}
      {rows.length>=30&&rows.length%30===0&&<button disabled={loading} onClick={()=>list(true)}>Older sessions</button>}
    </>}
    {loading&&<p>Loading session data…</p>}{error&&<p className="warn">{error}</p>}
  </article>{current&&<Snapshot frame={current.data} counters={[]}/>}</>
}

export function FleetDashboard({open}:{open:(frames:Frame[],name:string)=>void}){
  const [feed,setFeed]=useState<Feed>();
  const [wide,setWide]=useState(false);
  const [history,setHistory]=useState(false);
  const [code,setCode]=useState<{code:string;expires:number}>();
  const [error,setError]=useState('');
  const [failed,setFailed]=useState(false);
  const [working,setWorking]=useState(false);
  const [version,setVersion]=useState(0);
  const [copied,setCopied]=useState(false);
  const [last,setLast]=useState(0);
  const [now,setNow]=useState(Date.now());
  useEffect(()=>{
    if(history)return;
    const ctl=new AbortController();
    let busy=false;
    async function refresh(){
      if(busy||document.hidden)return;
      busy=true;
      try{
        const next=await api<Feed>(root,{signal:ctl.signal});
        if(!ctl.signal.aborted){setFeed(next);setLast(Date.now());setFailed(false)}
      }catch{if(!ctl.signal.aborted)setFailed(true)}
      finally{busy=false}
    }
    void refresh();
    const poll=setInterval(refresh,5000);
    document.addEventListener('visibilitychange',refresh);
    return ()=>{ctl.abort();clearInterval(poll);document.removeEventListener('visibilitychange',refresh)}
  },[history,version]);
  useEffect(()=>{const t=setInterval(()=>setNow(Date.now()),1000);return ()=>clearInterval(t)},[]);
  useEffect(()=>{
    if(!wide)return;
    const previous=document.body.style.overflow;
    document.body.style.overflow='hidden';
    const esc=(e:KeyboardEvent)=>{if(e.key==='Escape')setWide(false)};
    window.addEventListener('keydown',esc);
    return ()=>{document.body.style.overflow=previous;window.removeEventListener('keydown',esc)}
  },[wide]);
  const session=feed?.session;
  const state=failed?'unreachable':!feed?'loading':session?.state==='live'&&now-last>20000?'stale':session?.state??'offline';
  const activeCode=code&&now<code.expires*1000&&code;
  const previousSession=useRef<number|undefined>(undefined);
  useEffect(()=>{
    if(session&&session.id!==previousSession.current){
      previousSession.current=session.id;
      setCode(undefined);
    }
  },[session?.id]);
  async function act(pair:boolean){
    setWorking(true);setError('');setCopied(false);
    try{
      if(pair)setCode(await api<{code:string;expires:number}>(root+'/pair',{method:'POST'}));
      else if(session){await api(root+'/sessions/'+session.id+'/disconnect',{method:'POST'});setCode(undefined);setVersion(x=>x+1)}
    }catch{setError('Could not update this connection. Check your access and retry.')}
    finally{setWorking(false)}
  }
  const board=<div className={'fleet-screen'+(wide?' focused':'')}>
    <div className="fleet-tools">
      <h2>{history?'History':'Fleet dashboard'}</h2>
      {!history&&<span className={'fleet-status '+state}>{state}</span>}
      {!history&&session?.received&&<small>{stamp(session.received)}</small>}
      <div className="fleet-gap"/>
      {!wide&&!history&&<button disabled={working||!feed} onClick={()=>void act(true)}><Link2/>Pair PC</button>}
      {!wide&&!history&&session&&session.state!=='offline'&&<button disabled={working} onClick={()=>void act(false)}>Disconnect</button>}
      <button onClick={()=>{setHistory(!history);setCode(undefined)}}>{history?<Activity/>:<History/>}{history?'Live':'History'}</button>
      <button onClick={()=>{setWide(!wide);setCode(undefined)}}>{wide?<Minimize2/>:<Expand/>}{wide?'Exit':'Monitor'}</button>
    </div>
    {error&&<div className="warn" role="alert">{error}</div>}
    {history?<Library open={open}/>:<>
      {activeCode&&!wide&&<article><h3>Dashboard code <small>{Math.ceil((activeCode.expires*1000-now)/1000)}s left</small></h3>
        <p>Paste this once into Windows Commander → Dashboard. Connecting replaces the previous PC. Keep your code private.</p>
        <div className="fleet-tools"><code>{activeCode.code}</code><button onClick={()=>void Promise.resolve().then(()=>navigator.clipboard.writeText(activeCode.code)).then(()=>setCopied(true)).catch(()=>setError('Select and copy the code manually.'))}>{copied?'Copied':'Copy code'}</button>
          <button onClick={()=>setCode(undefined)}>Hide</button></div></article>}
      {failed&&<div className="warn">EQM is unreachable. Retrying every five seconds. Any figures below are from the last update.</div>}
      {feed?.frame&&state!=='live'&&<div className="warn">Last snapshot · monitoring is no longer current.</div>}
      {feed?.frame?<Snapshot frame={feed.frame} counters={state==='live'?feed.counters:[]}/>:
        <article><h3><Activity/> {session?.state==='waiting'?'Waiting for the first sample':'Connect Windows Commander'}</h3>
          <p>Choose Pair PC, then enter the code in Commander → Dashboard. Start Moon mining, Record combat and Recorder 2 for hauling. Minimize Commander and use Monitor for a dedicated screen.</p>
          <p>This separate 12-hour link saves pilot names, mining, saved mining totals, combat, trip summaries and client resource samples in your account every five seconds. Extra counters are live only. Existing recording links remain separate.</p></article>}
    </>}
  </div>
  return wide?createPortal(board,document.body):board
}
