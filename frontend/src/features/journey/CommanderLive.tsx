import {useEffect, useRef, useState} from 'react';
import {Activity, Copy, Radio} from 'lucide-react';
import {api} from '../../lib/api';
import './commander.css';
import {CombatHistory} from './CombatHistory';

type Sample = {
  dealt:number; taken:number; span:number; hits_out:number; hits_in:number;
  largest_out:number; largest_in:number; other:number; finished:boolean;
};
export type LiveReport = {
  state:'offline'|'pairing'|'linked'|'live'|'stale'|'finished'|'remembered';
  device_expires_at?:string;remember_days?:number;archive?:boolean;hauling?:boolean;
  received_at?:string; expires_at?:string; sample?:Sample;
};
const labels = {offline:'Not linked',pairing:'Waiting for Commander',linked:'Connected',live:'Live',stale:'Updates paused',finished:'Finished',remembered:'PC remembered'};
const format = (value:number) => value.toLocaleString();
const time = (v:string) => new Date(v).toISOString().slice(11,19)+' UTC';

export function CommanderLive({pilot,name}:{pilot:number;name:string}) {
  const path='/commander/characters/'+pilot;
  const [report,setReport]=useState<LiveReport>({state:'offline'});
  const [code,setCode]=useState('');
  const [expanded,setExpanded]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [copied,setCopied]=useState(false);
  const [archive,setArchive]=useState(false);
  const [hauling,setHauling]=useState(false);
  const [minutes,setMinutes]=useState(5);
  const [days,setDays]=useState(0);
  const generation=useRef(0);

  useEffect(()=>{
    if(!expanded || busy)return;
    const id=++generation.current;
    const abort=new AbortController();
    let timer:number;
    async function refresh(){
      try{
        const data=await api<LiveReport>(path,{signal:abort.signal});
        if(generation.current!==id)return;
        setReport(data);
        if(data.state!=='pairing')setCode('');
        setError('');
      }catch{
        if(generation.current===id)setError('Unable to refresh. Displayed totals may be out of date.');
      }finally{
        if(generation.current===id)timer=window.setTimeout(refresh,5000);
      }
    }
    void refresh();
    return ()=>{generation.current++;abort.abort();window.clearTimeout(timer);};
  },[path,expanded,busy]);

  async function change(link:boolean){
    if(busy)return;
    if(report.state!=='offline' && !window.confirm(link?'Replace the current link, revoke any remembered PC and clear live totals?':'Disconnect Commander, revoke any remembered PC and clear live totals?'))return;
    generation.current++;
    setBusy(true);setError('');setCopied(false);setCode('');
    try{
      if(link){
        const params=new URLSearchParams({archive:String(archive),hauling:String(archive&&hauling),code_minutes:String(minutes),remember_days:String(days)});
        const r=await api<{code:string;expires_at:string}>(path+'/pair?'+params,{method:'POST'});
        setReport({state:'pairing',expires_at:r.expires_at,remember_days:days,archive,hauling:archive&&hauling});
        setCode(r.code);
      }else{
        await api(path,{method:'DELETE'});
        setReport({state:'offline'});
      }
    }catch(e){setError(String(e));}
    finally{setBusy(false);}
  }

  const s=report.sample;
  return <><section className="eqmc-live" aria-label="Live combat">
    <button className="eqmc-toggle" type="button" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>
      <Activity size={19}/> Live combat <span>EQM Commander · Beta</span><b>{expanded?'−':'+'}</b>
    </button>
    {expanded && <div className="eqmc-body">
      <div className="eqmc-line"><strong>{name}</strong><span className="eqmc-status" data-state={error?'stale':report.state}><Radio size={15}/>{error?'Check connection':labels[report.state]}</span></div>
      {s && <><div className="eqmc-numbers">
        <div>Outgoing DPS<strong>{s.span>1?(s.dealt/s.span).toLocaleString(undefined,{maximumFractionDigits:1}):'—'}</strong></div>
        <div>Damage dealt<strong>{format(s.dealt)}</strong></div>
        <div>Damage taken<strong>{format(s.taken)}</strong></div>
        <div>Damage span<strong>{format(s.span)} s</strong></div>
      </div>
      <div className="eqmc-detail">Hits dealt {format(s.hits_out)} · Hits taken {format(s.hits_in)} · Largest dealt {format(s.largest_out)} · Largest taken {format(s.largest_in)} · Other combat lines {format(s.other)}</div>
      <p>Damage span includes pauses between hits. {report.received_at && 'Last report '+time(report.received_at)}{report.expires_at && ' · Expires '+time(report.expires_at)}</p></>}
      {report.device_expires_at&&<p className="eqmc-grant">This pilot’s PC can reconnect until <strong>{new Date(report.device_expires_at).toLocaleString()}</strong> (local time). {report.archive?'Combat history enabled.':'Live totals only.'} Choose the same pilot’s Gamelog and start recording without a new code.</p>}
      {report.state==='pairing'&&report.expires_at&&<p>Use the code once by {new Date(report.expires_at).toLocaleString()} (local time). {report.remember_days?'Remember this PC for '+report.remember_days+(report.remember_days===1?' day.':' days.'):'One recording only.'} {report.archive?'Combat history enabled.':'Live totals only.'}</p>}
      {report.hauling&&<p className="eqmc-grant">Hauling enabled for this link. Routes and trip times will be saved on Stop and save.</p>}
      {report.state==='offline'&&<p>Choose the matching Gamelog in Commander, paste a one-time code and start recording.</p>}
      {code && <div className="eqmc-line"><input readOnly aria-label="One-time pairing code" onFocus={e=>e.currentTarget.select()} value={code}/>
        <button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(code);setCopied(true);}catch{setError('Select and copy the code manually.');}}}><Copy size={14}/> {copied?'Copied':'Copy code'}</button>
      </div>}
      {error && <p role="alert">{error}</p>}
      <div className="eqmc-options">
        <label>Code valid for<select value={minutes} onChange={e=>setMinutes(Number(e.target.value))} disabled={busy}>
          <option value="5">5 minutes</option><option value="15">15 minutes</option><option value="60">1 hour</option>
        </select></label>
        <label>Remember this PC<select value={days} onChange={e=>setDays(Number(e.target.value))} disabled={busy}>
          <option value="0">One recording only</option><option value="1">1 day</option>
          <option value="7">7 days</option><option value="30">30 days</option>
        </select></label>
      </div>
      <p>These settings apply to the next code. A remembered link lets the updated Windows app reconnect for this pilot across restarts. Use only on your own PC.</p>
      <label className="eqmc-opt"><input type="checkbox" checked={archive} disabled={busy} onChange={e=>{setArchive(e.target.checked);if(!e.target.checked)setHauling(false);}}/> Save combat history with the next pairing code</label>
      <label className="eqmc-opt"><input type="checkbox" checked={hauling} disabled={!archive||busy} onChange={e=>setHauling(e.target.checked)}/> Include hauling routes and trip times, even without combat</label>
      <p>On Stop and save, combat history includes timed damage and available system names. Adding hauling saves jump routes and automatic or manual undock and dock times. Saved recordings stay private until you delete them.</p>
      <div className="eqmc-actions">
        <button type="button" disabled={busy} onClick={()=>void change(true)}>{report.state==='offline'?'Create pairing code':'Replace link'}</button>
        {report.state!=='offline' && <button type="button" disabled={busy} onClick={()=>void change(false)}>Disconnect and clear</button>}
        <a href="https://github.com/n00bgames/eve-quartermaster/releases/tag/v2.7.12" target="_blank" rel="noreferrer">Get the Windows beta</a>
      </div>
      <p>Each live session lasts up to six hours. Final totals expire after 15 minutes. Disconnecting revokes the remembered link and clears live totals. Saved recordings remain available.</p>
    </div>}
  </section><CombatHistory pilot={pilot} name={name} finished={report.state==='finished' ? report.received_at : undefined}/></>;
}
