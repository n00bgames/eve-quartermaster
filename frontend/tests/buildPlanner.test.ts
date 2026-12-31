import test from "node:test";
import assert from "node:assert/strict";
import { calculate, initialSettings, manifest, required, volume } from "../src/features/manufacturing/buildPlanner.ts";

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
