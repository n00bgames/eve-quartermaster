import {useId,useRef,useState,type FormEvent} from 'react';

type Api=<T>(path:string,options?:RequestInit)=>Promise<T>;
type Kind='character_kills'|'corporation_kills'|'market';
type Options={character_name?:string;corporation_name?:string;type_id?:number;name?:string;hub?:string;side?:string;direction?:string;threshold?:number|null;change_percent?:number};
export type BotWatch={id:number;guild_id:string;channel_id:string;label:string;kind:Kind;enabled:boolean;interval_minutes:number;options:Options;last_status:string|null;last_checked_at:string|null};
export type WatchDelivery={id:string;watch_id:number;state:string;message_id:string|null;error:string|null};
type Guild={guild_id:string;label:string;enabled:boolean};
type Draft={guild_id:string;channel_id:string;label:string;kind:Kind;enabled:boolean;interval:string;character:string;corporation:string;type_id:string;hub:string;side:string;direction:string;threshold:string;percent:string};
type Props={api:Api;guilds:Guild[];watches:BotWatch[];deliveries:WatchDelivery[];onReload:()=>Promise<void>;onSaved:(row:BotWatch)=>void;onDeleted:(id:number)=>void};
const fresh=():Draft=>({guild_id:'',channel_id:'',label:'',kind:'corporation_kills',enabled:false,interval:'60',character:'',corporation:'',type_id:'',hub:'jita',side:'sell',direction:'change',threshold:'',percent:'5'});
const fromWatch=(row:BotWatch):Draft=>({guild_id:row.guild_id,channel_id:row.channel_id,label:row.label,kind:row.kind,enabled:row.enabled,interval:String(row.interval_minutes),character:row.options.character_name??'',corporation:row.options.corporation_name??'',type_id:row.options.type_id?String(row.options.type_id):'',hub:row.options.hub??'jita',side:row.options.side??'sell',direction:row.options.direction??'change',threshold:row.options.threshold==null?'':String(row.options.threshold),percent:String(row.options.change_percent??5)});
const snowflake=(value:string)=>/^[0-9]{17,20}$/.test(value);
const errorMessage=(error:unknown)=>error instanceof Error?error.message:'Unable to complete this watch operation';
function validate(draft:Draft,guilds:Guild[]){
  const errors:Partial<Record<keyof Draft,string>>={};
  if(!draft.label.trim())errors.label='Enter a watch label.';
  if(!guilds.some(g=>g.guild_id===draft.guild_id))errors.guild_id='Choose a configured Discord server.';
  if(!snowflake(draft.channel_id))errors.channel_id='Enter a Discord channel ID containing 17–20 digits.';
  const interval=Number(draft.interval);
  if(!draft.interval.trim()||!Number.isInteger(interval)||interval<5||interval>1440)errors.interval='Use a whole-number interval from 5 to 1,440 minutes.';
  if(draft.kind==='character_kills'&&!draft.character.trim())errors.character='Enter the exact character name.';
  if(draft.kind==='corporation_kills'&&!draft.corporation.trim())errors.corporation='Enter the exact corporation name.';
  if(draft.kind==='market'){
    if(!draft.type_id)errors.type_id='Search for and select an SDE item.';
    if(draft.direction==='change'){
      const n=Number(draft.percent);if(!draft.percent.trim()||!Number.isFinite(n)||n<.1||n>1000)errors.percent='Use a change percentage from 0.1 to 1,000.';
    }else{
      const n=Number(draft.threshold);if(!draft.threshold.trim()||!Number.isFinite(n)||n<=0||n>1e15)errors.threshold='Enter a positive price threshold up to 1,000,000,000,000,000 ISK.';
    }
  }
  return errors;
}
function payload(draft:Draft){
  const common={guild_id:draft.guild_id,channel_id:draft.channel_id,label:draft.label.trim(),kind:draft.kind,enabled:draft.enabled,interval_minutes:Number(draft.interval)};
  const percent=Number(draft.percent);
  if(draft.kind==='character_kills')return {...common,character_name:draft.character.trim()};
  return draft.kind==='corporation_kills'?{...common,corporation_name:draft.corporation.trim()}:{...common,type_id:Number(draft.type_id),hub:draft.hub,side:draft.side,direction:draft.direction,change_percent:Number.isFinite(percent)&&percent>=.1&&percent<=1000?percent:5,threshold:draft.direction==='change'?null:Number(draft.threshold)};
}

