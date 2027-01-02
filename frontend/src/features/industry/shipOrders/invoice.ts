import type {calculate} from "../../manufacturing/buildPlanner";
import type {Material} from "../../manufacturing/buildPlanner";

export type Chain = ReturnType<typeof calculate>;
export type Rate = {
  price:string;source:string;market?:string|null;stock_cost?:string;purchase_cost?:string;
};
export type Draft = {
  prices: Record<number,Rate>;
  charges: {label:string;amount:string}[];
};
export type Build = {name:string;quantity:number;total:string|null};
export type Receipt = {id:string;recorded_at:string;image:boolean;lines:{index:number;quantity:number;paid:string}[];
  other?:{name:string;quantity:number;paid:string}[]};
export type Actual = {
  lines:{index:number;required:number;bought:number;paid:string}[];
  receipts:Receipt[];stock:string;extras:string;purchased:string;unquoted?:string;total:string;complete:boolean;
};
export type Invoice = {
  actual?:Actual;hidden?:boolean;breakdown_at?:string;
  lines: {name:string;quantity:number;on_hand?:number;unit:string;total:string;
    market?:string;benchmark?:string;stock_cost?:string;purchase_cost?:string}[];
  charges: {name:string;total:string}[];
  builds: Build[];
  materials:string;total:string;shared_at:string;hull_totals:string[];
};
export const emptyDraft:Draft={prices:{},charges:[{label:"BPC pack",amount:""},{label:"Labor",amount:""}]};

// Wire totals are strings of hundredths of ISK, even above Number.MAX_SAFE_INTEGER.
export function cents(value:string){
  if(!/^\d{1,15}(\.\d{1,2})?$/.test(value))return null;
  const [whole,fraction=""]=value.split(".");
  return BigInt(whole)*100n+BigInt(fraction.padEnd(2,"0"));
}
export function money(value:bigint|string){
  const n=BigInt(value);
  return (n/100n).toLocaleString("en-US")+"."+(n%100n).toString().padStart(2,"0");
}

// Round the magnitude to the nearest basis point without converting ISK to floats.
export function priceDifference(unit:bigint|null,market:bigint|null){
  if(unit===null||!market)return null;
  if(unit===market)return "0.00% · At market";
  const discount=unit<market;
  const gap=discount?market-unit:unit-market;
  const points=(gap*10000n+market/2n)/market;
  return (points?money(points):"<0.01")+"% "+(discount?"discount":"overcharge");
}

// Older drafts used source to distinguish a fetched price from a manual one.
export function pricing(rate?:Rate){
  const legacyQuote=rate?.market==null&&!!rate?.source;
  return {...rate,source:rate?.source??"",market:legacyQuote?rate!.price:rate?.market??"",
    price:legacyQuote?"":rate?.price??""};
}

export function preview(chain:Chain,draft:Draft){
  const costs=new Map<number,bigint|null>();
  const needs=new Map(chain.rows.map(row=>[row.item.id,BigInt(row.quantity)]));
  const lines=chain.rows.filter(row=>row.used+row.purchase>0).map(({item,used,purchase})=>{
    const quantity=used+purchase;
    const rate=pricing(draft.prices[item.id]);
    const unit=cents(rate.price||rate.market);
    const total=unit===null?null:unit*BigInt(quantity);
    costs.set(item.id,total);
    return {item,quantity,on_hand:used,unit,rate,total};
  }).sort((a,b)=>a.item.name.localeCompare(b.item.name));
  const builds:Build[]=[];
  // Children first. Spread the full batch cost across all consumers of that type.
  for(const job of chain.jobs){
    if(job.item.id===chain.product.id)continue;
    const id=job.item.id;
    let cost:bigint|null=0n;
    for(const {item,quantity} of job.inputs){
      const child=costs.get(item.id);
      if(child===null){cost=null;break;}
      const demand=needs.get(item.id)!;
      cost+=((child??0n)*BigInt(quantity)+demand/2n)/demand;
    }
    const stock=costs.get(id);
    costs.set(id,cost===null||stock===null?null:cost+(stock??0n));
    const row=chain.rows.find(r=>r.item.id===id)!;
    builds.push({name:job.item.name,quantity:row.quantity-row.used,total:cost?.toString()??null});
  }
  const materials=lines.reduce((sum,l)=>sum+(l.total??0n),0n);
  const charges=draft.charges.filter(c=>c.amount);
  const extras=charges.reduce((sum,c)=>sum+(cents(c.amount)??0n),0n);
  const missing=lines.filter(l=>l.total===null).length;
  const unnamed=charges.some(c=>!c.label.trim());
  const invalid=Object.values(draft.prices).some(r=>[r.price,r.market,r.stock_cost,r.purchase_cost].some(v=>v&&cents(v)===null))
    ||charges.some(c=>cents(c.amount)===null);
  const unresolved=chain.rows.some(r=>r.mode==="build"&&!r.item.recipe&&r.quantity>r.used);
  return {lines,builds,materials,extras,total:materials+extras,missing,invalid,unnamed,unresolved,
    ready:!!(lines.length||charges.length)&&!missing&&!unnamed&&!invalid&&!unresolved};
}

