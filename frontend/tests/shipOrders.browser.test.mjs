// Run from frontend after npm run build with a local EQM test image and Playwright.
import {createRequire} from "node:module";
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {createInterface} from "node:readline";
import {mkdir} from "node:fs/promises";
import path from "node:path";
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||"playwright");
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE||undefined});
const bridge=spawn("docker",["run","--rm","-i","--network","none","--mount",
  "type=bind,source="+path.resolve("../backend")+",target=/app,readonly",
  process.env.EQM_TEST_IMAGE||"eqm-release-test:2.7.12","python","-m","tests.ship_orders_preview"],{stdio:["pipe","pipe","inherit"],windowsHide:true});
const stream=createInterface({input:bridge.stdout})[Symbol.asyncIterator]();
const page=await browser.newPage({viewport:{width:1512,height:1810}});
page.setDefaultTimeout(15000);
const errors=[];
page.on("pageerror",e=>errors.push(e.message));
const output=process.env.SHIP_ORDER_CAPTURE;
const base="http://eqm.test";
const prefix="/api/ship-orders";
const capture=async (name,selector=".so")=>{
  if(!output)return;
  await mkdir(output,{recursive:true});
  await page.mouse.move(2,2);
  await page.waitForTimeout(300);
  await page.locator(selector).screenshot({path:path.join(output,name+".png")});
};
async function send(url,method="GET",body){
  bridge.stdin.write(JSON.stringify({path:url,method,body})+"\n");
  const row=await stream.next();
  assert(!row.done,"Test bridge closed");
  return JSON.parse(row.value);
}
await page.route("**/*",async route=>{
  const req=route.request(),u=new URL(req.url()),p=u.pathname;
  if(u.origin!==base)return route.abort();
  if(!p.startsWith("/api/")){
    if(p==="/"||p.startsWith("/assets/"))return route.fulfill({path:path.join("dist",p==="/"?"index.html":p)});
    return route.abort();
  }
  if(p.startsWith(prefix))return route.fulfill(await send(p+u.search,req.method(),req.postDataJSON()));
  const ok=json=>route.fulfill({json});
  if(p==="/api/auth/bootstrap")return ok({needs_admin:false});
  if(p==="/api/auth/me")return ok({id:7,display_name:"Orion Foundry",role:"member",timezone:"UTC",email:"demo@example.invalid"});
  if(p==="/api/auth/permissions/effective")return ok({permissions:{industry:true,manufacturing:true,assets:true,market:true},sections:[]});
  if(p==="/api/appearance/branding")return ok({});
  if(p.startsWith("/api/appearance/"))return ok({preferences:{}});
  if(p==="/api/structure-timers/alerts")return ok({rows:[]});
  if(p==="/api/notifications")return ok({items:[],unread_count:0});
  if(p==="/api/quartermaster/blueprints")return ok([{id:31,blueprint_type_id:7002,is_copy:true,
    runs_remaining:12,owner_name:"Orion Foundry",blueprint_type_name:"Fleet Armor Plate Blueprint",
    material_efficiency:8,time_efficiency:14}]);
  if(p==="/api/health"||p==="/api/quartermaster/summary")return ok({});
  return ok([]);
});
const click=name=>page.locator(".so").getByRole("button",{name,exact:true}).first().click();
try{
  await page.goto(base+"/#ship-orders");
  await click("Create public order link");
  const link=await page.getByLabel("Public order link").inputValue(), token=link.split("/").pop();
  await send(prefix+"/public/request","POST",{token,requester:"Vega Marsh",product_id:7010,quantity:1,notes:"Collect at the coalition staging hub."});
  await page.goto(link);
  await page.getByPlaceholder("Find a ship or class").fill("Raven");
  await page.locator(".so-options button").first().click();
  await page.getByLabel("Quantity").fill("3");
  await page.getByLabel("Pilot name").fill("Quill Vale");
  await page.getByLabel("Preferred contact").fill("EVE mail");
  await page.getByLabel("Order notes").fill("Three empty hulls for the next staging run.");
  await capture("request",".so-public .so-box");
  await page.setViewportSize({width:390,height:1050});
  assert(await page.locator(".so").evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await capture("mobile",".so-public .so-box");
  await click("Submit ship request");
  await page.getByText("Request received").waitFor();
  await page.setViewportSize({width:1512,height:1810});
  await send(prefix+"/public/request","POST",{token,requester:"Rin Alder",product_id:7011,quantity:6});
  await page.goto(base+"/#ship-orders");
  await page.reload();
  await click("Move Raven to top");
  await page.locator(".so-order").first().getByText("3 × Raven").waitFor();
  await page.getByLabel("Tempest status").selectOption("building");
  await page.locator(".so-order button:enabled").first().waitFor();
  await capture("queue");
  await click("Plan build");
  const select=page.getByLabel("Hull, component or material");
  await page.getByLabel("Blueprint ME").selectOption("8");
  await page.getByLabel("Blueprint TE").selectOption("16");
  await click("Reactor Housing + recipe");
  await page.getByLabel("Find SDE blueprint").fill("Reactor Housing");
  await click("Reactor Housing Blueprint");
  await page.getByLabel("Base seconds").fill("600");
  await page.getByText("Paste a material list and scan the SDE").click();
  await page.getByLabel("Material list").fill("15 x Pyerite\nArmor Frame\t2");
  await click("Scan names");
  await page.getByLabel("Armor Frame per run").waitFor();
  await capture("recipe",".so-recipe");
  await click("Apply recipe");
  await page.getByText(/Chain recalculated/).waitFor();
  await select.selectOption("7001");
  await page.getByLabel("From Industry").selectOption("31");
  await page.getByText(/BPC runs needed/).waitFor();
  await click("Add BPC");
  await page.getByLabel("BPC 2 runs").fill("18");
  await page.locator(".so-copy").last().locator("select").first().selectOption("10");
  await page.locator(".so-copy").last().locator("select").last().selectOption("18");
  await click("Build order");
  await page.getByText(/Fleet Armor Plate Blueprint ·/).last().click();
  await click("Save plan");
  await page.getByText("Plan saved for this order.").waitFor();
  await capture("chain");
  await click("Queue");
  await click("Plan build");
  await page.getByText("1 manual",{exact:false}).waitFor();
  await page.getByLabel("Hull, component or material").selectOption("7001");
  assert.equal(await page.getByLabel("BPC 2 runs").inputValue(),"18");
  await click("Multibuy");
  assert.match(await page.getByLabel("EVE multibuy").inputValue(),/Tritanium/);
  assert.deepEqual(errors,[]);
  console.log("Public request, queue, SDE lookup, custom recipes, BPCs, save/reopen and multibuy passed");
}catch(e){console.error(errors,(await page.locator("body").innerText()).slice(-1450));throw e;}
finally{bridge.stdin.end();await browser.close();}
