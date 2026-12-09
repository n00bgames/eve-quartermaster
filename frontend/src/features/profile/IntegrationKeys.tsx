import {useEffect, useRef, useState} from 'react';
import {Copy, KeyRound, RefreshCw, ShieldX} from 'lucide-react';
import './integrationKeys.css';

type Api = <T>(path:string, options?:RequestInit)=>Promise<T>;
type Key = {id:string;name:string;prefix:string;scopes:string[];effective_scopes:string[];requests_per_minute:number;heavy_per_hour:number;created_at:string;expires_at:string;revoked_at:string|null;last_used_at:string|null;status:string};
type KeyList = {keys:Key[];available_scopes:{id:string;description:string}[];base_path:string;active_limit:number;history_limit:number};
const endpoint='/integration-keys';
const errorText=(e:unknown)=>e instanceof Error?e.message:'Unable to update integration keys';
const date=(value:string|null)=>value?new Date(value).toLocaleString():'Never used';

export function IntegrationKeys({api}:{api:Api}) {
  const [opened,setOpened]=useState(false),[data,setData]=useState<KeyList|null>(null),[error,setError]=useState(''),[message,setMessage]=useState('');
  const [name,setName]=useState(''),[days,setDays]=useState('90'),[limit,setLimit]=useState('20'),[scopes,setScopes]=useState<string[]>([]);
  const [heavy,setHeavy]=useState('6');
  const [busy,setBusy]=useState(false),[secret,setSecret]=useState(''),[reveal,setReveal]=useState(false),[confirm,setConfirm]=useState<string|null>(null);
  const initial=useRef(false),mounted=useRef(false);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  async function load(){
    const result=await api<KeyList>(endpoint);if(!mounted.current)return;
    setData(result);
    if(!initial.current){setScopes(result.available_scopes.filter(s=>['intel:resolve','intel:read'].includes(s.id)).map(s=>s.id));initial.current=true;}
    else setScopes(current=>current.filter(s=>result.available_scopes.some(a=>a.id===s)));
  }
  useEffect(()=>{if(opened)void load().catch(e=>setError(errorText(e)));},[opened,api]);
  async function create(){
    setBusy(true);setError('');setMessage('');
    try{
      const result=await api<{token:string;key:Key}>(endpoint,{method:'POST',body:JSON.stringify({name,scopes,expires_in_days:Number(days),requests_per_minute:Number(limit),heavy_per_hour:Number(heavy)})});
      if(!mounted.current)return;
      setSecret(result.token);setReveal(false);setName('');setMessage(`Created ${result.key.name}. Save its key before dismissing it.`);
      await load();
    }catch(e){if(mounted.current)setError(errorText(e));}finally{if(mounted.current)setBusy(false);}
  }
  async function revoke(id:string){
    setBusy(true);setError('');setMessage('');
    try{await api(`${endpoint}/${id}/revoke`,{method:'POST',body:'{}'});if(!mounted.current)return;setConfirm(null);setMessage('Key revoked. New requests are blocked; running operations recheck access before returning results.');await load();}
    catch(e){if(mounted.current)setError(errorText(e));}finally{if(mounted.current)setBusy(false);}
  }
  async function copy(value:string){
    try{await navigator.clipboard.writeText(value);setMessage('Copied. Keep the API key in the bot’s secret configuration.');}
    catch{setError('Clipboard unavailable. Reveal and copy the key manually.');}
  }
  const base=typeof window==='undefined'?'https://eqm.example.test/api/integrations/v1':`${window.location.origin}/api/integrations/v1`;
  return <section className="panel integration-keys" aria-label="Integration API keys">
    <div className="section-heading"><div><h3><KeyRound size={20}/>Integration API keys</h3><p>Give a bot selected access to EQM tools using a revocable key.</p></div><button type="button" onClick={()=>{setOpened(v=>!v);setSecret('');setReveal(false);}}>{opened?'Close key manager':'Manage API keys'}</button></div>
    {opened&&<>
      {error&&<p role="alert" className="mini-alert">{error}</p>}{message&&<p role="status">{message}</p>}
      <p>Keys work only on the integration API, within your current permissions. PI and skill scopes explicitly grant access to your own consented character data. Private notes, internal sightings, wallets and assets are excluded. Password changes invalidate existing keys.</p>
      <div className="button-row"><button type="button" disabled={busy} onClick={()=>{setError('');void load().catch(e=>setError(errorText(e)));}}><RefreshCw size={15}/>Reload keys</button></div>
      {secret&&<section className="integration-key-secret" aria-label="New API key">
        <h4>Save this key now — it is shown only once</h4><p>The server stores a hash. You can revoke this key and generate another, but cannot retrieve it later.</p>
        <label>New API key<input aria-label="New API key value" type={reveal?'text':'password'} readOnly value={secret} autoComplete="off" spellCheck={false}/></label>
        <div className="button-row"><button type="button" onClick={()=>void copy(secret)}><Copy size={15}/>Copy API key</button><button type="button" onClick={()=>setReveal(v=>!v)}>{reveal?'Hide key':'Reveal key'}</button><button type="button" onClick={()=>{setSecret('');setReveal(false);}}>I saved it — dismiss key</button></div>
      </section>}
      {data&&<>
        {data.available_scopes.length>0?<fieldset disabled={busy||!!secret} className="integration-key-form"><legend>Generate a scoped API key</legend>
          <div className="integration-key-fields"><label>Key label<input aria-label="API key label" value={name} onChange={e=>setName(e.target.value)} maxLength={80} placeholder="Quafetron Discord bot"/></label>
            <label>Expires after<select aria-label="API key lifetime" value={days} onChange={e=>setDays(e.target.value)}>{[1,7,30,90,180,365].map(n=><option value={n} key={n}>{n} days</option>)}</select></label>
            <label>Requests per minute<input aria-label="API key requests per minute" type="number" min={1} max={60} value={limit} onChange={e=>setLimit(e.target.value)}/></label>
            <label>Heavy requests per hour<input aria-label="API key heavy requests per hour" type="number" min={1} max={120} value={heavy} onChange={e=>setHeavy(e.target.value)}/></label></div>
          <p>Select only the operations this integration needs. Intel refresh, navigation intel/gatechecks and Local Scan share the heavy request allowance.</p>
          <div className="integration-key-scopes">{data.available_scopes.map(s=><label key={s.id} className="check"><input type="checkbox" checked={scopes.includes(s.id)} onChange={e=>setScopes(current=>e.target.checked?[...current,s.id]:current.filter(v=>v!==s.id))}/><span><strong>{s.id}</strong><small>{s.description}</small></span></label>)}</div>
          <button type="button" disabled={!name.trim()||!scopes.length||!limit||Number(limit)<1||Number(limit)>60||!heavy||Number(heavy)<1||Number(heavy)>120} onClick={()=>void create()}>Generate API key</button>
        </fieldset>:<p>Your current role has no grantable integration scopes. You can still revoke your existing keys.</p>}
        <h4>Your keys — latest {data.history_limit}</h4><p>At most {data.active_limit} unrevoked, unexpired keys. Only their owner can list or revoke them here.</p>
        {!data.keys.length&&<p>No API keys created yet.</p>}
        <div className="integration-key-list">{data.keys.map(key=><article key={key.id}>
          <div><strong>{key.name}</strong><code>{key.prefix}…</code><span>{key.status} · {key.requests_per_minute}/minute · {key.heavy_per_hour} heavy/hour</span></div>
          <p>{key.scopes.join(' · ')}</p><small>Created {date(key.created_at)} · Expires {date(key.expires_at)} · Last used {date(key.last_used_at)}</small>
          {key.effective_scopes.length<key.scopes.length&&!key.revoked_at&&<p>Some scopes are unavailable under your current permissions.</p>}
          {!key.revoked_at&&(confirm===key.id?<div className="button-row"><span>Revoke {key.name}?</span><button type="button" disabled={busy} onClick={()=>void revoke(key.id)}>Confirm revoke</button><button type="button" onClick={()=>setConfirm(null)}>Keep key</button></div>:<button type="button" disabled={busy} onClick={()=>setConfirm(key.id)}><ShieldX size={15}/>Revoke {key.name}</button>)}
        </article>)}</div>
        <details><summary>Bot integration quick start</summary><p>Base URL: <code>{base}</code>. Send <code>Authorization: Bearer YOUR_API_KEY</code> in an HTTPS request header.</p><pre>{`POST ${base}/intel/resolve\nContent-Type: application/json\nAuthorization: Bearer YOUR_API_KEY\n\n{"name":"ESCALATE","kind":"any"}\n\nGET ${base}/intel/report?kind=alliance&eve_id=RESOLVED_ID&days=30\n\nPOST ${base}/intel/refresh\n{"kind":"alliance","eve_id":RESOLVED_ID}`}</pre><p>Resolve ambiguous names before choosing a target. Reports read retained public evidence; refresh explicitly with its separate scope. Refresh can take up to about a minute. Honor HTTP 429 Retry-After; never put a key in a URL, Discord message or browser storage.</p></details>
      </>}
    </>}
  </section>;
}
