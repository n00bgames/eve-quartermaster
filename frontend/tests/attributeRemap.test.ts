import assert from "node:assert/strict";
import test from "node:test";
import { ATTRIBUTES, DEFAULT_BASE, inferBase, legalRemaps, optimizeRemap, queueSummary, remainingWork, remapCopy, skillLevelSp, skillPointsPerHour, trainingSeconds, uniformAttributes, validBase } from "../src/features/characters/attributeRemap.ts";
import type { Attributes, RemapInput, TrainingWork } from "../src/features/characters/attributeRemap.ts";

const NOW=Date.parse("2026-11-29T20:00:00Z");
const row=(sp=3600,primary:TrainingWork['primary']="perception",secondary:TrainingWork['secondary']="willpower"):TrainingWork=>({name:"Example skill",level:4,position:0,skillId:1,sp,primary,secondary});
const near=(actual:number,expected:number)=>assert(Math.abs(actual-expected)<1e-6,`${actual} != ${expected}`);
function input():RemapInput {
  return {character_id:90000001,character_name:"Demo Pilot",fetched_at:new Date(NOW).toISOString(),
    attributes:{...DEFAULT_BASE},bonus_remaps:1,remap_available_after:null,last_remap_date:null,
    implant_bonuses:uniformAttributes(0),implants:[],implant_note:null,biology_level:5,accelerators:[],
    skill_metadata:{"1":{primary:"perception",secondary:"willpower",rank:1}},skills:[],
    queue:[{id:1,queue_position:0,skill_type_id:1,skill_name:"Example skill",finished_level:1,level_start_sp:0,training_start_sp:0,level_end_sp:250}]};
}
test("all 2885 allocations satisfy 17–27 and sum 99",()=>{
  const maps=legalRemaps();assert.equal(maps.length,2885);assert(maps.every(validBase));assert.equal(new Set(maps.map(r=>JSON.stringify(r))).size,maps.length);
});
test("implants are subtracted once and temporary bonuses do not become remappable points",()=>{
  const effective=Object.fromEntries(ATTRIBUTES.map(a=>[a,DEFAULT_BASE[a]+3])) as Attributes;
  assert.deepEqual(inferBase(effective,uniformAttributes(3)),DEFAULT_BASE);
  assert.equal(inferBase(effective,null),null);
  assert.equal(inferBase({...effective,memory:effective.memory+4},uniformAttributes(3)),null);
});

