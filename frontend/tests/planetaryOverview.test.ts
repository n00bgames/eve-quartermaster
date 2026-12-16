import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import { summarizeColony, netFlows, valueFlows, groupOverview, inputRunway } from "../src/features/industry/planetaryOverviewModel.ts";
import { buildChainCatalog, upstream, downstream, planetProducts, chainLayout } from "../src/features/industry/piChainModel.ts";
import { surveyCsv } from "../src/features/industry/piResourceTypes.ts";
import type { PlanetaryIndustryPayload, PlanetaryPin } from "../src/types/planetaryIndustry.ts";

const fixture = () => JSON.parse(fs.readFileSync(new URL("./fixtures/planetary-shortage-input.v1.json",import.meta.url),"utf8")) as PlanetaryIndustryPayload;

test("colony inputs and output aggregate full recipe cycles and preserve deficits", () => {
  const data=fixture(), row=summarizeColony(data.colonies[0],data.as_of);
  assert.equal(row.flows.find(f=>f.typeId===2870)?.supply,1);
  const coolant=row.flows.find(f=>f.typeId===9832)!;
  assert.equal(coolant.demand,20);
  assert.equal(row.production.find(p=>p.output.type_id===2870)?.running,0);
  assert.equal(inputRunway({...coolant,stock:100,supply:0}),5);
  assert.equal(inputRunway({...coolant,supply:coolant.demand}),null);
});

test("network value nets interplanet consumption and missing prices stay unknown", () => {
  const data=fixture(), base=summarizeColony(data.colonies[0],data.as_of);
  const a={...base,flows:[{typeId:1,name:"Intermediate",supply:100,demand:0,stock:10}]};
  const b={...base,flows:[{typeId:1,name:"Intermediate",supply:0,demand:100,stock:5},{typeId:2,name:"Finished",supply:5,demand:0,stock:2}]};
  const merged=netFlows([a,b]);
  const prices={prices:{"2":1000},fetched_at:null,expires_at:null,status:"fresh" as const,busy:false,basis:"test"};
  assert.equal(valueFlows(merged,prices,"monthly").value,5*24*30*1000);
  assert.equal(valueFlows(merged,prices,"stock").value,null);
  assert.equal(valueFlows(merged,null,"monthly").value,null);
  assert.equal(valueFlows(merged,prices,"stock").pricedSubtotal,2000);
});

test("expired and incomplete ECUs do not invent current extraction", () => {
  const data=fixture(), colony=data.colonies[0];
  const ecu={...colony.pins[0],is_factory:false,is_extractor:true,schematic:null,expiry_time:"2026-01-01",projected_status:"expired",extractor:{product_type_id:2073,product_name:"Microorganisms",cycle_count:24,cycle_time:3600,projected_daily_output:240000,head_count:10}} as PlanetaryPin;
  colony.pins=[ecu];
  assert.equal(summarizeColony(colony,data.as_of).flows.find(f=>f.typeId===2073)?.supply,0);
  ecu.projected_status="active";ecu.expiry_time=null;
  assert.equal(summarizeColony(colony,data.as_of).extractors[0].hourly,null);
});

test("storage fill only counts capacity-bearing pins, not factory buffers", () => {
  const data=fixture(),colony=data.colonies[0];
  colony.pins[0].stored_volume=9000;
  colony.pins[0].capacity_m3=null;
  colony.pins.push({...colony.pins[0],pin_id:200,is_factory:false,capacity_m3:10000,stored_volume:2500});
  const row=summarizeColony(colony,data.as_of);
  assert.equal(row.storagePercent,25);assert.equal(row.stored,2500);assert.equal(row.capacity,10000);
});

test("duplicate account names do not merge accounts and filtered input stays filtered", () => {
  const data=fixture(),a=data.colonies[0],b={...a,id:2,character_id:8,character_name:"Second pilot"};
  data.characters=[{id:a.character_id,name:a.character_name,account_id:1,account_name:"Same name"},{id:8,name:b.character_name,account_id:2,account_name:"Same name"}];
  assert.equal(groupOverview(data,[a,b]).length,2);
  assert.equal(groupOverview(data,[b])[0].characters.length,1);
  assert.equal(groupOverview(data,[b])[0].characters[0].id,8);
});

test("SDE chain traversals deduplicate shared nodes, include downstream and match planet sources", () => {
  const items=buildChainCatalog(fixture().schematics!);
  assert.equal(items.get(2073)?.tier,0);assert.equal(items.get(2393)?.tier,1);
  assert.equal(items.get(9832)?.tier,2);assert.equal(items.get(2870)?.tier,3);
  const chain=upstream(items,2870),graph=chainLayout(items,chain);
  assert.equal(graph.nodes.length,chain.size);
  assert.equal(new Set(graph.nodes.map(n=>n.item.id)).size,graph.nodes.length);
  assert.ok(downstream(items,2073).has(2870));
  assert.ok(planetProducts(items,"Storm").has(9832));
  assert.ok(!planetProducts(items,"Lava").has(9832));
  assert.ok(graph.edges.every(edge=>graph.nodes.find(n=>n.item.id===edge.from)!.x < graph.nodes.find(n=>n.item.id===edge.to)!.x));
});

test("invalid SDE graphs fail visibly instead of fabricating a recipe", () => {
  const recipes=fixture().schematics!;
  assert.throws(()=>buildChainCatalog([...recipes,recipes[0]]),/Multiple/);
  const cycle=structuredClone(recipes);cycle[0].inputs=[cycle[0].output];
  assert.throws(()=>buildChainCatalog(cycle),/cycle/);
  const missing=structuredClone(recipes);missing[0].inputs=[{type_id:999999,name:"Missing resource",quantity:1,volume:1}];
  assert.throws(()=>buildChainCatalog(missing),/Missing/);
});

test("size survey CSV preserves raw units and explicit zero", () => {
  const text=surveyCsv(40000002,{felsic_magma:"0",heavy_metals:""},"2620","unspecified");
  assert.equal(text,'"Planet ID","Reported Size km","Size Basis","POCO Tax %","felsic_magma"\n"40000002","2620","unspecified","","0"');
});

test("planet survey CSV carries an optional POCO tax percentage", () => {
  const text=surveyCsv(40000002,{},"","unspecified","7.5");
  assert.equal(text,'"Planet ID","Reported Size km","Size Basis","POCO Tax %"\n"40000002","","unspecified","7.5"');
});
