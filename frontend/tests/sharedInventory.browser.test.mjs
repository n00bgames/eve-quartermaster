// Run from frontend after npm run build. Serve only the local bundle and fictional responses.
import {createRequire} from "node:module";
import assert from "node:assert/strict";
import path from "node:path";
import {mkdir} from "node:fs/promises";
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || "playwright");
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE||undefined});
const page=await browser.newPage({viewport:{width:1500,height:1660}});
page.setDefaultTimeout(5000);
const errors=[];
page.on("pageerror",e=>errors.push(e.stack));
const output=process.env.SHARED_INVENTORY_CAPTURE;
if(output)await mkdir(output,{recursive:true});
const capture=async name=>{
  if(output)await page.locator(".si").screenshot({path:path.join(output,name+".png")});
};
const pilot={id:4,name:"Quill Vale"};
const labels=["Ammo","Rigs","Mods","Drones","Boosters","Reserves","Mining","Salvage","Fuel","Components","Spare parts"];
const cans=labels.map((label,i)=>({key:String(700000000001+i),name:"Station Container",label}));
const place={id:21,name:"Meridian Station · Logistics Wing",cans,counts:{25:14,26:8,27:6,30:1,31:2}};
const classes=["Frigate","Cruiser","Battleship","Titan","Shuttle"].map((name,i)=>({id:[25,26,27,30,31][i],name,subcaps_excluded:i>2}));
const group=["Advanced Artillery Ammo","Advanced Autocannon Ammo","Advanced Beam Laser Crystal"];
const ammo=["Quake L","Quake M","Quake S","Tremor L","Tremor M","Tremor S","Barrage L","Barrage M","Barrage S","Hail L","Hail M","Hail S","Aurora L","Aurora M","Aurora S"].map((name,i)=>{
  const quantity=[12500,64200,21500,8700,82400,3300,62500,125000,3200,100200,85200,9600,8,35,24][i];
  return {name,type_id:i+1,group:group[Math.floor(i/6)],quantity,size:["Large","Medium","Small"][i%3],volume:quantity*(i>=12?1:[.025,.0125,.005][i%3]),isk:quantity*(i>=12?195000:278.45+i*5)};
});
const hulls=["Atron","Caracal","Raven","Avatar","Amarr Shuttle"].map((name,i)=>({type_id:100+i,name,quantity:place.counts[classes[i].id],group:classes[i].name,size:null,volume:null,isk:null}));
function report(d){
  const tabs=d.cans.map(c=>({label:c.label,available:true,rows:c.label==="Ammo"?ammo:[]}));
  if(d.hulls)tabs.push({label:"Ships",available:true,rows:hulls.filter((_,i)=>!d.excluded.includes(classes[i].id))});
  return {title:d.title,facility:place.name,pilot:pilot.name,tabs,synced:"2026-12-30T14:50:00Z"};
}
let incoming=false,stored;
const base="http://eqm.test";
const prefix="/api/shared-inventory";
await page.route("**/*",async route=>{
  const req=route.request(), url=new URL(req.url()), p=url.pathname;
  if(url.origin!==base)return route.abort();
  if(!p.startsWith("/api/")){
    if(p==="/"||p.startsWith("/assets/"))return route.fulfill({path:path.join("dist",p==="/"?"index.html":p)});
    return route.abort();
  }
  const account=incoming?"Nova Reed":"Vale Logistics",id=incoming?42:16;
  const ok=json=>route.fulfill({json});
  if(p==="/api/auth/bootstrap")return ok({needs_admin:false});
  if(p==="/api/auth/me")return ok({id,display_name:account,role:"member",timezone:"UTC",email:"demo@example.invalid"});
  if(p==="/api/auth/permissions/effective")return ok({permissions:{assets:true,market:true},sections:[],utility_only:true});
  if(p==="/api/appearance/branding")return ok({});
  if(p.startsWith("/api/appearance/"))return ok({preferences:{}});
  if(p===prefix&&req.method()==="GET")return ok({id,account,can_share:true,pilots:incoming?[]:[pilot],shares:!stored?[]:[{id:7,title:stored.title,mine:!incoming,account:incoming?"Vale Logistics":"Nova Reed",...(!incoming?{draft:stored}:{})}]});
  if(p===prefix+"/pilots/4")return ok({facilities:[place],classes});
  if(p===prefix+"/pilots/4/names/21")return ok(Object.fromEntries(cans.map(c=>[c.key,c.label])));
  if(p===prefix+"/preview")return ok({recipient:"Nova Reed",recipient_id:42,report:report(req.postDataJSON())});
  if(p===prefix&&req.method()==="POST"||p===prefix+"/7"&&req.method()==="PUT"){
    stored=req.postDataJSON();return ok({id:7});
  }
  if(p===prefix+"/7"&&req.method()==="DELETE"){stored=undefined;return ok({revoked:true});}
  if(p===prefix+"/7"&&stored)return ok(report(stored));
  if(p==="/api/structure-timers/alerts")return ok({rows:[]});
  if(p==="/api/notifications")return ok({items:[],unread_count:0});
  return ok([]);
});
const click=name=>page.locator(".si").getByRole("button",{name,exact:true}).click();
try{
  await page.goto(base+"/#shared-inventory");
  await click("New share");
  await page.getByPlaceholder("Staging supplies").fill("Staging supplies");
  await page.getByPlaceholder("Fellow EQM user").fill("Nova Reed");
  await click("Load EVE names");
  await page.getByText("Spare parts",{exact:false}).first().waitFor();
  const checks=page.locator(".si-cans input[type=checkbox]");
  for(let i=0;i<10;i++)await checks.nth(i).check();
  assert(await checks.nth(10).isDisabled());
  for(let i=5;i<10;i++)await checks.nth(i).uncheck();
  await page.getByLabel("Share ships in this hangar").check();
  await click("Exclude capitals & shuttles");
  await page.getByText("28 hulls included").waitFor();
  await capture("configure");
  await click("Preview share");
  await page.locator(".si-tabs button").last().click();
  assert.equal(await page.locator(".si tbody tr").count(),3);
  await capture("ships");
  await click("Confirm share");
  await click("Edit");
  assert.equal(await page.locator(".si-cans input:checked").count(),5);
  await click("Preview share");
  await click("Save changes");
  await page.locator(".si-report").waitFor();
  assert.equal(stored.recipient_id,42);
  assert.deepEqual(stored.excluded,[30,31]);
  incoming=true;
  await page.reload();
  await page.locator(".si tbody tr").first().waitFor();
  assert.equal(await page.getByText("Revoke access").count(),0);
  await capture("inventory");
  await page.getByLabel("Search current tab").fill("Tremor");
  assert.equal(await page.locator(".si tbody tr").count(),3);
  await click("Quantity");
  assert.equal(await page.locator(".si tbody tr td").first().innerText(),"Tremor M");
  await page.getByLabel("Search current tab").fill("");
  await click("Group");
  await page.setViewportSize({width:390,height:860});
  assert(await page.locator(".si").evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  assert(await page.locator(".si-compact").first().isVisible());
  await page.getByLabel("Search current tab").fill("Artillery");
  await page.setViewportSize({width:390,height:1700});
  await page.evaluate(()=>window.scrollTo(0,0));
  await capture("mobile");
  incoming=false;
  await page.reload();
  page.once("dialog",d=>d.accept());
  await click("Revoke access");
  await page.getByText("No inventories shared yet").waitFor();
  assert.equal(stored,undefined);
  assert.deepEqual(errors,[]);
  console.log("Shared Inventory desktop and mobile checks passed");
}catch(e){console.error(errors,(await page.locator("body").innerText()).slice(-900));throw e;}
finally{await browser.close();}
