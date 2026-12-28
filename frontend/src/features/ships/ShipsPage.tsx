import {useEffect,useState} from 'react';
import {ChevronDown,RefreshCw,Store,Warehouse} from 'lucide-react';
import {api} from '../../lib/api';
import {cents,line,rowKey,type Basis,type Facility,type Hull,type Inventory,type Pick,type Quote} from './pricing';
import './ships.css';

type Context={pilots:{id:number;name:string}[];market:boolean;exchange:boolean};
const isk=(value:number|null|undefined)=>value==null?'—':value.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const stamp=(value:string)=>new Date(value).toISOString().slice(0,19).replace('T',' ')+' UTC';
const failure=(e:unknown)=>e instanceof Error?e.message:'Unable to load ships.';
const sum=(rows:Hull[])=>rows.reduce((n,h)=>n+h.quantity,0);
const labels={sell:'Sell',split:'Split',buy:'Buy'};

function useQuotes(types:number[],market:boolean){
  const [prices,setPrices]=useState<Record<number,Quote|null>>({});
  const [revision,reload]=useState(0);
  const key=market?[...new Set(types)].sort((a,b)=>a-b).join(','):'';
  useEffect(()=>{
    if(!key)return;
    const controller=new AbortController();
    const queue=key.split(',').map(Number).filter(id=>!prices[id] || Date.now()-Date.parse(prices[id]!.at)>=120000);
    async function worker(){
      while(queue.length&&!controller.signal.aborted){
        const id=queue.shift()!;
        let q:Quote|null=null;
        try{q=await api<Quote>('/ships/quotes/'+id,{signal:controller.signal});}catch{/* Show missing prices separately. */}
        if(!controller.signal.aborted)setPrices(old=>({...old,[id]:q}));
      }
    }
    for(let i=0;i<3;i++)void worker();
    const timer=window.setInterval(()=>{if(!document.hidden)reload(n=>n+1);},120000);
    return ()=>{controller.abort();window.clearInterval(timer);};
  },[key,revision]);
  return {prices,refresh:()=>{setPrices({});reload(n=>n+1);}};
}

