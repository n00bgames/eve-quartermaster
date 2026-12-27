import assert from "node:assert/strict";
import test from "node:test";
import { parseCommander, ownedPilot } from "../src/features/characters/fwCommander.ts";
import { timerKey, readRetirement } from "../src/features/characters/fwCooldown.ts";

const at = 1800000000000;
const link = "#fw-retire?pilot=Test%20O%27Neil%20%26%20Co&at=1800000000000";
test("accept the Commander wire format for ten minutes, retain click time", () => {
  assert.deepEqual(parseCommander(link, at + 600000), {pilot: "Test O'Neil & Co", at});
  const record = {source:"commander", at};
  assert.deepEqual(readRetirement(JSON.stringify(record), at), record);
  assert.equal(timerKey(3, 42), "eqm:fw:v1:3:42");
});
test("reject stale, future, malformed or ambiguous links", () => {
  assert.equal(parseCommander(link, at - 1), null);
  assert.equal(parseCommander(link, at + 600001), null);
  for (const hash of ["#navigation", link + "&pilot=Other", link + "&at=" + at, link + "e0",
    link.replace("Test", "%ZZ"), link.replace("Test", "A%00"), "#fw-retire?pilot=&at=" + at])
    assert.equal(parseCommander(hash, at), null);
});
test("only one owned, visible EVE identity may receive a timer", () => {
  const pilot = {id: 2, character_id: 42, owner_user_id: 3, name: "Ember Vale", can_view_detail:true};
  assert.equal(ownedPilot([pilot], 3, "ember vale"), pilot);
  assert.equal(ownedPilot([pilot], 4, pilot.name), null);
  assert.equal(ownedPilot([pilot], 3, "Ember"), null);
  assert.equal(ownedPilot([pilot, pilot], 3, pilot.name), null);
  assert.equal(ownedPilot([{...pilot, can_view_detail:false}], 3, pilot.name), null);
  assert.equal(ownedPilot([{...pilot, character_id:undefined}], 3, pilot.name), null);
});
