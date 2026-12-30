import {useState} from "react";
import {ArrowDown, ArrowUp, ArrowUpDown, Box, Search, Ship, Warehouse} from "lucide-react";

type Row = {type_id:number; name:string; quantity:number; group:string; size:string|null; volume:number|null; isk:number|null};
export type Report = {title:string; pilot:string; facility:string; synced:string|null;
  tabs:{label:string; available:boolean; rows:Row[]}[]};
type Column = Exclude<keyof Row,"type_id">;
const columns: [Column,string][] = [["name","Item"],["quantity","Quantity"],["group","Group"],["size","Size"],["volume","Volume (m³)"],["isk","Est. ISK"]];
const format = (n:number|null) => n == null ? "—" : n.toLocaleString("en-US",{maximumFractionDigits:3});
const money = (n:number|null) => n == null ? "—" : n.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});

function total(rows:Row[], key:"volume"|"isk", display:typeof format){
  const known = rows.filter(r=>r[key]!=null);
  return known.length ? display(known.reduce((n,r)=>n+r[key]!,0)) + (known.length<rows.length ? "*" : "") : "—";
}

export function InventoryView({report}:{report:Report}){
  const [index, setIndex] = useState(0);
  const [search, setSearch] = useState("");
  const [sort,setSort] = useState<Column>("group");
  const [asc,setAsc] = useState(true);
  const tab = report.tabs[index] ?? report.tabs[0];
  const filtered = tab.rows.filter(r=>[r.name,r.group,r.size].some(v=>v?.toLowerCase().includes(search.trim().toLowerCase())));
  filtered.sort((a,b)=>{
    const x=a[sort], y=b[sort];
    if(x==null || y==null) return Number(x==null)-Number(y==null);
    return (asc?1:-1)*(typeof x==="number" && typeof y==="number" ? x-y : String(x).localeCompare(String(y))) || a.name.localeCompare(b.name);
  });
  return <section className="si-card si-report">
    <header className="si-line">
      <div><div className="si-caption"><Warehouse size={15}/>{report.pilot} · {report.facility}</div>
        <h2>{report.title}</h2></div>
      <small>{report.synced ? "Asset sync · "+new Date(report.synced).toISOString().slice(0,16).replace("T"," ")+" UTC" : "No dated stock"}</small>
    </header>
    <nav className="si-tabs" aria-label="Inventory tabs">{report.tabs.map((t,i)=>
      <button key={i} aria-pressed={tab===t} onClick={()=>{setIndex(i);setSearch("");}}>
        {t.label==="Ships"?<Ship size={16}/>:<Box size={16}/>}{t.label}<span>{t.available?t.rows.length:"—"}</span>
      </button>)}</nav>
    {!tab.available ? <p className="si-note">This can is no longer available in the selected hangar.</p> : <>
      <div className="si-metrics">
        <div>Item types<strong>{format(filtered.length)}</strong></div>
        <div>Units<strong>{format(filtered.reduce((n,r)=>n+r.quantity,0))}</strong></div>
        <div>Volume (m³)<strong>{total(filtered,"volume",format)}</strong></div>
        <div>Estimated ISK<strong>{total(filtered,"isk",money)}</strong></div>
      </div>
      <div className="si-line si-filter">
        <label><Search size={16}/><input type="search" placeholder="Find item, group or size" aria-label="Search current tab" value={search} onChange={e=>setSearch(e.target.value)}/></label>
        <small>{search ? "Totals reflect your search" : "Matching stacks are combined by type"}</small>
      </div>
      {filtered.length ? <div className="si-scroll"><table aria-label={tab.label+" inventory"}>
        <thead><tr>{columns.map(([key,label])=>{
          const Icon=sort===key ? (asc?ArrowUp:ArrowDown) : ArrowUpDown;
          return <th key={key} aria-sort={sort===key?(asc?"ascending":"descending"):"none"}>
            <button onClick={()=>{setSort(key);setAsc(sort===key?!asc:!["quantity","volume","isk"].includes(key));}}>{label}<Icon size={13}/></button></th>;
        })}</tr></thead>
        <tbody>{filtered.map(r=><tr key={r.type_id}>
          <td>{r.name}<small className="si-compact">{[r.group,r.size,r.volume==null?null:format(r.volume)+" m³"].filter(Boolean).join(" · ")}</small></td><td>{format(r.quantity)}</td><td>{r.group}</td><td>{r.size??"—"}</td>
          <td>{format(r.volume)}</td><td>{money(r.isk)}</td>
        </tr>)}</tbody>
      </table></div> : <p className="si-note">{search?"No matching items.":"No shared items in this tab."}</p>}
      <footer>ESI average prices where available. A dash indicates missing data. An asterisk marks a partial total.</footer>
    </>}
  </section>;
}
