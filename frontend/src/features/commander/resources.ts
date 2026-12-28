export type Client = {
  Slot:number; State:'Focused'|'Background'|'Minimized'|'Unknown'; Resident:number; Private:number;
  PrivateResident:number|null; Video:number|null; Shared:number|null; Cpu:number|null; Faults:number|null;
};
export type Frame = {
  Schema:'eqmcom.resources.v1'; Utc:string; Ram:number; Available:number; Commit:number; Limit:number;
  Commander:number; PagesIn:number|null; PagesOut:number|null; Video:number|null; Shared:number|null; Clients:Client[];
};
const valid = (n:unknown) => typeof n==='number' && Number.isFinite(n) && n>=0 && n<1e12;
const optional = (n:unknown) => n===null || valid(n);
export function readFrames(text:string,following=false):Frame[] {
  const frames:Frame[]=[];
  if(following) text=text.slice(0,text.lastIndexOf('\n')+1);
  for(const line of text.split('\n')) {
    if(!line.trim()) continue;
    const f:Frame=JSON.parse(line);
    if(!f || f.Schema!=='eqmcom.resources.v1' || typeof f.Utc!=='string' || !Number.isFinite(Date.parse(f.Utc)) ||
      ![f.Ram,f.Available,f.Commit,f.Limit,f.Commander].every(valid) || !f.Ram || !f.Limit || f.Available>f.Ram ||
      ![f.Video,f.Shared,f.PagesIn,f.PagesOut].every(optional) || !Array.isArray(f.Clients) || f.Clients.length>128 ||
      !f.Clients.every(c=> c && Number.isSafeInteger(c.Slot) && c.Slot>0 &&
        ['Focused','Background','Minimized','Unknown'].includes(c.State) && [c.Resident,c.Private].every(valid) &&
        [c.PrivateResident,c.Cpu,c.Video,c.Shared,c.Faults].every(optional)) ||
      new Set(f.Clients.map(c=>c.Slot)).size!==f.Clients.length ||
      (frames.length && Date.parse(f.Utc)<Date.parse(frames[frames.length-1].Utc)) || frames.length>=43200)
      throw new Error('Invalid Commander resource sample');
    frames.push(f);
  }
  if(!frames.length) throw new Error('No complete samples');
  return frames;
}

export function average(values:(number|null)[]) {
  const known=values.filter((v):v is number=>v!==null);
  return known.length?known.reduce((a,b)=>a+b,0)/known.length:null;
}
export function groups(frames:Frame[]) {
  const bySlot=new Map<number,Client[]>();
  for(const frame of frames) for(const c of frame.Clients) {
    if(!bySlot.has(c.Slot)) bySlot.set(c.Slot,[]);
    bySlot.get(c.Slot)!.push(c);
  }
  return [...bySlot].map(([slot,list])=>{
    const focus=list.filter(c=>c.State==='Focused'), back=list.filter(c=>c.State==='Background');
    const mini=list.filter(c=>c.State==='Minimized');
    return {slot,focus,back,mini,peak:list.reduce((n,c)=>Math.max(n,c.Resident),0)};
  });
}

export function project(frame:Frame,target:number) {
  const extra=target-frame.Clients.length;
  const background=frame.Clients.filter(c=>c.State==='Background');
  if(extra<=0 || !background.length) return null;
  const gpu=background.every(c=>c.Video!=null)?average(background.map(c=>c.Video)):null;
  return {
    extra,
    available:frame.Available-extra*average(background.map(c=>c.Resident))!,
    commit:frame.Commit+extra*average(background.map(c=>c.Private))!,
    video:frame.Video==null || gpu==null?null:frame.Video+extra*gpu
  };
}
