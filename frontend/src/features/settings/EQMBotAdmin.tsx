import {useEffect,useState} from 'react';
import {Bot} from 'lucide-react';
import {EQMBotWatches,type BotWatch,type WatchDelivery} from './EQMBotWatches';
import './eqmbot.css';

type Api=<T>(path:string,options?:RequestInit)=>Promise<T>;
type Rule={enabled:boolean;role_ids:string[];channel_ids:string[]};
type Guild={guild_id:string;label:string;enabled:boolean;allow_public_results:boolean;command_rules:Record<string,Rule>};
type Command={name:string;description:string;scopes:string[];personal:boolean};
type Config={enabled:boolean;application_id:string;public_key:string;bot_token_set:boolean;public_api_key_set:boolean;allow_personal_dms:boolean;interactions_url:string;public_credential:null|{prefix:string;expires_at:string;revoked:boolean};commands:Command[];guilds:Guild[];recent_jobs:{id:string;command:string;status:string;created_at:string;error:string|null}[]};
const blankGuild=():Guild=>({guild_id:'',label:'',enabled:false,allow_public_results:false,command_rules:{}});
const ids=(value:string)=>value.split(/[\s,]+/).filter(Boolean);
const snowflake=(value:string)=>/^[0-9]{17,20}$/.test(value);

