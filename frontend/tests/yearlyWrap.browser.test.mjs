// Run after npm run build. Optional WRAP_CAPTURE saves synthetic UI previews.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdir} from "node:fs/promises";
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
const base="http://eqm.test";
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
