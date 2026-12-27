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
