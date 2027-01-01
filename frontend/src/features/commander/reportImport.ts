import {readFrames,type Frame} from './resources.ts';

export const format='eqm.observations.v1';
export type Observation={pilot:string;system:string;observed_at:string;category:string;label:string};
export type Mining={kind:'Mining'|'Moon mining';title:string;summary:string;rows:{pilot:string;detail:string}[]};
export type Report=Mining |
  {kind:'Resources';frames:Frame[]} |
  {kind:'Observations';rows:Observation[]} |
  {kind:'Combat'|'Combat & hauling';pilot:string;payload:unknown;trips:number;hits:number};

function observations(text:string):Observation[]{
  const [header,...lines]=text.split(/\r?\n/);
  if(header!=='Pilot name\tSystem name\tObserved UTC\tCategory\tLabel\tSchema')
    throw Error('Choose a tab-separated EQM observations v1 report.');
  const rows:Observation[]=[];
  for(const [i,line] of lines.entries()){
    if(!line.trim())continue;
    const cells=line.split('\t');
    const [pilot,system,observed_at,category,label,schema]=cells;
    if(cells.length!==6 || schema!==format || !/^[\p{L}\p{N}][\p{L}\p{N}\p{M}'’ -]{1,36}$/u.test(pilot) ||
      !/^[\p{L}\p{N} .'-]{1,100}$/u.test(system) || category.length>50 || label.length>64 ||
      !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(observed_at) || !Number.isFinite(Date.parse(observed_at)) ||
      new Date(observed_at).toISOString()!==observed_at.replace('Z','.000Z'))
      throw Error('Check the format or UTC date on line '+(i+2)+'.');
    rows.push({pilot,system,observed_at,category,label});
  }
  if(!rows.length || rows.length>9999)throw Error('Choose between 1 and 9,999 observations.');
  return rows;
}

function count(n:unknown):number {
  if(typeof n!=='number'||!Number.isSafeInteger(n)||n<0)throw Error('Invalid report count.');
  return n;
}
function name(value:unknown){
  if(typeof value!=='string'||!value.trim()||value.length>255)throw Error('Missing pilot or report name.');
  return value.trim();
}
function moonRates(rates:any){
  if(rates==null)return '';
  function speed(n:unknown){
    if(n===null)return '—';
    if(typeof n!=='number'||!Number.isFinite(n)||n<0)throw Error('Invalid mining rate.');
    return n>0&&n<0.01?'<0.01':n.toFixed(2);
  }
  const pair=(r:any)=>speed(r?.ActiveM3PerSecond)+' / '+speed(r?.SessionM3PerSecond);
  const ores=Object.entries(rates.ByOre??{}).map(([ore,r])=>name(ore)+' '+pair(r));
  return ' · Active / session m³/s '+[pair(rates.Total),...ores].join(' · ');
}
function timestamp(value:unknown){
  if(typeof value!=='string'||!Number.isFinite(Date.parse(value)))throw Error('Invalid recording date.');
  return new Date(value).toISOString().slice(0,19).replace('T',' ')+' UTC';
}
function mining(data:any):Mining {
  if(data.Schema==='eqmcom.moon.v1'){
    const r=data.Report;
    if(data.Running!==false)throw Error('Stop and save the moon session before archiving.');
    if(!Array.isArray(r?.Pilots)||!r.Pilots.length||r.Pilots.length>128)throw Error('Invalid moon roster.');
    let units=0;
    const rows=r.Pilots.map((p:any)=>{
      if(!['Lasers','Drones'].includes(p.Role)||p.Error||p.UnparsedRows>0)throw Error('Check the moon pilot logs for errors.');
      units+=count(p.Units);
      return {pilot:name(p.Pilot),detail:p.Role+' · '+p.Units.toLocaleString()+' units'+moonRates(p.Rates)};
    });
    return {kind:'Moon mining',title:timestamp(r.FromUtc),summary:units.toLocaleString()+' units · '+count(r.ActiveSeconds)+' active seconds'+moonRates(r.Rates),rows};
  }
  const totals=data.Totals;
  const pilots=Object.values(totals?.Pilots??{});
  if(!pilots.length||pilots.length>256)throw Error('Invalid mining roster.');
  return {kind:'Mining',title:name(data.Current?.Name)+' · '+timestamp(data.Current.EndUtc.replace(' ','T')+'Z'),
    summary:count(totals.ActiveSeconds)+' active seconds',
    rows:pilots.map((p:any)=>({pilot:name(p.Name),detail:count(p.LaserSeconds)+' laser seconds · '+count(p.IdleSeconds)+' idle seconds'}))};
}

function combat(data:any):Report{
  const {Schema,StartedUtc,SavedUtc,State,IncompleteLastLine,Pilot:p}=data;
  const trips=data.Hauling?.Trips??[];
  if(!p || !Array.isArray(p.Damage)||!Array.isArray(trips)||(!p.Damage.length&&!trips.length))
    throw Error('No combat hits or trips.');
  const Hauling=trips.length?{Trips:trips.map((t:any)=>({
    Events:t.Events.map(({At,Kind,Line,From,To}:any)=>({At,Kind,Line,From,To}))}))}:undefined;
  const payload={Schema,StartedUtc,SavedUtc,State,IncompleteLastLine,Hauling,Pilot:{
    Listener:p.Listener,Start:p.Start,Last:p.Last,
    Damage:p.Damage.map(({Line,At,Amount,Outgoing,SystemName}:any)=>({Line,At,Amount,Outgoing,SystemName})),
    Other:(p.Other??[]).map(({Line,At}:any)=>({Line,At}))}};
  return {kind:Hauling?'Combat & hauling':'Combat',pilot:name(p.Listener),payload,trips:trips.length,hits:p.Damage.length};
}

// Dispatch only by known schema or header. A file never selects an API or database table.
export function parseReport(raw:string):Report{
  const text=raw.replace(/^\uFEFF/,'').trimStart();
  if(!text.startsWith('{'))return {kind:'Observations',rows:observations(text)};
  let data;
  try{data=JSON.parse(text);}catch{return {kind:'Resources',frames:readFrames(text)};}
  switch(data.Schema){
    case 'eqmcom.resources.v1':return {kind:'Resources',frames:readFrames(text)};
    case 'eqmcom.combat.v1':return combat(data);
    case 'eqmcom.moon.v1':case 'eqmcom.mining.v1':return mining(data);
    default:throw Error('Unknown report schema. No data was saved.');
  }
}

export type Stored={id:string;report:Mining};
export async function archive(userId:number,save?:Mining,remove?:string):Promise<Stored[]>{
  const id=save?Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(save))))).join('-'):'';
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open('eqm.mining.'+userId,1);
    request.onupgradeneeded=()=>request.result.createObjectStore('reports',{keyPath:'id'});
    request.onerror=()=>reject(Error('Browser storage unavailable.'));
    request.onsuccess=()=>{
      const db=request.result;
      const tx=db.transaction('reports',save||remove?'readwrite':'readonly');
      const store=tx.objectStore('reports');
      if(save)store.put({id,report:save});
      if(remove)store.delete(remove);
      const read=store.getAll();
      tx.oncomplete=()=>{db.close();resolve(read.result);};
      tx.onabort=()=>{db.close();reject(Error('Could not update browser storage.'));};
    };
  });
}
