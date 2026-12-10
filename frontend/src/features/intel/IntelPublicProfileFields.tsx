import type {PublicProfile} from "./types";

const organizations={corporation_id:{kind:"corporation",label:"Corporation",name:"corporation_name"},alliance_id:{kind:"alliance",label:"Alliance",name:"alliance_name"},executor_corporation_id:{kind:"corporation",label:"Executor corporation",name:"executor_corporation_name"}} as const;
const hidden=new Set(["history","description","name","source_errors","corporation_ids","corporations","member_count",...Object.values(organizations).map(row=>row.name)]);

export function IntelPublicProfileFields({profile}:{profile?:PublicProfile}) {
 return <div className="intel-profile-grid">{Object.entries(profile??{}).filter(([key,value])=>!hidden.has(key)&&value!==null).map(([key,value])=>{
  const organization=organizations[key as keyof typeof organizations];
  if(organization&&typeof value==="number"){
   const name=profile?.[organization.name];
   return <div key={key}><small>{organization.label}</small><strong><a href={`https://zkillboard.com/${organization.kind}/${value}/`} target="_blank" rel="noreferrer">{name||"Name unavailable"}</a></strong><small>ID {value}</small></div>;
  }
  return <div key={key}><small>{key.replace(/_/g," ")}</small><strong>{String(value)}</strong></div>;
 })}</div>;
}
