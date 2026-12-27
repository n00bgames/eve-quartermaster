import {useEffect, useRef, useState} from 'react';
import {Activity, Copy, Radio} from 'lucide-react';
import {api} from '../../lib/api';
import './commander.css';

type Sample = {
  dealt:number; taken:number; span:number; hits_out:number; hits_in:number;
  largest_out:number; largest_in:number; other:number; finished:boolean;
};
export type LiveReport = {
  state:'offline'|'pairing'|'linked'|'live'|'stale'|'finished';
  received_at?:string; expires_at?:string; sample?:Sample;
};
const labels = {offline:'Not linked',pairing:'Waiting for Commander',linked:'Connected',live:'Live',stale:'Updates paused',finished:'Finished'};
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
    if(report.state!=='offline' && !window.confirm(link?'Replace the current link and clear its totals?':'Disconnect Commander and clear its totals?'))return;
    generation.current++;
    setBusy(true);setError('');setCopied(false);setCode('');
    try{
      if(link){
        const r=await api<{code:string;expires_at:string}>(path+'/pair',{method:'POST'});
        setReport({state:'pairing',expires_at:r.expires_at});
        setCode(r.code);
      }else{
        await api(path,{method:'DELETE'});
        setReport({state:'offline'});
      }
    }catch(e){setError(String(e));}
    finally{setBusy(false);}
  }

  const s=report.sample;
  return <section className="eqmc-live" aria-label="Live combat">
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
      {!s && <p>Choose this pilot’s Gamelog in EQM Commander. Enter the one-time code in the recorder and start recording. The code expires after five minutes.</p>}
      {code && <div className="eqmc-line"><input readOnly aria-label="One-time pairing code" onFocus={e=>e.currentTarget.select()} value={code}/>
        <button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(code);setCopied(true);}catch{setError('Select and copy the code manually.');}}}><Copy size={14}/> {copied?'Copied':'Copy code'}</button>
      </div>}
      {error && <p role="alert">{error}</p>}
      <div className="eqmc-actions">
        <button type="button" disabled={busy} onClick={()=>void change(true)}>{report.state==='offline'?'Create pairing code':'Replace link'}</button>
        {report.state!=='offline' && <button type="button" disabled={busy} onClick={()=>void change(false)}>Disconnect and clear</button>}
        <a href="https://github.com/n00bgames/eve-quartermaster/releases/tag/v2.7.10" target="_blank" rel="noreferrer">Get the Windows beta</a>
      </div>
      <p>Private to your account. Only the latest totals are kept for up to six hours, or 15 minutes after a final report. Detailed logs stay on your PC.</p>
    </div>}
  </section>;
}
