import {useEffect,useState} from "react";
import {Plus, X} from "lucide-react";
import {api} from "../../../lib/api";
import type {Material,Snapshot} from "../../manufacturing/buildPlanner";

type Named={id:number;name:string};
export type Manual={product:number;blueprint_id:number|null;seconds:number|null;output:number;inputs:{id:number;quantity:number}[]};
const lookup=(name:string,bp:boolean,signal?:AbortSignal)=>api<Named[]>("/ship-orders/types?blueprint="+bp+"&q="+encodeURIComponent(name.trim()),{signal});
export const problem=(e:unknown)=>e instanceof Error?e.message:"Unable to load recipe.";

function Lookup({blueprint=false,select}:{blueprint?:boolean;select:(row:Named)=>void}){
  const [query,setQuery]=useState("");
  const [rows,setRows]=useState<Named[]>();
  const [error,setError]=useState("");
  useEffect(()=>{
    setRows(undefined);setError("");
    if(query.trim().length<2)return;
    const ac=new AbortController();
    const timer=window.setTimeout(async()=>{
      try{const items=await lookup(query,blueprint,ac.signal);if(!ac.signal.aborted)setRows(items);}
      catch(e){if(!ac.signal.aborted)setError(problem(e));}
    },250);
    return ()=>{clearTimeout(timer);ac.abort();};
  },[query,blueprint]);
  return <div><label>{blueprint?"Find SDE blueprint (optional)":"Find SDE input"}
    <input type="search" autoComplete="off" value={query} maxLength={120} placeholder={blueprint?"Blueprint name":"Component or raw material name"}
      onChange={e=>{setQuery(e.target.value);setRows(undefined);}}/></label>
    {rows&&<div className="so-options">{rows.map(r=><button type="button" key={r.id} onClick={()=>{select(r);setQuery("");}}>{r.name}<Plus size={15}/></button>)}
      {!rows.length&&<p>No matching SDE type.</p>}</div>}{error&&<p role="alert">{error}</p>}</div>;
}

type Props={item:Material;data:Snapshot;cancel:()=>void;apply:(recipe:Manual|null)=>Promise<void>};
export function RecipeEditor({item,data,apply,cancel}:Props){
  const original=item.recipe;
  const [bp,setBp]=useState<Named|undefined>(original?.blueprint_id?{id:original.blueprint_id,name:original.blueprint}:undefined);
  const [output,setOutput]=useState(original?.output??1);
  const [seconds,setSeconds]=useState(original?.seconds??0);
  const [lines,setLines]=useState(()=>(original?.inputs??[]).map(line=>({...line,name:data.items.find(x=>x.id===line.id)!.name})));
  const [paste,setPaste]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  function add(rows:(Named&{quantity:number})[]){
    const next=[...lines];
    for(const row of rows){
      if(row.id===item.id){setError("The output cannot be its own input.");return;}
      const idx=next.findIndex(x=>x.id===row.id);
      if(idx<0)next.push(row);else next[idx]={...row,quantity:row.quantity+next[idx].quantity};
    }
    setLines(next);setError("");
  }
  async function run(task:()=>Promise<void>){
    setBusy(true);setError("");
    try{await task();}catch(e){setError(problem(e));}finally{setBusy(false);}
  }
  async function scan(){
    const names=paste.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
    if(!names.length||names.length>100)throw Error("Paste 1–100 lines at a time.");
    const parsed=names.map(line=>{
      const parts=line.split("\t");
      const prefix=line.match(/^([\d,]+)\s*[x×]\s+(.+)$/i);
      const name=(prefix?.[2]??parts[0]).trim();
      const quantity=Number((prefix?.[1]??parts[1]??"1").replace(/,/g,""));
      if(!Number.isSafeInteger(quantity)||quantity<=0||!name)throw Error("Check the quantity and name on "+line);
      return {name,quantity};
    });
    const exact=await api<Named[]>("/ship-orders/resolve",{method:"POST",body:JSON.stringify({names:parsed.map(r=>r.name)})});
    if(exact.some(x=>x.id===item.id))throw Error("The output cannot be its own input.");
    add(exact.map((x,i)=>({...x,quantity:parsed[i].quantity})));setPaste("");
  }
  const valid=lines.length>0&&lines.every(l=>Number.isInteger(l.quantity)&&l.quantity>0)&&Number.isInteger(output)&&output>0&&Number.isInteger(seconds)&&seconds>=0;
  return <fieldset disabled={busy} className="so-recipe">
    <div className="so-row"><h3>Recipe · {item.name}</h3><button onClick={cancel}>Cancel</button></div>
    <p>Use base quantities for one run, before ME. Overrides apply to this order only. Each input will be checked for a manufacturing recipe.</p>
    <div className="so-tools"><label>Output per run<input type="number" min={1} value={output||""} onChange={e=>setOutput(Number(e.target.value))}/></label>
      <label>Base seconds (optional)<input type="number" min={1} value={seconds||""} onChange={e=>setSeconds(Number(e.target.value))}/></label>
      {bp?<button onClick={()=>setBp(undefined)}>{bp.name}<X size={14}/></button>:<Lookup blueprint select={setBp}/>}</div>
    <Lookup select={row=>add([{...row,quantity:1}])}/>
    <details><summary>Paste a material list and scan the SDE</summary>
      <p>One exact name per line, optionally followed by a tab and quantity. Also accepts “200 x Tritanium”. Matching lines add to the quantities below.</p>
      <textarea rows={4} aria-label="Material list" value={paste} onChange={e=>setPaste(e.target.value)}/>
      <button disabled={!paste.trim()} onClick={()=>run(scan)}>Scan names</button>
    </details>
    {lines.map(l=><div className="so-row" key={l.id}><span>{l.name}</span><div className="so-tools">
      <input type="number" min={1} aria-label={l.name+" per run"} value={l.quantity||""} onChange={e=>setLines(lines.map(x=>l===x?{...l,quantity:Number(e.target.value)}:x))}/>
      <button aria-label={"Remove "+l.name} onClick={()=>setLines(lines.filter(x=>x!==l))}><X size={15}/></button></div></div>)}
    {error&&<p role="alert">{error}</p>}
    <div className="so-tools">
      <button disabled={!valid||!!paste.trim()} className="so-gold" onClick={()=>run(()=>apply({product:item.id,output,seconds:seconds||null,blueprint_id:bp?.id??null,
        inputs:lines.map(({id,quantity})=>({id,quantity}))}))}>Apply recipe</button>
      {original?.manual&&<button onClick={()=>run(()=>apply(null))}>Restore SDE recipe</button>}
    </div>
  </fieldset>;
}