test("an explicitly confirmed active accelerator can recover the current allocation",()=>{
  const effective={intelligence:32,perception:42,memory:32,willpower:36,charisma:32};
  const expected={intelligence:17,perception:27,memory:17,willpower:21,charisma:17};
  assert.equal(inferBase(effective,uniformAttributes(5)),null);
  assert.deepEqual(inferBase(effective,uniformAttributes(5),uniformAttributes(10)),expected);
  assert.equal(inferBase(effective,uniformAttributes(5),uniformAttributes(4)),null);
  assert.equal(inferBase(effective,null,uniformAttributes(10)),null);
});
test("single-pair optimum uses 27 primary / 21 secondary",()=>{
  const result=optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(0));
  assert.equal(result.base.perception,27);assert.equal(result.base.willpower,21);
  near(result.currentSeconds,7200);near(result.optimalSeconds,5760);near(result.savedSeconds,1440);near(result.savedPercent,20);
});
test("SP-weighting beats counting the number of skills",()=>{
  const rows=[row(1000000),...Array.from({length:10},()=>row(100,"charisma","memory"))];
  const result=optimizeRemap(rows,DEFAULT_BASE,uniformAttributes(5));assert.equal(result.base.perception,27);assert.equal(result.base.willpower,21);
});
test("all implant rows improve timing and independently evaluate a legal optimum",()=>{
  let previous=Infinity;
  for(let n=0;n<=5;n++){
    const r=optimizeRemap([row(100000)],DEFAULT_BASE,uniformAttributes(n));assert(validBase(r.base));assert(r.optimalSeconds<previous);previous=r.optimalSeconds;
  }
});
test("Alpha timing doubles when there is no timed accelerator",()=>{
  const a=optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(3),.5),o=optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(3));
  near(a.currentSeconds,o.currentSeconds*2);near(a.optimalSeconds,o.optimalSeconds*2);assert.deepEqual(a.base,o.base);
});
test("accelerator expiration inside a level uses boosted SP then normal rate",()=>{
  // Base 20/20: 0.5 SP/s. +10: 0.75 SP/s. First 100s trains 75SP; next 150SP takes 300s.
  near(trainingSeconds([row(225)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(10),seconds:100}),400);
});
test("accelerator time spans multiple skills and expires exactly at the boundary",()=>{
  near(trainingSeconds([row(75),row(150)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(10),seconds:100}),400);
  near(trainingSeconds([row(30),row(45)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(10),seconds:100}),100);
});
test("long accelerators are used only until the queue finishes",()=>{
  near(trainingSeconds([row(75)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(10),seconds:10000}),100);
});
test("mixed accelerator bonus values use the actual primary and secondary",()=>{
  near(trainingSeconds([row(75)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:{...uniformAttributes(0),perception:10},seconds:1000}),112.5);
});
test("SP per hour uses primary plus half secondary and clone multiplier",()=>{
  near(skillPointsPerHour(DEFAULT_BASE,uniformAttributes(0),"perception","willpower"),1800);
  near(skillPointsPerHour(DEFAULT_BASE,uniformAttributes(0),"perception","willpower",.5),900);
  near(skillPointsPerHour(DEFAULT_BASE,uniformAttributes(3),"perception","willpower",1,uniformAttributes(4)),2430);
});
test("queue summary reports effective accelerator rate and weighted average",()=>{
  const summary=queueSummary([row(225)],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(10),seconds:100});
  near(summary.totalSeconds,400);near(summary.normalSeconds,450);near(summary.averageSpPerHour,2025);
  near(summary.rows[0].normalSpPerHour,1800);near(summary.rows[0].activeSpPerHour,2700);near(summary.rows[0].effectiveSpPerHour,2025);
});
test("active skill only includes the remaining interpolated SP",()=>{
  const d=input();d.queue[0]={...d.queue[0],level_end_sp:1000,training_start_sp:400,start_date:new Date(NOW-60000).toISOString(),finish_date:new Date(NOW+60000).toISOString()};
  const w=remainingWork(d,NOW);near(w.totalSp,300);assert.equal(w.projected,1);assert.equal(w.problems.length,0);
});
test("repeated levels do not count previously allocated skill points again",()=>{
  const d=input();d.queue.push({...d.queue[0],id:2,queue_position:1,finished_level:2,training_start_sp:250,level_start_sp:250,level_end_sp:1415});
  const w=remainingWork(d,NOW);assert.equal(w.totalSp,1415);assert.equal(w.rows.length,2);assert(w.paused);
});
test("trained/injected SP overrides stale lower queue start points",()=>{
  const d=input();d.skills=[{skill_type_id:1,skillpoints_in_skill:200}];near(remainingWork(d,NOW).totalSp,50);
});
test("finished dated entries are excluded and input order is not mutated",()=>{
  const d=input();d.queue[0].start_date=new Date(NOW-120000).toISOString();d.queue[0].finish_date=new Date(NOW-60000).toISOString();
  assert.equal(remainingWork(d,NOW).rows.length,0);assert.equal(remainingWork(d,NOW).completed,1);
  d.queue.reverse();const before=JSON.stringify(d);remainingWork(d,NOW);assert.equal(JSON.stringify(d),before);
});
test("fallback skill rank rounds after applying the rank multiplier",()=>{
  assert.equal(skillLevelSp(3,2),4243);assert.equal(skillLevelSp(1,0),0);assert.equal(skillLevelSp(null,4),null);
});
test("missing boundaries and metadata block a complete recommendation",()=>{
  const d=input();d.queue[0].level_end_sp=null;d.skill_metadata['1'].rank=null;assert(remainingWork(d,NOW).problems.length>0);
  const d2=input();d2.skill_metadata['1'].primary=null;assert(remainingWork(d2,NOW).problems.length>0);
});
test("duplicate queue positions and malformed dates are reported",()=>{
  const d=input();d.queue.push({...d.queue[0],id:2});assert.match(remainingWork(d,NOW).problems.join(),/Duplicate/);
  d.queue=d.queue.slice(0,1);d.queue[0].start_date='bad';assert.match(remainingWork(d,NOW).problems.join(),/dates/);
});
test("invalid base, implant and accelerator inputs fail closed",()=>{
  for(const fn of [()=>optimizeRemap([row()],uniformAttributes(20),uniformAttributes(0)),()=>optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(NaN)),()=>optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(0),1,{bonuses:uniformAttributes(4),seconds:0}),()=>optimizeRemap([],DEFAULT_BASE,uniformAttributes(0))])assert.throws(fn);
});
test("an already optimal map stays unchanged and never claims negative savings",()=>{
  const optimum={intelligence:17,perception:27,memory:17,willpower:21,charisma:17};
  const r=optimizeRemap([row()],optimum,uniformAttributes(0));assert.deepEqual(r.base,optimum);assert.equal(r.savedSeconds,0);
});
test("copy tells the player which green points to move, separate from the fixed 17",()=>{
  const text=remapCopy(optimizeRemap([row()],DEFAULT_BASE,uniformAttributes(5)),DEFAULT_BASE);
  assert.match(text,/Perception: Increase by 7; set green Remappable points to 10/);
  assert.match(text,/Willpower: Increase by 1; set green Remappable points to 4/);
  assert.match(text,/Intelligence: Decrease by 3; set green Remappable points to 0/);
  assert.match(text,/17 fixed Base Points \+ 10 = 27/);assert.match(text,/Allocate 14 green points/);
  const optimum={intelligence:17,perception:27,memory:17,willpower:21,charisma:17};
  assert.match(remapCopy(optimizeRemap([row()],optimum,uniformAttributes(0)),optimum),/Perception: No change/);
});
