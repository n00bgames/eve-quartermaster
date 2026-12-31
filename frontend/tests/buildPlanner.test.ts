import test from "node:test";
import assert from "node:assert/strict";
import { calculate, initialSettings, manifest, required, volume } from "../src/features/manufacturing/buildPlanner.ts";
import {orderPreview,cents,money,materialGroups,priceDifference,pricing,reconcilePurchases} from "../src/features/industry/shipOrders/invoice.ts";

test("charge variance uses market as denominator, exact cents and no invented quotes",()=>{
  assert.equal(priceDifference(420n,415n),"1.20% overcharge");
  assert.equal(priceDifference(400n,415n),"3.61% discount");
  assert.equal(priceDifference(0n,415n),"100.00% discount");
  assert.equal(priceDifference(415n,415n),"0.00% · At market");
  assert.equal(priceDifference(1n,0n),null);
  assert.equal(priceDifference(1n,null),null);
  assert.equal(priceDifference(null,10n),null);
  assert.equal(priceDifference(99999999999999999n,100000000000000000n),"<0.01% discount");
  assert.equal(pricing({price:"4.15",source:"Jita 4-4 · sell"}).market,"4.15");
  assert.equal(pricing({price:"4.15",source:"Jita 4-4 · sell"}).price,"");
  assert.equal(pricing({price:"4.15",source:""}).price,"4.15");
});
import {splitHulls,hullBuilds,editHull} from "../src/features/industry/shipOrders/hullBuilds.ts";

function item(id: number, quantity = 0, output = 1) {
  return { id, name: "Material " + id, volume: 0.5, recipe: quantity ?
    { blueprint: "Blueprint " + id, output, inputs: [{ id: id + 1, quantity }] } : null };
}
const root = item(1, 12);
root.recipe!.inputs.push({ id: 3, quantity: 2 });
const snapshot = {
  root: 1, items: [root, item(2, 1), item(3, 9, 3), item(4)], allowed: true,
  sources: ["station", "hangar", "can", "remote"].map(key => ({
    key, label: key, location: key, station: key === "remote" ? key : "station",
  })),
  stock: [{ keys: ["station", "hangar", "can"], items: { 2: 4 } }, { keys: ["remote"], items: { 2: 2 } }],
};

test("local first, overlapping paths, shared batched demand and surplus", () => {
  const result = calculate(snapshot, { ...initialSettings, destination: "station", selected: ["remote", "can", "hangar", "station"] });
  assert.deepEqual(result.pickups.map(p => [p.source.key, p.lines[0].quantity]), [["can", 4], ["remote", 2]]);
  assert.deepEqual(result.jobs.map(j => [j.item.id, j.runs]), [[3, 3], [2, 5], [1, 1]]);
  assert.equal(result.rows.find(r => r.item.id === 3)?.left, 2);
  assert.equal(manifest(result.buy), "Material 4\t27");
  assert.equal(volume(result.buy), 13.5);
});

test("exclude a branch, buy only the outstanding amount", () => {
  const result = calculate(snapshot, { ...initialSettings, selected: ["station"], modes: { 3: "exclude", 2: "buy" } });
  assert.equal(result.jobs.length, 1);
  assert.equal(manifest(result.buy), "Material 2\t7");
  assert.equal(result.rows.length, 2);
});

