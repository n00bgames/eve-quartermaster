import assert from "node:assert/strict";
import test from "node:test";
import { fatigueDuration, fatigueProfile, parseUtcPlanInput, planJumpFatigue, timersAfterJump, utcPlanInput } from "../src/features/navigation/jumpFatigue.ts";

const start = Date.parse("2026-11-29T23:59:00Z");
const legs = (distances: number[]) => distances.map((distance_ly, index) => ({ jump_index: index + 1, distance_ly,
  from_system: { name: `System ${index}` }, to_system: { name: `System ${index + 1}` } }));
const options = { startTimeMs: start, startingFatigueSeconds: 0, startingCooldownSeconds: 0,
  extraWaitSeconds: 0, distanceMultiplier: 1, strategy: "earliest" as const };
const close = (a: number, b: number) => assert(Math.abs(a - b) < 1e-7, `${a} ≈ ${b}`);

test("CCP three-5-LY example with current 5h and 30m caps", () => {
  const plan = planJumpFatigue(legs([5, 5, 5]), options);
  assert.deepEqual(plan.steps.map(s => s.cooldownSeconds), [360, 360, 1764]);
  assert.deepEqual(plan.steps.map(s => s.fatigueAfterSeconds), [3600, 18000, 18000]);
  assert.deepEqual(plan.steps.map(s => s.fatigueBeforeSeconds), [0, 3240, 17640]);
  assert.equal(plan.totalWaitSeconds, 720);
  assert.equal(plan.arrivalTimeMs, Date.parse("2026-11-30T00:11:00Z"));
  // The final cooldown is not charged as travel time to the destination.
  assert.equal(plan.nextJumpTimeMs, plan.arrivalTimeMs + 1764000);
});

test("CCP three-10-LY Ark example preserves the +1 after 90% distance reduction", () => {
  const plan = planJumpFatigue(legs([10, 10, 10]), { ...options, ...fatigueProfile({ name: "Ark" }) });
  assert.deepEqual(plan.steps.map(s => s.cooldownSeconds), [120, 120, 204]);
  assert.deepEqual(plan.steps.map(s => s.fatigueAfterSeconds), [1200, 2160, 4080]);
});

test("Black Ops and Rorqual use their own distance bonuses", () => {
  assert.equal(fatigueProfile({ name: "Widow", ship_class: "Black Ops" }).distanceMultiplier, 0.25);
  assert.equal(fatigueProfile({ name: "Rorqual" }).distanceMultiplier, 0.1);
  assert.equal(fatigueProfile({ name: "Caiman", ship_class: "Dreadnought" }).distanceMultiplier, 1);
  assert.deepEqual(timersAfterJump(8, 0, 0.25), { cooldownSeconds: 180, fatigueSeconds: 1800 });
});

test("starting red timer must expire and blue decays during that wait", () => {
  const plan = planJumpFatigue(legs([5]), { ...options, startingFatigueSeconds: 3600, startingCooldownSeconds: 600 });
  assert.equal(plan.steps[0].waitSeconds, 600);
  assert.equal(plan.steps[0].fatigueBeforeSeconds, 3000);
  assert.equal(plan.arrivalTimeMs, start + 600000);
});

test("pre-jump fatigue sets red before the newly accumulated blue is calculated", () => {
  assert.deepEqual(timersAfterJump(5, 12000, 1), { cooldownSeconds: 1200, fatigueSeconds: 18000 });
  assert.deepEqual(timersAfterJump(5, 18000, 1), { cooldownSeconds: 1800, fatigueSeconds: 18000 });
});

test("extra stops follow mandatory cooldowns, reduce fatigue, and skip origin", () => {
  const plan = planJumpFatigue(legs([5, 5]), { ...options, extraWaitSeconds: 3600 });
  assert.deepEqual(plan.steps.map(s => s.waitSeconds), [0, 3960]);
  assert.equal(plan.steps[1].fatigueBeforeSeconds, 0);
  assert.equal(plan.steps[1].fatigueAfterSeconds, 3600);
});

test("clear-blue strategy also clears initial fatigue before the first jump", () => {
  const plan = planJumpFatigue(legs([5, 5]), { ...options, strategy: "clear", startingFatigueSeconds: 1200 });
  assert.deepEqual(plan.steps.map(s => s.waitSeconds), [1200, 3600]);
  assert.deepEqual(plan.steps.map(s => s.fatigueBeforeSeconds), [0, 0]);
});

test("fractional and zero distances keep precision and the fixed minimum", () => {
  const result = timersAfterJump(0.1234, 0, 0.1);
  close(result.cooldownSeconds, 60.7404);
  close(result.fatigueSeconds, 607.404);
  assert.deepEqual(timersAfterJump(0, 0, 1), { cooldownSeconds: 60, fatigueSeconds: 600 });
  assert.equal(fatigueDuration(result.cooldownSeconds), "1m 1s");
});

test("an empty route adds no fatigue and retains the starting timers", () => {
  const plan = planJumpFatigue([], { ...options, startingFatigueSeconds: 1200, startingCooldownSeconds: 120 });
  assert.equal(plan.totalWaitSeconds, 0);assert.equal(plan.arrivalFatigueSeconds, 1200);
  assert.equal(plan.arrivalCooldownSeconds, 120);assert.deepEqual(plan.steps, []);
});

test("invalid timers, dates, multipliers and routes are rejected", () => {
  for (const bad of [-1, NaN, Infinity, 18001]) assert.throws(() => planJumpFatigue(legs([5]), { ...options, startingFatigueSeconds: bad }));
  assert.throws(() => planJumpFatigue(legs([5]), { ...options, startingCooldownSeconds: 1801 }));
  assert.throws(() => planJumpFatigue(legs([5]), { ...options, distanceMultiplier: 2 }));
  assert.throws(() => planJumpFatigue(legs([-1]), options));
  assert.throws(() => planJumpFatigue(legs([NaN]), options));
  assert.throws(() => planJumpFatigue(legs([5]), { ...options, startTimeMs: NaN }));
  assert.throws(() => planJumpFatigue(legs([5]), { ...options, extraWaitSeconds: 86401 }));
});

test("UTC input never depends on browser time zone, rejects rolled-over dates", () => {
  assert.equal(parseUtcPlanInput("2026-11-29T23:59"), start);
  assert.equal(parseUtcPlanInput("2026-11-29T23:59:01"), start + 1000);
  assert.equal(utcPlanInput(start + 1000), "2026-11-29T23:59:01");
  for (const invalid of ["", "2026-02-30T00:00", "2026-13-01T00:00", "2026-11-29T24:00"]) assert.throws(() => parseUtcPlanInput(invalid));
});

test("replanning with new legs uses the new route without mutating API rows", () => {
  const route = legs([5, 5]); const before = JSON.stringify(route);
  assert.equal(planJumpFatigue(route, options).steps.length, 2);
  assert.equal(planJumpFatigue(legs([2, 3, 4]), options).steps.length, 3);
  assert.equal(JSON.stringify(route), before);
});