export function EQMBotAdmin({api}:{api:Api}) {
  const [open,setOpen]=useState(false),[config,setConfig]=useState<Config|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const [botToken,setBotToken]=useState(''),[publicToken,setPublicToken]=useState(''),[clearBot,setClearBot]=useState(false),[clearPublic,setClearPublic]=useState(false);
  const [guild,setGuild]=useState<Guild>(blankGuild),[metadata,setMetadata]=useState<{roles:{id:string;name:string}[];channels:{id:string;name:string}[]}|null>(null);
  const [watches,setWatches]=useState<BotWatch[]>([]),[deliveries,setDeliveries]=useState<WatchDelivery[]>([]);
  async function loadWatches(){const w=await api<{watches:BotWatch[];deliveries:WatchDelivery[]}>('/eqmbot/watches');setWatches(w.watches);setDeliveries(w.deliveries);}
  async function load(){const [c,w]=await Promise.all([api<Config>('/eqmbot/config'),api<{watches:BotWatch[];deliveries:WatchDelivery[]}>('/eqmbot/watches')]);setConfig(c);setWatches(w.watches);setDeliveries(w.deliveries);}
  useEffect(()=>{if(open)void load().catch(e=>setError(String(e instanceof Error?e.message:e)));},[open,api]);
  async function action(fn:()=>Promise<void>){setBusy(true);setError('');setNotice('');try{await fn();}catch(e){setError(e instanceof Error?e.message:'EQMBot operation failed');}finally{setBusy(false);}}
  function selectGuild(value:Guild){setGuild(structuredClone(value));setMetadata(null);}
  function patchRule(name:string,change:Partial<Rule>){setGuild(g=>({...g,command_rules:{...g.command_rules,[name]:{...(g.command_rules[name]??{enabled:false,role_ids:[],channel_ids:[]}),...change}}}));}
  const invalidGuild=!snowflake(guild.guild_id)||!guild.label.trim()||Object.values(guild.command_rules).some(r=>[...r.role_ids,...r.channel_ids].some(id=>!snowflake(id)));
  return <section className="panel eqmbot-admin" aria-label="EQMBot administration">
    <div className="section-heading"><div><h3><Bot size={20}/>EQMBot</h3><p>Configure Discord commands, server permissions and public watches.</p></div><button type="button" onClick={()=>{setOpen(v=>!v);setBotToken('');setPublicToken('');}}>{open?'Close bot settings':'Manage EQMBot'}</button></div>
    {open&&<>{error&&<p className="mini-alert" role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
      <button type="button" disabled={busy} onClick={()=>void action(load)}>Reload bot settings</button>
      {config&&<><fieldset disabled={busy} className="stacked"><legend>Discord application</legend>
        <label className="check"><input type="checkbox" checked={config.enabled} onChange={e=>setConfig({...config,enabled:e.target.checked})}/>Enable EQMBot commands and watches</label>
        <div className="eqmbot-fields"><label>Application ID<input value={config.application_id} onChange={e=>setConfig({...config,application_id:e.target.value.trim()})} maxLength={20}/></label><label>Ed25519 public key<input value={config.public_key} onChange={e=>setConfig({...config,public_key:e.target.value.trim()})} maxLength={64} spellCheck={false}/></label></div>
        <label>Interactions endpoint URL<input readOnly value={config.interactions_url}/></label>
        <div className="eqmbot-fields"><label>Bot token {config.bot_token_set?'(stored; leave blank to keep)':'(not configured)'}<input aria-label="Discord bot token" type="password" value={botToken} onChange={e=>setBotToken(e.target.value)} autoComplete="new-password" spellCheck={false}/></label><label>Existing public-tools API key (optional)<input aria-label="Shared public EQM API key" type="password" value={publicToken} onChange={e=>setPublicToken(e.target.value)} autoComplete="new-password" spellCheck={false}/></label></div>
        <div className="button-row"><label className="check"><input type="checkbox" checked={clearBot} onChange={e=>setClearBot(e.target.checked)}/>Remove stored bot token</label><label className="check"><input type="checkbox" checked={clearPublic} onChange={e=>setClearPublic(e.target.checked)}/>Remove shared API key</label></div>
        <label className="check"><input type="checkbox" checked={config.allow_personal_dms} onChange={e=>setConfig({...config,allow_personal_dms:e.target.checked})}/>Allow linked accounts to use commands in bot DMs</label>
        <p>Credentials are encrypted on the server and never returned here. Personal PI, resource surveys and skills require each member’s own Profile pairing. The shared key accepts public-tool scopes only.</p>
        <button type="button" onClick={()=>void action(async()=>{await api('/eqmbot/config',{method:'PUT',body:JSON.stringify({enabled:config.enabled,application_id:config.application_id,public_key:config.public_key,allow_personal_dms:config.allow_personal_dms,...(botToken?{bot_token:botToken}:{}),...(publicToken?{public_api_key:publicToken}:{}),clear_bot_token:clearBot,clear_public_api_key:clearPublic})});setBotToken('');setPublicToken('');setClearBot(false);setClearPublic(false);await load();setNotice('Bot configuration saved.');})}>Save bot configuration</button>
        <p>Shared public key: {config.public_credential?`${config.public_credential.prefix}… · ${config.public_credential.revoked?'revoked':'expires '+new Date(config.public_credential.expires_at).toLocaleString()}`:config.public_api_key_set?'stored':'not configured'}</p>
        <div className="button-row"><button type="button" onClick={()=>void action(async()=>{if(config.public_api_key_set&&!window.confirm('Rotate EQMBot’s managed public key? Running public requests will stop.'))return;await api('/eqmbot/public-key',{method:'POST'});await load();setNotice('A 90-day public-tools key was generated and stored for EQMBot.');})}>Generate or rotate public-tools key</button>
          <button type="button" disabled={!config.bot_token_set||!config.application_id} onClick={()=>void action(async()=>{const result=await api<{command_count:number}>('/eqmbot/register',{method:'POST'});setNotice(`Registered /eqm with ${result.command_count} subcommands in Discord.`);})}>Register Discord commands</button></div>
        <p>Start the optional EQMBot worker before enabling the bot. Registration updates only the /eqm command. Add the bot to your server with the bot and applications.commands scopes.</p>
      </fieldset>
      <fieldset disabled={busy} className="stacked"><legend>Server command permissions</legend>
        <label>Choose Discord server<select aria-label="Choose Discord server" value={config.guilds.some(g=>g.guild_id===guild.guild_id)?guild.guild_id:''} onChange={e=>selectGuild(config.guilds.find(g=>g.guild_id===e.target.value)??blankGuild())}><option value="">Add a server</option>{config.guilds.map(g=><option key={g.guild_id} value={g.guild_id}>{g.label}{g.enabled?'':' (paused)'}</option>)}</select></label>
        <div className="eqmbot-fields"><label>Discord server ID<input value={guild.guild_id} onChange={e=>{setGuild({...guild,guild_id:e.target.value.trim()});setMetadata(null);}} maxLength={20}/></label><label>Server label<input value={guild.label} onChange={e=>setGuild({...guild,label:e.target.value})} maxLength={80}/></label></div>
        <div className="button-row"><label className="check"><input type="checkbox" checked={guild.enabled} onChange={e=>setGuild({...guild,enabled:e.target.checked})}/>Enable this server</label><label className="check"><input type="checkbox" checked={guild.allow_public_results} onChange={e=>setGuild({...guild,allow_public_results:e.target.checked})}/>Allow explicitly requested public replies</label></div>
        <button type="button" disabled={!snowflake(guild.guild_id)||!config.bot_token_set} onClick={()=>void action(async()=>setMetadata(await api(`/eqmbot/guilds/${guild.guild_id}/discord`)))}>Load Discord roles and channels</button>
        <p>Commands start disabled. Enable each command and allow at least one role ID. Separate IDs with commas. To allow @everyone, use the server ID. Empty channel lists allow all channels in this server. Replies default to private. Colony PI and skills stay private; explicitly public planet searches use community data only, excluding manual surveys.</p>
        {metadata&&<details><summary>Available roles and channels</summary><div className="eqmbot-fields"><div><strong>Roles</strong>{metadata.roles.map(r=><p key={r.id}>{r.name}: <code>{r.id}</code></p>)}</div><div><strong>Channels</strong>{metadata.channels.map(c=><p key={c.id}>#{c.name}: <code>{c.id}</code></p>)}</div></div></details>}
        <div className="eqmbot-rules">{config.commands.map(c=>{const rule=guild.command_rules[c.name]??{enabled:false,role_ids:[],channel_ids:[]};return <article key={c.name}><label className="check"><input type="checkbox" checked={rule.enabled} onChange={e=>patchRule(c.name,{enabled:e.target.checked})}/><strong>/eqm {c.name}{c.personal?' · private':''}</strong></label><p>{c.description}</p><small>{c.scopes.join(' · ')||'No data scope'}</small><div className="eqmbot-fields"><label>Allowed role IDs for {c.name}<input key={guild.guild_id+':roles:'+c.name} defaultValue={rule.role_ids.join(', ')} onChange={e=>patchRule(c.name,{role_ids:ids(e.target.value)})}/></label><label>Allowed channel IDs for {c.name}<input key={guild.guild_id+':channels:'+c.name} defaultValue={rule.channel_ids.join(', ')} onChange={e=>patchRule(c.name,{channel_ids:ids(e.target.value)})}/></label></div></article>;})}</div>
        <button type="button" disabled={invalidGuild} onClick={()=>void action(async()=>{await api(`/eqmbot/guilds/${guild.guild_id}`,{method:'PUT',body:JSON.stringify(guild)});await load();setNotice('Server permissions saved.');})}>Save server permissions</button>
      </fieldset>
      <EQMBotWatches api={api} guilds={config.guilds} watches={watches} deliveries={deliveries} onReload={loadWatches} onSaved={row=>setWatches(current=>current.some(w=>w.id===row.id)?current.map(w=>w.id===row.id?row:w):[...current,row])} onDeleted={id=>setWatches(current=>current.filter(w=>w.id!==id))}/>
      <details><summary>Recent command processing</summary>{config.recent_jobs.length?config.recent_jobs.map(j=><p key={j.id}>/eqm {j.command} · {j.status} · {new Date(j.created_at).toLocaleString()}{j.error?' · '+j.error:''}</p>):<p>No commands received yet.</p>}</details>
      </>}
    </>}
  </section>;
}
