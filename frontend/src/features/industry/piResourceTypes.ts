export type Resource = {key:string;name:string};
export type Density = {value:number;source:"personal"|"shared"|"community";observed_on:string|null;notes:string};
export type PlanetResourceRow = {planet_id:number;name:string;number:number|null;planet_type:string;system:string;system_id:number;constellation:string|null;region:string|null;security:number|null;diameter_km:number|null;jumps:number|null;resources:string[];cells:Record<string,{density:Density|null;measured:{index:number;samples:number}|null}>;provider_fetched_at:number|null;provider_stale:boolean;personal_override:boolean;shared_override:boolean};
export type ProviderStatus = {url:string;fetched_at:number|null;next_refresh_at:number;refreshing:boolean;stale:boolean;error:string|null;summary:{received:number;matched:number;unresolved:number;rejected?:number}|null;observation_dates_available:false};
export type ResourceTable = {planets:PlanetResourceRow[];total:number;catalog_planets:number;offset:number;limit:number;regions:string[];resources:Resource[];provider:ProviderStatus;capabilities:{personal:boolean;shared:boolean;refresh:boolean};revisions:{personal:number;shared:number};note:string};
export type SurveyRow = {planet_id:number;name:string;planet_type:string;densities:Record<string,number>;observed_on:string;notes:string};
export type SurveyPreview = {id:string;scope:"personal"|"shared";rows:SurveyRow[];observations:number;expires_at:number;revision:number};
export type SurveyHistory = {id:number;scope:"personal"|"shared";densities:Record<string,number|null>;observed_on:string;notes:string;created_at:string};

export const surveyCsv=(planetId:number,values:Record<string,string>)=>{
  const entries=Object.entries(values).filter(([,v])=>v.trim()!=="");
  const csv=(value:string)=>`"${value.replace(/"/g,'""')}"`;
  return ["Planet ID,Resource,Density",...entries.map(([key,value])=>`${planetId},${csv(key)},${csv(value)}`)].join("\n");
};
