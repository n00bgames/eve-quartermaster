import assert from "node:assert/strict";
import test from "node:test";
import {countdown, cooldownMs, eveInput, parseEveTime, readRetirement, retirementPrompt} from "../src/features/characters/fwCooldown.ts";

const now = Date.parse("2026-03-08T13:00:00Z");
const log = "----\r\n  Gamelog\r\n  Listener: Ember Vale\r\n----\r\n" +
  "[ 2026.03.08 09:41:19 ] (question) You are about to retire from fighting for the Minmatar Republic. Are you sure you wish to proceed?\r\n";
test("only matching pilots and retirement prompts qualify, use most recent", () => {
  assert.equal(retirementPrompt(log, "Other", now), null);
  assert.equal(retirementPrompt(log.replace("retire","enlist"), "Ember Vale", now), null);
  assert.equal(retirementPrompt(log.replace("(question)", "(notify)"), "Ember Vale", now), null);
  const recent = retirementPrompt(log + log.replace("09:41:19","10:42:51"),"ember vale",now);
  assert.deepEqual(recent,{at:Date.parse("2026-03-08T10:42:51Z"),faction:"Minmatar Republic",source:"prompt"});
});
test("UTC including seconds, elapsed and DST boundary", () => {
  const at = parseEveTime("2026-03-07T17:00", now);
  assert.equal(eveInput(at+cooldownMs),"2026-03-08T17:00:00");
  assert.equal(countdown(at,now),"04:00:00");
  assert.equal(countdown(at,at+cooldownMs-1),"00:00:01");
  assert.equal(countdown(at,at+cooldownMs),"00:00:00");
  assert.equal(countdown(at,at+cooldownMs+99999),"00:00:00");
  assert.throws(()=>parseEveTime("2026-02-30T12:00:00",now));
  assert.throws(()=>parseEveTime("2026-03-08T13:00:01",now));
});
test("browser records reject malformed values and preserve estimate status",()=>{
  assert.equal(readRetirement("oops",now),null);
  assert.equal(readRetirement('{"at":-1,"source":"manual"}',now),null);
  const data = retirementPrompt(log,"Ember Vale",now);
  assert.deepEqual(readRetirement(JSON.stringify(data),now),data);
});
