// Run after npm run build. Optional WRAP_CAPTURE saves synthetic UI previews.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdir,readFile} from "node:fs/promises";
import {createRequire} from "node:module";
import path from "node:path";
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE||"playwright");
const report=JSON.parse(execFileSync("docker",["run","--rm","--network","none","--mount",
  "type=bind,source="+path.resolve("../backend")+",target=/app,readonly",
  process.env.EQM_TEST_IMAGE||"eqm-release-test:2.7.12","python","-m","tests.test_yearly_wrap"],{encoding:"utf8",windowsHide:true}));
const browser=await chromium.launch({headless:true,executablePath:process.env.BROWSER_EXECUTABLE||undefined});
const page=await browser.newPage({viewport:{width:1512,height:1350}});
page.setDefaultTimeout(7000);
const errors=[];
page.on("pageerror",e=>errors.push(e.stack));
const base="https://eqm.test";
// Keep the real system clipboard untouched, even during local test runs.
await page.addInitScript(()=>{
  Object.defineProperty(navigator,"clipboard",{value:{
    write:async ([item])=>{window.lastImage=await item.getType("image/png");}
  }});
});
let fail=false, calls=0;
await page.route("**/*",async route=>{
  const u=new URL(route.request().url()), p=u.pathname;
  if(u.origin!==base)return route.abort();
  if(!p.startsWith("/api/")){
    if(p==="/"||p.startsWith("/assets/"))return route.fulfill({path:path.join("dist",p==="/"?"index.html":p)});
    return route.abort();
  }
  const ok=json=>route.fulfill({json});
  if(p==="/api/analytics/yearly-wrap"){
    calls++;
    if(fail)return route.fulfill({status:503,json:{detail:"Unavailable"}});
    const year=Number(u.searchParams.get("year"));
    const empty=s=>({...s,sections:{},months:[],highlights:{}});
    return ok(year===report.year?report:{...report,year,account:empty(report.account),pilots:report.pilots.map(empty)});
  }
  if(p.startsWith("/api/analytics/"))return route.fulfill({status:503,json:{detail:"Preview"}});
  if(p==="/api/hypernet/analytics/preferences")return ok({characters:[]});
  if(p==="/api/auth/bootstrap")return ok({needs_admin:false});
  if(p==="/api/auth/me")return ok({id:7,display_name:"Orion Foundry",role:"member",timezone:"UTC",email:"demo@example.invalid"});
  if(p==="/api/auth/permissions/effective")return ok({permissions:{analytics:true},sections:[]});
  if(p==="/api/appearance/branding")return ok({});
  if(p.startsWith("/api/appearance/"))return ok({preferences:{}});
  if(p==="/api/structure-timers/alerts")return ok({rows:[]});
  if(p==="/api/notifications")return ok({items:[],unread_count:0});
  if(p==="/api/quartermaster/missing-blueprints")return ok({total_missing:0,owned_bpos:0,categories:[]});
  if(p==="/api/health"||p==="/api/quartermaster/summary")return ok({});
  return ok([]);
});
const wrap=page.locator(".yw");
const click=name=>wrap.getByRole("button",{name,exact:true}).click();
const capture=async name=>{
  await page.mouse.move(1,1);
  await wrap.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
  await page.waitForTimeout(250);
  assert(await wrap.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.getBoundingClientRect().right<=innerWidth+1),"Wrap overflows");
  if(!process.env.WRAP_CAPTURE)return;
  await mkdir(process.env.WRAP_CAPTURE,{recursive:true});
  await wrap.screenshot({path:path.join(process.env.WRAP_CAPTURE,name+".png")});
};
try {
  await page.goto(base+"/");
  await page.getByRole("button",{name:"Analytics",exact:true}).click();
  const header=page.locator('summary[aria-label="Yearly Wrap"]');
  await header.waitFor();
  assert.equal(calls,0);
  await header.click();
  await wrap.getByText("ISK efficiency").waitFor();
  await capture("yearly-account");
  await click("Share image");
  const canvas=wrap.locator("canvas");
  const preview=()=>canvas.getAttribute("aria-label");
  const check=label=>wrap.getByRole("checkbox",{name:label,exact:true});
  const save=async name=>{
    const [file]=await Promise.all([page.waitForEvent("download"),click("Download PNG")]);
    assert.equal(file.suggestedFilename(),`EQM-Yearly-Wrap-${report.year}.png`);
    const bytes=await readFile(await file.path());
    assert.equal(bytes.readUInt32BE(16),1200);
    const shown=await canvas.evaluate(el=>el.toDataURL().split(",")[1]);
    assert(bytes.equals(Buffer.from(shown,"base64")),"Download differs from the preview");
    if(process.env.WRAP_CAPTURE&&name)await file.saveAs(path.join(process.env.WRAP_CAPTURE,name+".png"));
    return bytes;
  };
  assert.match(await preview(),/Account.*Ship kills Ships 122.*Ship losses Ships 29/);
  assert.doesNotMatch(await preview(),/Cobalt|Wallet|Mining/);
  await capture("wrap-editor");
  await check("Mining · Recovered").check();
  await check("Industry · Jobs started").check();
  assert.match(await preview(),/Mining Recovered 750K m³.*Industry Jobs started 3/);
  await save("wrap-discord");
  await click("Copy image");
  await wrap.getByText(/Image copied/).waitFor();
  assert.equal(await page.evaluate(()=>window.lastImage.type),"image/png");
  await click("Clear");
  assert.equal(await canvas.count(),0);
  assert(await wrap.getByRole("button",{name:"Download PNG"}).isDisabled());
  const search=wrap.getByLabel("Find a stat");
  await search.fill("Net flow");
  await check("Wallet · Net flow").check();
  await search.fill("");
  assert.match(await preview(),/Wallet Net flow 5.94B ISK/);
  assert.doesNotMatch(await preview(),/kills|losses|Ship combat/);
  const wallet=await save();
  await check("Mining · Recovered").check();
  assert.match(await preview(),/Mining Recovered/);
  await check("Mining · Recovered").uncheck();
  assert(wallet.equals(await save()),"Unchecked mining stat changed wallet-only image");
  await click("Reset");
  const unchecked=wrap.locator(".yws-list input:not(:checked)");
  for(let i=0;i<7;i++)await unchecked.first().check();
  await click("Previous");
  await click("Next");
  assert(await wrap.getByRole("button",{name:"Next"}).isDisabled());
  await click("Reset");
  assert.equal(calls,1);
  await click("Overview");
  const normal=await wrap.locator(".yw-score").innerText();
  await click("Destroyed only");
  assert.notEqual(await wrap.locator(".yw-score").innerText(),normal);
  await click("Ships");
  await wrap.locator(".yw-chart button").first().click();
  assert.match(await wrap.innerText(),/Jan · Kills 3 · Losses 1/);
  await click("Pilots");
  await capture("yearly-pilots");
  await click("Cobalt Finch ↗");
  assert.equal(await wrap.getByLabel("Wrap pilot").inputValue(),"1002");
  assert.equal(calls,1);
  await click("All stats");
  await wrap.getByText("Market purchases").waitFor();
  await click("Overview");
  await page.setViewportSize({width:390,height:850});
  assert(await wrap.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
  // Leave room for the app's sticky navigation above a full-panel capture.
  await page.setViewportSize({width:390,height:1580});
  await capture("yearly-pilot-mobile");
  await click("Share image");
  const name=check("Include pilot name");
  assert.doesNotMatch(await preview(),/Cobalt/);
  const anonymous=await save();
  await name.check();
  assert.match(await preview(),/Cobalt Finch/);
  assert(!anonymous.equals(await save()));
  await name.uncheck();
  assert(anonymous.equals(await save()),"Name toggle did not restore the anonymous image");
  await name.check();
  await capture("wrap-editor-mobile");
  await wrap.getByLabel("Wrap pilot").selectOption("1001");
  assert(!await name.isChecked());
  assert.doesNotMatch(await preview(),/Cobalt|Aster/);
  await wrap.getByLabel("Wrap pilot").selectOption("1002");
  await click("Overview");
  const year=wrap.getByLabel("EVE year");
  await year.selectOption(String(report.year-1));
  await wrap.getByText(/No records available for Cobalt/).waitFor();
  fail=true;
  await click("Refresh wrap");
  await wrap.getByRole("alert").waitFor();
  fail=false;
  await click("Retry");
  await wrap.getByText(/No records available/).waitFor();
  await year.selectOption(String(report.year));
  await wrap.getByText("ISK efficiency").waitFor();
  assert.deepEqual(errors,[]);
  console.log("Yearly Wrap desktop and mobile tests passed");
} catch(e) {
  console.error(errors, (await page.locator("body").innerText()).slice(0,800));
  throw e;
} finally { await browser.close(); }