export function EQMBotWatches({api,guilds,watches,deliveries,onReload,onSaved,onDeleted}:Props){
  const [draft,setDraft]=useState<Draft>(fresh),[editing,setEditing]=useState<number|null>(null),[busy,setBusy]=useState(false);
  const [search,setSearch]=useState(''),[items,setItems]=useState<{type_id:number;name:string}[]>([]),[itemName,setItemName]=useState('');
  const [error,setError]=useState(''),[notice,setNotice]=useState(''),[listError,setListError]=useState(''),[listNotice,setListNotice]=useState('');
  const [attempted,setAttempted]=useState(false),[touched,setTouched]=useState<(keyof Draft)[]>([]),[confirmDelete,setConfirmDelete]=useState<number|null>(null);
  const form=useRef<HTMLFormElement>(null),label=useRef<HTMLInputElement>(null),prefix=useId();
  const errors=validate(draft,guilds);
  const visible=(key:keyof Draft)=>Boolean(errors[key]&&(attempted||touched.includes(key)||(key==='interval'&&draft.interval!=='')));
  const attrs=(key:keyof Draft)=>({name:key,'aria-invalid':visible(key),'aria-describedby':visible(key)?prefix+'-'+key:undefined,onBlur:()=>setTouched(current=>current.includes(key)?current:[...current,key])});
  const fieldError=(key:keyof Draft)=>visible(key)?<span className="eqmbot-field-error" id={prefix+'-'+key} role="alert">{errors[key]}</span>:null;
  function reset(){setDraft(fresh());setEditing(null);setSearch('');setItems([]);setItemName('');setAttempted(false);setTouched([]);setError('');}
  function edit(row:BotWatch){setDraft(fromWatch(row));setEditing(row.id);setSearch('');setItems([]);setItemName(row.options.name??'');setError('');setNotice('');setAttempted(false);setTouched([]);setConfirmDelete(null);label.current?.focus();}
  async function reload(){try{await onReload();setListError('');}catch(e){setListError('Unable to refresh the saved-watch list. '+errorMessage(e));}}
  async function save(event:FormEvent){
    event.preventDefault();if(busy)return;setAttempted(true);setError('');setNotice('');
    const first=Object.keys(errors)[0];
    if(first){(form.current?.elements.namedItem(first) as HTMLElement|null)?.focus();return;}
    setBusy(true);const id=editing;let saved=false;
    try{
      const row=await api<BotWatch>(id===null?'/eqmbot/watches':`/eqmbot/watches/${id}`,{method:id===null?'POST':'PUT',body:JSON.stringify(payload(draft))});
      onSaved(row);saved=true;reset();setNotice(id===null?'Watch created. The form is ready for another watch.':'Watch updated. The form is ready for another watch.');
      label.current?.focus();await reload();
    }catch(e){setError(errorMessage(e));}finally{setBusy(false);if(saved)window.requestAnimationFrame(()=>label.current?.focus());}
  }
  async function remove(row:BotWatch){
    setBusy(true);setListError('');setListNotice('');
    try{await api(`/eqmbot/watches/${row.id}`,{method:'DELETE'});onDeleted(row.id);if(editing===row.id)reset();setConfirmDelete(null);setListNotice(`Deleted ${row.label}.`);await reload();}
    catch(e){setListError(errorMessage(e));}finally{setBusy(false);}
  }
  async function toggle(row:BotWatch){
    setBusy(true);setListError('');setListNotice('');
    try{const next={...fromWatch(row),enabled:!row.enabled};const saved=await api<BotWatch>(`/eqmbot/watches/${row.id}`,{method:'PUT',body:JSON.stringify(payload(next))});onSaved(saved);setListNotice(`${saved.label} ${saved.enabled?'enabled':'paused'}.`);await reload();}
    catch(e){setListError(errorMessage(e));}finally{setBusy(false);}
  }
  async function findItems(){
    if(!search.trim())return;setBusy(true);setError('');
    try{const found=await api<{type_id:number;name:string}[]>('/eqmbot/items?q='+encodeURIComponent(search.trim()));setItems(found);if(!found.length)setError('No SDE items matched this search.');}
    catch(e){setError(errorMessage(e));}finally{setBusy(false);}
  }
  return <section className="eqmbot-watch-manager stacked" aria-label="Public market, character and corporation watches">
    <section aria-label="Saved watches" className="stacked eqmbot-saved-watches">
      <div className="section-heading"><div><h4>Saved watches ({watches.length})</h4><p>Add several character/corporation killboard or market-item watches. Each watch has its own destination and schedule; up to 100 watches total.</p></div><button type="button" disabled={busy} onClick={()=>void reload()}>Refresh saved watches</button></div>
      {listError&&<p className="mini-alert" role="alert">{listError}</p>}{listNotice&&<p role="status">{listNotice}</p>}
      {!watches.length&&<p className="empty">No saved watches yet. Create your first watch below.</p>}
      <div className="eqmbot-watch-list">{watches.map(row=><article key={row.id} aria-label={`Watch ${row.label}`}>
        <div className="section-heading"><strong>{row.label}</strong><span>{row.enabled?'Enabled':'Paused'} · {row.kind==='market'?'Market item':row.kind==='character_kills'?'Character killboard':'Corporation killboard'}</span></div>
        <p><strong>{row.kind==='market'?row.options.name:row.kind==='character_kills'?row.options.character_name:row.options.corporation_name}</strong> · every {row.interval_minutes} minutes</p>
        <p>Server: {guilds.find(g=>g.guild_id===row.guild_id)?.label??row.guild_id} · channel {row.channel_id}</p>
        <p>{row.last_status??'Not checked yet. The first successful check establishes a baseline without sending alerts.'}</p>
        {row.last_checked_at&&<small>Last checked: {new Date(row.last_checked_at).toLocaleString()}</small>}
        {confirmDelete===row.id?<div className="button-row"><span>Delete this watch?</span><button type="button" disabled={busy} onClick={()=>void remove(row)} aria-label={`Confirm delete ${row.label}`}>Confirm delete</button><button type="button" disabled={busy} onClick={()=>setConfirmDelete(null)}>Keep watch</button></div>:<div className="button-row">
          <button type="button" disabled={busy} onClick={()=>edit(row)}>Edit {row.label}</button>
          <button type="button" disabled={busy||editing===row.id} onClick={()=>void toggle(row)}>{row.enabled?'Pause':'Enable'} {row.label}</button>
          <button type="button" disabled={busy} onClick={()=>setConfirmDelete(row.id)}>Delete {row.label}</button>
        </div>}
      </article>)}</div>
      {!!deliveries.length&&<details><summary>Recent watch deliveries</summary>{deliveries.map(d=><p key={d.id}>Watch {d.watch_id}: <strong>{d.state}</strong>{d.message_id?` · message ${d.message_id}`:''}{d.error?` · ${d.error}`:''}</p>)}</details>}
    </section>
    <form ref={form} noValidate onSubmit={event=>void save(event)} aria-label="Watch editor"><fieldset disabled={busy} className="stacked"><legend>{editing===null?'Create a watch':'Edit saved watch'}</legend>
      <p>Watches establish a baseline first, then report later changes. Public killboard coverage is incomplete.</p>
      {error&&<p className="mini-alert" role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
      <div className="eqmbot-fields">
        <label>Watch label<input ref={label} aria-label="Watch label" {...attrs('label')} value={draft.label} maxLength={80} onChange={e=>setDraft({...draft,label:e.target.value})}/>{fieldError('label')}</label>
        <label>Watch type<select aria-label="Watch type" value={draft.kind} onChange={e=>setDraft({...draft,kind:e.target.value as Kind})}><option value="character_kills">Character killboard</option><option value="corporation_kills">Corporation killboard</option><option value="market">Market item</option></select></label>
        <label>Watch server<select aria-label="Watch server" {...attrs('guild_id')} value={draft.guild_id} onChange={e=>setDraft({...draft,guild_id:e.target.value})}><option value="">Choose a configured server</option>{guilds.map(g=><option key={g.guild_id} value={g.guild_id}>{g.label}{g.enabled?'':' (server paused)'}</option>)}</select>{fieldError('guild_id')}</label>
        <label>Watch channel ID<input aria-label="Watch channel ID" {...attrs('channel_id')} value={draft.channel_id} maxLength={20} onChange={e=>setDraft({...draft,channel_id:e.target.value.trim()})}/>{fieldError('channel_id')}</label>
      </div>
      {draft.kind==='character_kills'?<label>Exact character name<input aria-label="Exact character name" {...attrs('character')} value={draft.character} maxLength={255} onChange={e=>setDraft({...draft,character:e.target.value})}/>{fieldError('character')}</label>:draft.kind==='corporation_kills'?<label>Exact corporation name<input aria-label="Exact corporation name" {...attrs('corporation')} value={draft.corporation} maxLength={255} onChange={e=>setDraft({...draft,corporation:e.target.value})}/>{fieldError('corporation')}</label>:<>
        <div className="button-row"><label>Find market item<input aria-label="Find market item" value={search} maxLength={120} onChange={e=>setSearch(e.target.value)}/></label><button type="button" disabled={!search.trim()} onClick={()=>void findItems()}>Search SDE items</button></div>
        <label>Market item<select aria-label="Market item" {...attrs('type_id')} value={draft.type_id} onChange={e=>{setDraft({...draft,type_id:e.target.value});setItemName(items.find(i=>String(i.type_id)===e.target.value)?.name??'');}}><option value="">Select an item</option>{draft.type_id&&!items.some(i=>String(i.type_id)===draft.type_id)&&<option value={draft.type_id}>{itemName||draft.type_id}</option>}{items.map(i=><option key={i.type_id} value={i.type_id}>{i.name}</option>)}</select>{fieldError('type_id')}</label>
        <div className="eqmbot-fields"><label>Hub<select aria-label="Hub" value={draft.hub} onChange={e=>setDraft({...draft,hub:e.target.value})}>{['jita','amarr','hek','dodixie','rens'].map(h=><option key={h}>{h}</option>)}</select></label>
          <label>Quote side<select aria-label="Quote side" value={draft.side} onChange={e=>setDraft({...draft,side:e.target.value})}><option value="sell">Sell</option><option value="buy">Buy</option></select></label>
          <label>Trigger<select aria-label="Trigger" value={draft.direction} onChange={e=>setDraft({...draft,direction:e.target.value})}><option value="change">Percentage change since last check</option><option value="above">Crosses above price</option><option value="below">Crosses below price</option></select></label>
          {draft.direction==='change'?<label>Change percent<input aria-label="Change percent" {...attrs('percent')} type="number" min={.1} max={1000} step="any" value={draft.percent} onChange={e=>setDraft({...draft,percent:e.target.value})}/>{fieldError('percent')}</label>:<label>Price threshold (ISK per unit)<input aria-label="Price threshold (ISK per unit)" {...attrs('threshold')} type="number" min={.01} step="any" value={draft.threshold} onChange={e=>setDraft({...draft,threshold:e.target.value})}/>{fieldError('threshold')}</label>}
        </div>
      </>}
      <div className="button-row"><label>Check interval (minutes)<input aria-label="Check interval (minutes)" {...attrs('interval')} type="number" min={5} max={1440} step={1} value={draft.interval} onChange={e=>setDraft({...draft,interval:e.target.value})}/>{fieldError('interval')}<small>Minimum 5 minutes; default 60 minutes.</small></label><label className="check"><input type="checkbox" checked={draft.enabled} onChange={e=>setDraft({...draft,enabled:e.target.checked})}/>Enable this watch</label></div>
      <div className="button-row"><button type="submit">{busy?'Saving…':editing===null?'Create watch':'Save watch changes'}</button><button type="button" onClick={()=>{reset();setNotice('');label.current?.focus();}}>{editing===null?'Clear watch editor':'Cancel editing'}</button></div>
    </fieldset></form>
  </section>;
}