export function ShipsPage(){
  const [context,setContext]=useState<Context>();
  const [pilot,setPilot]=useState(0);
  const [error,setError]=useState('');
  const [basis,setBasis]=useState<Basis>('sell');
  const [percent,setPercent]=useState(100);
  const [inventory,setInventory]=useState<Inventory>();
  const [expanded,setExpanded]=useState<(number|null)[]>([]);
  const [selection,setSelection]=useState<Record<string,Pick>>({});
  const [saving,setSaving]=useState(false);
  const [version,setVersion]=useState(0);
  const [saved,setSaved]=useState('');
  const [query,setQuery]=useState('');
  useEffect(()=>{
    const controller=new AbortController();
    api<Context>('/ships/pilots',{signal:controller.signal}).then(c=>{
      if(!controller.signal.aborted){setContext(c);setPilot(c.pilots[0]?.id??0);}
    }).catch(e=>{if(!controller.signal.aborted)setError(failure(e));});
    return ()=>controller.abort();
  },[]);
  useEffect(()=>{
    if(!pilot)return;
    const controller=new AbortController();
    api<Inventory>('/ships/pilots/'+pilot,{signal:controller.signal}).then(data=>{
      if(controller.signal.aborted)return;
      setInventory(data);setExpanded(data.facilities.length?[data.facilities[0].id]:[]);
    }).catch(e=>{if(!controller.signal.aborted)setError(failure(e));});
    return ()=>controller.abort();
  },[pilot,version]);
  const groups=inventory?.facilities??[];
  const picked=groups.flatMap(g=>g.rows.map(h=>({g,h,key:rowKey(g,h)}))).filter(x=>selection[x.key]);
  const facility=picked[0]?.g;
  const visible=groups.map(g=>({...g,rows:g.rows.filter(h=>[g.name,h.name,h.ship_class].join(' ').toLowerCase().includes(query.trim().toLowerCase()))})).filter(g=>g.rows.length);
  const {prices,refresh}=useQuotes([...visible.filter(g=>expanded.includes(g.id)).flatMap(g=>g.rows.map(h=>h.type_id)),
    ...picked.map(x=>x.h.type_id)],!!context?.market);
  const price=(h:Hull)=>cents(prices[h.type_id]??undefined,basis,percent);
  const lines=picked.map(({key,h})=>line(selection[key],h,price(h)));
  const total=lines.reduce((n,l)=>n+(l?.subtotal??0),0);
  const valid=!!facility?.id && lines.length>0 && lines.every(Boolean) && Number.isSafeInteger(total);
  const times=Object.values(prices).flatMap(q=>q?[Date.parse(q.at)]:[]);
  const pilotName=context?.pilots.find(p=>p.id===pilot)?.name;
  function changePilot(id:number){
    if(picked.length&&!window.confirm('Clear the current selection and load ships?'))return;
    setInventory(undefined);setSelection({});setError('');setQuery('');setSaved('');
    setPilot(id);setVersion(v=>v+1);
  }
  function update(key:string,pick?:Pick){
    setError('');setSaved('');
    setSelection(old=>{const next={...old};if(pick)next[key]=pick;else delete next[key];return next;});
  }
  function choosePrice(b:Basis,p:number){
    setBasis(b);setPercent(p);
    setSelection(old=>Object.fromEntries(Object.entries(old).map(([k,v])=>[k,{quantity:v.quantity}])));
  }
  async function save(){
    if(!valid||saving)return;
    setSaving(true);setError('');
    try{
      const response=await api<{public_id:string}>('/ships/pilots/'+pilot+'/draft',{
        method:'POST',body:JSON.stringify({facility_id:facility.id,ships:lines.map(l=>({
          type_id:l!.type_id,quantity:l!.quantity,empty:l!.empty,unit_price:l!.unit_price
        }))})
      });
      setSelection({});setSaved(response.public_id);
    }catch(e){setError(failure(e));}
    finally{setSaving(false);}
  }
  function hullRow(g:Facility,h:Hull){
    const key=rowKey(g,h),pick=selection[key],q=prices[h.type_id],ask=price(h);
    const listed=pick?.price===undefined?ask:line({...pick,quantity:'1'},h,ask)?.subtotal;
    const disabled=saving||!context?.exchange||!g.id||!!(facility&&facility.id!==g.id)||(!pick&&picked.length>=100);
    return <div className={'sh-row'+(pick?' selected':'')} key={key}>
      <label className="sh-hull">
        <input type="checkbox" checked={!!pick} disabled={disabled} onChange={()=>update(key,pick?undefined:{quantity:'1'})}
          aria-label={'Select '+h.name+(h.empty?' empty':' with contents')}/>
        <img width="42" height="42" loading="lazy" referrerPolicy="no-referrer" alt="" src={'https://images.evetech.net/types/'+h.type_id+'/icon?size=64'} onError={e=>e.currentTarget.hidden=true}/>
        <span><strong>{h.name}</strong><small>{h.ship_class}</small></span>
      </label>
      <span className={'sh-condition'+(h.empty?' empty':'')}>{h.empty?'Empty hull':'Has contents'}</span>
      <span className="sh-cell" data-label="Owned">{h.quantity.toLocaleString()}</span>
      <span className="sh-cell" data-label="Jita sell" title={q?'Jita 4-4 · '+stamp(q.at):''}>
        {!context?.market?'Restricted':q===undefined?'Loading…':q===null?'Unavailable':isk(q.sell)}
        {q&&basis!=='sell'&&<small>{labels[basis]} {isk(q[basis])}</small>}
      </span>
      <span className="sh-cell sh-target" data-label="List per hull">{listed==null?'—':isk(listed/100)}{pick?.price!==undefined&&<small>Manual</small>}</span>
      <label className="sh-cell" data-label="List qty"><input aria-label={'Quantity for '+h.name+(h.empty?' empty':' with contents')}
        type="number" min={1} max={h.quantity} step={1} disabled={disabled||!pick} value={pick?.quantity??''} placeholder="—"
        onChange={e=>update(key,{...pick,quantity:e.target.value})}/></label>
    </div>;
  }
  return <div className="sh-page">
    <section className="panel sh-tools">
      <label>Pilot<select disabled={saving||!pilot} value={pilot} onChange={e=>changePilot(Number(e.target.value))}>
        {context?.pilots.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
      </select></label>
      <div><span>Jita 4-4 · Price basis</span>
        <div className="sh-basis">{(['sell','split','buy'] as const).map(b=><button key={b} disabled={saving||!context?.market}
          aria-pressed={basis===b} onClick={()=>choosePrice(b,percent)}>{labels[b]}</button>)}</div>
      </div>
      <label><span>List price <strong>{percent}% of Jita {labels[basis]}</strong></span>
        <input aria-label="Percentage of Jita price" type="range" min="1" max="200" step="1" value={percent}
          disabled={saving||!context?.market} onChange={e=>choosePrice(basis,Number(e.target.value))}/></label>
      <button disabled={saving||!context?.market} onClick={()=>choosePrice('sell',100)}>Reset</button>
    </section>
    <div className="sh-meta"><span>ESI station orders · Split is halfway between buy and sell. Prices exclude contents.</span>
      {!!times.length&&<small>Last quote · {stamp(new Date(Math.max(...times)).toISOString()).slice(11)}</small>}
      <button disabled={saving||!context?.market} onClick={refresh}><RefreshCw size={14}/> Refresh prices</button></div>
    {error&&<div className="mini-alert" role="alert">{error}</div>}
    {saved&&<section className="panel sh-meta" role="status">Draft saved. Review the price and pickup location before publishing.
      <a href={'#exchange/'+encodeURIComponent(saved)}>Review in Corporate Exchange →</a></section>}
    {!error&&!inventory&&<section className="panel">{context&&!context.pilots.length?'Link a pilot to see your ships.':'Loading hangars…'}</section>}
    {inventory&&<>
      <div className="sh-meta"><div><h3>{sum(groups.flatMap(g=>g.rows)).toLocaleString()} ships · {groups.length} locations</h3>
        <small>{inventory.synced?'Latest asset sync · '+stamp(inventory.synced):'No sync time available'}</small></div>
        <div className="sh-actions"><input type="search" placeholder="Find hull or facility" aria-label="Find hull or facility" value={query} onChange={e=>setQuery(e.target.value)}/>
          <button disabled={saving} onClick={()=>changePilot(pilot)}>Reload ships</button></div></div>
      {facility&&<div className="sh-meta sh-selection"><span>{facility.name} · {valid?isk(total/100)+' ISK':'Check price or quantity'}</span>
        <button onClick={()=>document.getElementById('ship-draft')?.scrollIntoView({block:'end'})}>Review selection ↓</button></div>}
      {context&&!context.exchange&&<p>Corporate Exchange access is required to create listings.</p>}
      {!visible.length&&<section className="panel">{groups.length?'No matching hulls or facilities.':'No ships found. Sync this pilot’s assets in ESI Sync.'}</section>}
      {visible.map(g=>{
        const show=expanded.includes(g.id);
        return <section className="sh-facility" key={g.id??'unknown'}>
          <button className="sh-toggle" aria-expanded={show} onClick={()=>setExpanded(old=>show?old.filter(id=>id!==g.id):[...old,g.id])}>
            <Warehouse size={20}/><strong>{g.name}</strong><span>{sum(g.rows)} {sum(g.rows)===1?'ship':'ships'} · {sum(g.rows.filter(h=>h.empty))} empty</span>
            <ChevronDown size={18}/></button>
          {show&&<>
            {!g.id&&<p>Resolve the pickup facility before listing these ships.</p>}
            {facility&&g.id&&facility.id!==g.id&&<p>Clear the selection to list ships from this facility.</p>}
            <div className="sh-row sh-head"><span>Hull / class</span><span>Condition</span><span>Owned</span>
              <span>Jita sell · ISK</span><span>List / hull · ISK</span><span>List qty</span></div>
            {g.rows.map(h=>hullRow(g,h))}
          </>}
        </section>;
      })}
    </>}
    {facility&&<section id="ship-draft" className="panel sh-draft">
      <div className="sh-meta"><h3><Store size={18}/> Corporate Exchange draft</h3><button disabled={saving} onClick={()=>{setSelection({});setError('');}}>Clear selection</button></div>
      <p><strong>{pilotName}</strong> · {facility.name}</p>
      <p>{picked.length===1?'Sold individually.':'One complete lot.'} Hulls only. Remove any fittings, rigs, drones and cargo before delivery.</p>
      {picked.map(({key,h},i)=>{
        const pick=selection[key],base=price(h);
        return <div key={key} className="sh-line">
          <span>{h.name} · {h.empty?'Empty':'Has contents'} × {pick.quantity||'?'}</span>
          <label>ISK / hull <input type="number" min="0.01" step="0.01" aria-label={'Unit price for '+h.name} disabled={saving}
            placeholder="Enter price" value={pick.price??(base==null?'':(base/100).toFixed(2))}
            onChange={e=>update(key,{...pick,price:e.target.value})}/></label>
          <strong>{lines[i]?isk(lines[i]!.subtotal/100)+' ISK':'Check price or quantity'}</strong>
          <button aria-label={'Remove '+h.name} disabled={saving} onClick={()=>update(key)}>Remove</button></div>;
      })}
      <small>Enter a unit price if no quote is available. Moving the slider or changing the basis resets manual prices.</small>
      <div className="sh-meta"><h3>Total · {valid?isk(total/100)+' ISK':'—'}</h3>
        <button className="sh-save" disabled={!valid||saving} onClick={()=>void save()}>{saving?'Saving…':'Create Exchange draft'}</button></div>
    </section>}
  </div>;
}
