export type Resource = {key:string;name:string;type_id?:number|null};
export const surveyTemplateCsv=(resources:Resource[])=>["System","Planet","Planet Type","Reported Size km","Size Basis","POCO Tax %",...resources.map(r=>r.name),"Observed On","Notes"].map(v=>`"${v.replace(/"/g,'""')}"`).join(",")+"\r\n";
export type Density = {value:number;source:"personal"|"shared"|"community";observed_on:string|null;notes:string};
export type PlanetResourceRow = {planet_id:number;name:string;number:number|null;planet_type:string;system:string;system_id:number;constellation:string|null;region:string|null;security:number|null;diameter_km:number|null;radius_km?:number|null;type_id?:number;reported_size_km?:number|null;reported_size?:{value:number;basis:string;source:string;observed_on:string;notes:string}|null;poco_tax_percent?:number|null;poco_tax?:{value:number;source:string;observed_on:string;notes:string}|null;jumps:number|null;resources:string[];cells:Record<string,{density:Density|null;measured:{index:number;samples:number}|null}>;provider_fetched_at:number|null;provider_stale:boolean;personal_override:boolean;shared_override:boolean};
export type ProviderStatus = {url:string;fetched_at:number|null;next_refresh_at:number;refreshing:boolean;stale:boolean;error:string|null;summary:{received:number;matched:number;unresolved:number;rejected?:number}|null;observation_dates_available:false};
export type ResourceTable = {planets:PlanetResourceRow[];total:number;catalog_planets:number;offset:number;limit:number;regions:string[];resources:Resource[];provider:ProviderStatus;capabilities:{personal:boolean;shared:boolean;refresh:boolean};revisions:{personal:number;shared:number};note:string};
export type SurveyRow = {planet_id:number;name:string;planet_type:string;densities:Record<string,number>;observed_on:string;notes:string;reported_size_km?:number|null;size_basis?:string|null;poco_tax_percent?:number|null;poco_tax_basis?:string|null};
export type SurveyPreview = {id:string;scope:"personal"|"shared";rows:SurveyRow[];observations:number;sizes?:number;poco_taxes?:number;expires_at:number;revision:number};
export type SurveyHistory = {id:number;scope:"personal"|"shared";densities:Record<string,number|null>;observed_on:string;notes:string;created_at:string;reported_size_km?:number|null;size_basis?:string|null;poco_tax_percent?:number|null;poco_tax_basis?:string|null};

export const surveyCsv=(planetId:number,values:Record<string,string>,size="",basis="unspecified",pocoTax="")=>{
  const entries=Object.entries(values).filter(([,v])=>v.trim()!=="");
  const csv=(value:string)=>`"${value.replace(/"/g,'""')}"`;
  if(size.trim()||pocoTax.trim()) return [["Planet ID","Reported Size km","Size Basis","POCO Tax %",...entries.map(([k])=>k)].map(csv).join(","),[String(planetId),size,basis,pocoTax,...entries.map(([,v])=>v)].map(csv).join(",")].join("\n");
  return ["Planet ID,Resource,Density",...entries.map(([key,value])=>`${planetId},${csv(key)},${csv(value)}`)].join("\n");
};
