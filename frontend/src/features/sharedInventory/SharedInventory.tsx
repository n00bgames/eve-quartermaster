import {useEffect, useState} from "react";
import {LockKeyhole, Plus, RefreshCw, UsersRound} from "lucide-react";
import {api} from "../../lib/api";
import {Editor, failure, root, type Draft} from "./Editor";
import {InventoryView, type Report} from "./InventoryView";
import "./shared.css";

type Share = {id:number;title:string;mine:boolean;account:string;draft?:Draft};
type Context = {shares:Share[];pilots:{name:string;id:number}[];can_share:boolean;account:string;id:number};

export function SharedInventory(){
  const [context,setContext] = useState<Context>();
  const [chosen,choose] = useState(0);
  const [editing,edit] = useState<Share|"new">();
  const [report,setReport] = useState<Report>();
  const [error,setError] = useState("");
  const [revision,reload] = useState(0);
  const [busy,setBusy] = useState(false);
  const selected = context?.shares.find(s=>s.id===chosen);
  function refresh(){reload(n=>n+1);}
  useEffect(()=>{
    if(editing)return;
    const ac = new AbortController();
    api<Context>(root,{signal:ac.signal}).then(data=>{
      if(ac.signal.aborted)return;
      setContext(data);
      choose(old=>data.shares.find(s=>s.id===old)?.id??data.shares.find(s=>!s.mine)?.id??data.shares[0]?.id??0);
    }).catch(e=>{if(!ac.signal.aborted){setContext(undefined);setReport(undefined);setError(failure(e));}});
    const timer = window.setInterval(()=>{if(!document.hidden)refresh();},60000);
    window.addEventListener("focus",refresh);
    return ()=>{ac.abort();window.clearInterval(timer);window.removeEventListener("focus",refresh);};
  },[revision,editing]);
  useEffect(()=>{
    if(!chosen||editing){setReport(undefined);return;}
    const ac = new AbortController();
    setError("");
    api<Report>(root+"/"+chosen,{signal:ac.signal}).then(r=>{
      if(!ac.signal.aborted)setReport(r);
    }).catch(e=>{if(!ac.signal.aborted){setReport(undefined);setError(failure(e));}});
    return ()=>ac.abort();
  },[chosen,revision,editing]);
  async function revoke(s:Share){
    if(!window.confirm("Stop sharing “"+s.title+"” with "+s.account+"?"))return;
    setBusy(true);
    try{
      await api(root+"/"+s.id,{method:"DELETE"});
      setContext(c=>c&&({...c,shares:c.shares.filter(item=>item.id!==s.id)}));
      choose(0);setReport(undefined);setError("");refresh();
    }catch(e){setError(failure(e));}finally{setBusy(false);}
  }
  return <div className="si">
    <header className="si-card si-line">
      <div><div className="si-caption"><UsersRound size={16}/>Shared Inventory</div>
        {context&&<h3>{context.account} · EQM #{context.id}</h3>}</div>
      {!editing&&<div className="si-actions"><button onClick={()=>{setError("");refresh();}}><RefreshCw size={15}/>Refresh</button>
        {context?.can_share&&<button className="si-primary" onClick={()=>edit("new")}><Plus size={17}/>New share</button>}</div>}
    </header>
    {context&&editing?<Editor pilots={context.pilots} id={editing==="new"?undefined:editing.id}
      initial={editing==="new"?undefined:editing.draft} cancel={()=>edit(undefined)}
      saved={id=>{setReport(undefined);choose(id);edit(undefined);}}/>:<>
      {error&&<p role="alert">{error}</p>}
      {!context&&!error&&<p>Loading inventory…</p>}
      {context&&(!context.shares.length?<div className="si-card si-empty">
        <LockKeyhole size={28}/><h2>No inventories shared yet</h2>
        <p>Give a fellow EQM user read-only access to up to ten cans and selected ship classes at one facility.</p>
        <p>To receive an inventory, give the owner your EQM display name and account number above.</p>
      </div>:<>
        <section className="si-card si-line">
          <label>Inventory<select aria-label="Inventory" value={chosen} onChange={e=>{setReport(undefined);choose(Number(e.target.value));}}>
            {[false,true].map(mine=>{
              const group=context.shares.filter(s=>s.mine===mine);
              return group.length>0&&<optgroup label={mine?"Shared by me":"Shared with me"} key={String(mine)}>
                {group.map(s=><option key={s.id} value={s.id}>{s.title} · {mine?"to":"from"} {s.account}</option>)}</optgroup>;
            })}
          </select></label>
          <div className="si-actions"><small><LockKeyhole size={14}/>Read only · {selected?.mine?"Shared with ":"From "}{selected?.account}</small>
            {selected?.mine&&<>{context.can_share&&<button disabled={busy} onClick={()=>edit(selected)}>Edit</button>}
              <button className="si-danger" disabled={busy} onClick={()=>void revoke(selected)}>Revoke access</button></>}
          </div>
        </section>
        {selected&&report?<InventoryView key={chosen} report={report}/>:!error&&<p>Loading stock…</p>}
      </>)}
    </>}
  </div>;
}