test("independent copies, shared stock consumed once, extras billed once",()=>{
  const plan=splitHulls({...initialSettings,rootTE:0,componentTE:0,times:{},copies:{1:[{runs:1,me:10,te:8}]},
    selected:["station","can"],manual:[],other_builds:[]},2);
  const next=editHull(plan,1,{...plan,rootME:0,copies:{},modes:{2:"buy",3:"exclude"}});
  const builds=hullBuilds(snapshot,next,2);
  assert.equal(builds[0].result!.rows[0].used,4);
  assert.equal(builds[1].result!.rows[0].purchase,12);
  assert.deepEqual(builds[1].settings.copies,{});
  assert.equal(snapshot.stock[0].items[2],4);
  const chains=builds.map(b=>b.result!);
  const charges=[{label:"Labor",amount:"0.11"}];
  const prices={2:{price:"1.00",source:""},4:{price:"0.10",source:""}};
  const invoice=orderPreview(chains,{prices,charges});
  const shared={lines:[{name:"Material 2"}],actual:{receipts:[{}],lines:[{index:0,bought:14}]}};
  const update=reconcilePurchases(invoice.lines,shared);
  assert.equal(update.conflict,"");
  assert.equal(update.overlaps,1);
  assert.equal(update.lines.find(l=>l.item.id===2).on_hand,2);
  assert.equal(invoice.lines.find(l=>l.item.id===2).on_hand,4);
  assert.match(reconcilePurchases(invoice.lines.filter(l=>l.item.id!==2),shared).conflict,/14 units of Material 2/);
  shared.actual.lines[0].bought=17;
  assert.match(reconcilePurchases(invoice.lines,shared).conflict,/17 units of Material 2/);
  assert.deepEqual(invoice.hullTotals,["670","1200"]);
  assert.equal(invoice.total,1881n);
  const groups=materialGroups(invoice.lines);
  assert.deepEqual(groups.map(g=>[g.label,g.subtotal]),[["On hand",400n],["To buy",1470n]]);
  assert.deepEqual(groups[1].rows.map(r=>r.quantity),[12,27]);
  assert.equal(materialGroups([{quantity:4,unit:"100"}])[0].label,"Materials & components");
  assert.equal(materialGroups([{quantity:4,on_hand:4,unit:0n}])[0].subtotal,0n);
  assert.equal(materialGroups([{quantity:4,on_hand:2,unit:null}])[1].subtotal,null);
  assert.equal(invoice.builds[0].total,"270");
  assert.equal(invoice.builds[1].total,"210");
  assert.equal(orderPreview(chains,{prices:{},charges}).ready,false);
  assert.equal(orderPreview(chains,{prices,charges:[{label:"",amount:"3"}]}).ready,false);
  assert.equal(money(cents("999999999999999.99")!),"999,999,999,999,999.99");
});

test("job rounding, minimum per run, overrides and five-source limit", () => {
  assert.equal(required(9, 10, 10, false), 81);
  assert.equal(required(9, 10, 10, true), 90);
  assert.equal(required(1, 100, 10, false), 100);
  assert.equal(calculate(snapshot, { ...initialSettings, efficiencies: { 3: 10 } }).buy[0].quantity, 41);
  assert.throws(() => calculate(snapshot, { ...initialSettings, selected: Array(6).fill("can") }), /five/);
  assert.throws(() => calculate(snapshot, { ...initialSettings, runs: 1.5 }), /range/);
});

test("different BPCs round by job, use TE for time only and expose insufficient runs", () => {
  const data={...snapshot,items:snapshot.items.map(i=>i.recipe?{...i,recipe:{...i.recipe,seconds:100}}:i)};
  const copies=[{runs:3,me:10,te:20},{runs:4,me:5,te:10}];
  const result=calculate(data,{...initialSettings,runs:10,copies:{1:copies}});
  const hull=result.jobs.find(j=>j.item.id===1)!;
  assert.equal(hull.duration,900);
  assert.deepEqual(hull.lots.map(l=>[l.runs,l.missing]),[[3,false],[4,false],[3,true]]);
  assert.equal(hull.inputs[0].quantity,33+46+36);
  const faster=calculate(data,{...initialSettings,runs:10,copies:{1:copies.map(c=>({...c,te:20}))}});
  assert.deepEqual(faster.buy,result.buy);
  assert.equal(faster.jobs.find(j=>j.item.id===1)?.duration,860);
  const component=calculate(data,{...initialSettings,copies:{3:[{runs:1,me:10,te:20},{runs:5,me:10,te:10}]}});
  assert.equal(component.jobs[0].runs,5);
  assert.equal(component.jobs[0].duration,440);
  assert.equal(component.buy[0].quantity,42);
  assert.throws(()=>calculate(data,{...initialSettings,copies:{1:[{runs:0,me:10,te:10}]}}),/remaining/);
  assert.throws(()=>calculate({...data,items:data.items.map(i=>i.id===1?{...i,recipe:null}:i)},initialSettings),/missing/);
});