export function orderPreview(chains:Chain[],draft:Draft){
  const parts=chains.map(chain=>preview(chain,draft));
  const combined=new Map<number,ReturnType<typeof preview>["lines"][number]>();
  for(const part of parts)for(const line of part.lines){
    const prev=combined.get(line.item.id);
    if(!prev)combined.set(line.item.id,{...line});
    else{
      prev.quantity+=line.quantity;
      prev.on_hand+=line.on_hand;
      if(prev.total!==null&&line.total!==null)prev.total+=line.total;
    }
  }
  const lines=[...combined.values()].sort((a,b)=>a.item.name.localeCompare(b.item.name));
  const materials=parts.reduce((n,p)=>n+p.materials,0n);
  const missing=lines.filter(l=>l.total===null).length;
  const builds=parts.flatMap((p,i)=>p.builds.map(b=>({...b,name:(parts.length>1?"#"+(i+1)+" · ":"")+b.name})));
  const hullTotals=parts.length>1?parts.map(p=>p.materials.toString()):[];
  const unresolved=parts.some(p=>p.unresolved)||lines.some(l=>!Number.isSafeInteger(l.quantity));
  const {extras,invalid,unnamed}=parts[0];
  const ready=!!(lines.length||draft.charges.some(c=>c.amount))&&!missing&&!invalid&&!unnamed&&!unresolved;
  return {lines,builds,hullTotals,materials,extras,total:materials+extras,missing,invalid,unnamed,unresolved,ready};
}

type Bill=ReturnType<typeof orderPreview>;

// Prices remain editable. Quantities and the stock split come from the same
// snapshot as the receipts, even if the current hangar now has finished parts.
export function quotedPreview(shared:Invoice|null,items:Material[],draft:Draft,live:Bill){
  if(!shared?.actual)return null;
  const byName=new Map(items.map(item=>[item.name,item]));
  if(byName.size!==items.length||new Set(shared.lines.map(l=>l.name)).size!==shared.lines.length)return null;
  const lines:Bill["lines"]=[];
  for(const l of shared.lines){
    const item=byName.get(l.name);
    if(!item||l.on_hand===undefined)return null;
    const rate=pricing(draft.prices[item.id]);
    const unit=cents(rate.price||rate.market);
    lines.push({item,quantity:l.quantity,on_hand:l.on_hand,rate,unit,total:unit===null?null:unit*BigInt(l.quantity)});
  }
  const materials=lines.reduce((sum,l)=>sum+(l.total??0n),0n);
  const missing=lines.filter(l=>l.total===null).length;
  const bill:Bill={...live,lines,missing,materials,total:materials+live.extras,unresolved:false,
    builds:shared.builds,hullTotals:shared.hull_totals,ready:!missing&&!live.invalid&&!live.unnamed&&
      (!!lines.length||draft.charges.some(c=>c.amount))};
  return bill;
}

export function materialChanges(shared:Invoice,lines:Bill["lines"]){
  const next=new Map(lines.map(l=>[l.item.name,l]));
  const changes:string[]=[];
  for(const old of shared.lines){
    const l=next.get(old.name);
    next.delete(old.name);
    if(!l)changes.push(old.name+" · removed ("+old.quantity.toLocaleString()+")");
    else if(old.quantity!==l.quantity||old.on_hand!==l.on_hand){
      changes.push(old.name+" · "+old.quantity.toLocaleString()+" → "+l.quantity.toLocaleString()+
        (old.on_hand===l.on_hand?"":" · on hand "+(old.on_hand??0).toLocaleString()+" → "+l.on_hand.toLocaleString()));
    }
  }
  for(const l of next.values())changes.push(l.item.name+" · added ("+l.quantity.toLocaleString()+")");
  return changes;
}

// Keep the physical stock counts for the server's stale-inventory check.
// Only the invoice split changes when purchased units also appear in stock.
export function reconcilePurchases(lines:ReturnType<typeof orderPreview>["lines"],shared:Invoice|null){
  const receipts=shared?.actual?.receipts.length??0;
  if(!shared?.actual||!receipts)return {lines,receipts,overlaps:0,conflict:""};
  const purchased=new Map<string,number>();
  for(const l of shared.actual.lines)if(l.bought)purchased.set(shared.lines[l.index].name,l.bought);
  const quantities=new Map(lines.map(l=>[l.item.name,l.quantity]));
  let conflict="",overlaps=0;
  if(quantities.size!==lines.length||new Set(shared.lines.map(l=>l.name)).size!==shared.lines.length){
    conflict="Duplicate material names prevent matching purchases.";
  }
  for(const r of shared.actual.receipts)for(const extra of r.other??[]){
    const name=lines.find(l=>l.item.name.toLowerCase()===extra.name.toLowerCase())?.item.name;
    if(name)purchased.set(name,(purchased.get(name)??0)+extra.quantity);
  }
  for(const [name,count] of purchased){
    if((quantities.get(name)??0)<count){
      conflict+="Keep at least "+count.toLocaleString()+" units of "+name+" in the estimate to cover recorded purchases. ";
    }
  }
  const adjusted=lines.map(line=>{
    const remaining=line.quantity-(purchased.get(line.item.name)??0);
    if(remaining>=line.on_hand||remaining<0)return line;
    overlaps++;
    return {...line,on_hand:remaining};
  });
  return {lines:adjusted,receipts,overlaps,conflict};
}

// Keep one rate and appraisal per type. Older shared copies never recorded stock use.
export function materialGroups<T extends {quantity:number;on_hand?:number;unit:bigint|string|null}>(lines:T[]){
  const legacy=lines.some(line=>line.on_hand===undefined);
  const groups=legacy?["Materials & components"]:["On hand","To buy"];
  return groups.map((label,index)=>{
    const rows=lines.flatMap(line=>{
      const quantity=legacy?line.quantity:index===0?line.on_hand!:line.quantity-line.on_hand!;
      if(!quantity)return [];
      const amount=line.unit===null?null:BigInt(line.unit)*BigInt(quantity);
      return [{line,quantity,amount}];
    });
    const subtotal=rows.some(r=>r.amount===null)?null:rows.reduce((sum,r)=>sum+r.amount!,0n);
    return {label,rows,subtotal};
  }).filter(group=>group.rows.length);
}
