import {calculate,initialSettings,type Settings,type Snapshot,type BlueprintCopy} from "../../manufacturing/buildPlanner.ts";
import type {Manual} from "./RecipeEditor";

type Build = Omit<Settings,"runs"|"deep"|"split"|"selected"|"destination"> & {
  rootTE:number;componentTE:number;copies:Record<number,BlueprintCopy[]>;times:Record<number,number>;
};
export type Plan = Build & {selected:string[];destination:string;manual:Manual[];other_builds:Build[]};

function config({rootME,componentME,rootTE,componentTE,copies,modes,efficiencies,times}:Build):Build{
  return {rootME,componentME,rootTE,componentTE,copies,modes,efficiencies,times};
}

export function splitHulls(plan:Plan,count:number):Plan{
  const next={...config(plan),copies:{}};
  return {...plan,other_builds:Array.from({length:count-1},()=>next)};
}

export function editHull(saved:Plan,index:number,edited:Plan):Plan{
  if(!index)return edited;
  const {selected,destination,manual}=edited;
  return {...saved,selected,destination,manual,
    other_builds:saved.other_builds.map((b,i)=>i===index-1?config(edited):b)};
}

export function hullBuilds(data:Snapshot,plan:Plan,quantity:number){
  const recipe=data.items.find(i=>i.id===data.root)?.recipe;
  if(!recipe)return [];
  const runs=Math.ceil((plan.other_builds.length?1:quantity)/recipe.output);
  let stock=data.stock;
  return [plan,...plan.other_builds].map((b,index)=>{
    const settings={...initialSettings,...config(b),selected:plan.selected,destination:plan.destination,runs};
    const snapshot={...data,stock};
    try{
      const result=calculate(snapshot,settings);
      // Deduct each pickup from its physical buckets only once, even for overlapping selections.
      if(index<plan.other_builds.length&&result.pickups.length){
        stock=stock.map(bucket=>({...bucket,items:{...bucket.items}}));
        for(const pickup of result.pickups)for(const line of pickup.lines){
          let left=line.quantity;
          for(const bucket of stock){
            if(!bucket.keys.includes(pickup.source.key)||!bucket.items[line.item.id])continue;
            const take=Math.min(left,bucket.items[line.item.id]);
            bucket.items[line.item.id]-=take;
            left-=take;
            if(!left)break;
          }
        }
      }
      return {settings,snapshot,result};
    }catch{return {settings,snapshot,result:undefined};}
  });
}
