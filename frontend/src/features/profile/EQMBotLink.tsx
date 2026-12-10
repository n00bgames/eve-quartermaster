import {useEffect, useState} from 'react';
import {Bot} from 'lucide-react';
import './integrationKeys.css';

type Api = <T>(path:string, options?:RequestInit)=>Promise<T>;
type Status = {enabled:boolean;available_scopes:{id:string;description:string}[];link:null|{discord_user_id:string;created_at:string;key:null|{scopes:string[];expires_at:string;status:string}}};
const message=(e:unknown)=>e instanceof Error?e.message:'Unable to update EQMBot connection';

export function EQMBotLink({api}:{api:Api}) {
  const [open,setOpen]=useState(false),[data,setData]=useState<Status|null>(null),[scopes,setScopes]=useState<string[]>([]);
  const [code,setCode]=useState(''),[expires,setExpires]=useState(''),[visible,setVisible]=useState(false),[busy,setBusy]=useState(false);
  const [error,setError]=useState(''),[notice,setNotice]=useState(''),[confirm,setConfirm]=useState(false);
  async function load(){const value=await api<Status>('/eqmbot/me');setData(value);setScopes(current=>current.length?current.filter(s=>value.available_scopes.some(a=>a.id===s)):value.available_scopes.filter(s=>['pi:read','pi:resources','skills:read','sde:read'].includes(s.id)).map(s=>s.id));}
  useEffect(()=>{if(open)void load().catch(e=>setError(message(e)));},[open,api]);
  async function action(fn:()=>Promise<void>){setBusy(true);setError('');setNotice('');try{await fn();}catch(e){setError(message(e));}finally{setBusy(false);}}
  return <section className="panel integration-keys" aria-label="EQMBot account connection">
    <div className="section-heading"><div><h3><Bot size={20}/>EQMBot account connection</h3><p>Use your PI, skills and explicitly scoped Keepstar routes privately in Discord.</p></div><button type="button" onClick={()=>{setOpen(v=>!v);setCode('');setVisible(false);}}>{open?'Close EQMBot connection':'Connect EQMBot'}</button></div>
    {open&&<>{error&&<p className="mini-alert" role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
      {data&&<><p>{data.enabled?'EQMBot is enabled.':'EQMBot is currently paused. An administrator must configure and enable it before pairing can complete.'} Personal results always reply privately. This connection grants only the selected scopes. Character data requires your ownership, ESI consent and collection enabled; Keepstar routes use imported Navigation data available to your account.</p>
        <button type="button" disabled={busy} onClick={()=>void action(load)}>Refresh connection</button>
        {data.link&&<article className="integration-key-secret"><h4>Linked Discord user: {data.link.discord_user_id}</h4><p>Key {data.link.key?.status??'unavailable'} · expires {data.link.key?new Date(data.link.key.expires_at).toLocaleString():'unknown'}</p><p>{data.link.key?.scopes.join(' · ')}</p>
          {confirm?<div className="button-row"><span>Unlink and revoke the paired key?</span><button type="button" disabled={busy} onClick={()=>void action(async()=>{await api('/eqmbot/me/link',{method:'DELETE'});setCode('');setConfirm(false);setNotice('Discord connection removed and its key revoked.');await load();})}>Confirm unlink</button><button type="button" onClick={()=>setConfirm(false)}>Keep connection</button></div>:<button type="button" onClick={()=>setConfirm(true)}>Unlink Discord account</button>}</article>}
        <fieldset disabled={busy||!!code}><legend>{data.link?'Replace or renew this connection':'Create a one-time pairing code'}</legend>
          <div className="integration-key-scopes">{data.available_scopes.map(s=><label className="check" key={s.id}><input type="checkbox" checked={scopes.includes(s.id)} onChange={e=>setScopes(current=>e.target.checked?[...current,s.id]:current.filter(v=>v!==s.id))}/><span><strong>{s.id}</strong><small>{s.description}</small></span></label>)}</div>
          <button type="button" disabled={!scopes.length||!data.enabled} onClick={()=>void action(async()=>{const result=await api<{code:string;expires_at:string}>('/eqmbot/me/pair',{method:'POST',body:JSON.stringify({scopes})});setCode(result.code);setExpires(result.expires_at);setVisible(false);})}>Generate pairing code</button>
        </fieldset>
        {code&&<section className="integration-key-secret" aria-label="One-time Discord pairing code"><h4>Pair in Discord within ten minutes</h4><p>Run <code>/eqm link code:YOUR_CODE</code> using your own Discord account. Keep this code private; it can be used once. Expires {new Date(expires).toLocaleString()}.</p><label>Pairing code<input aria-label="Pairing code value" type={visible?'text':'password'} value={code} readOnly autoComplete="off"/></label><div className="button-row"><button type="button" onClick={()=>void action(async()=>{await navigator.clipboard.writeText(code);setNotice('Pairing code copied. Use it in your own Discord account.');})}>Copy pairing code</button><button type="button" onClick={()=>setVisible(v=>!v)}>{visible?'Hide pairing code':'Reveal pairing code'}</button><button type="button" onClick={()=>{setCode('');setVisible(false);}}>Dismiss pairing code</button></div></section>}
        <p>Pairing creates a 90-day key. Revoke it here or in Integration API keys. Changing your EQM password invalidates it. In servers, the administrator’s role and channel policies still apply.</p>
      </>}
    </>}
  </section>;
}
