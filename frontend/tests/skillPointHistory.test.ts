import assert from 'node:assert/strict';
import test from 'node:test';
import { skillHistoryCsv, validTrainingRate, type SpHistory } from '../src/features/characters/spHistoryData.ts';

test('training assumption accepts finite bounded rates and rejects blank/nonfinite values',()=>{
  for(const value of ['0','1800','2700','3780','20000','2700.5'])assert.equal(validTrainingRate(value),true);
  for(const value of ['',' ','NaN','Infinity','-1','20001','abc'])assert.equal(validTrainingRate(value),false);
});
test('CSV distinguishes summaries/months/intervals, preserves negatives and escapes spreadsheet formula text',()=>{
  const data={training_sp_per_hour:2700,pilots:[{character_name:'=Demo, "Pilot"',first_at:'2026-01-01',last_at:'2026-02-01',trained_sp_gain:100,unallocated_sp_gain:-50,net_sp_gain:50,estimated_extra_sp:0}],months:[{month:'2026-02',trained_sp_gain:100,unallocated_sp_gain:-50,net_sp_gain:50}],largest_changes:[{character_name:'Demo',from_at:'2026-01-01',to_at:'2026-02-01',trained_sp_gain:100,unallocated_sp_gain:-50,net_sp_gain:50}]} as SpHistory;
  const csv=skillHistoryCsv(data);
  assert.match(csv,/pilot_summary/);assert.match(csv,/observed_month/);assert.match(csv,/largest_observed_interval/);
  assert.ok(csv.includes(`"'=Demo, ""Pilot"""`));assert.ok(csv.includes('"-50"'));assert.ok(!csv.includes(`"'-50"`));assert.ok(csv.endsWith('\r\n'));
});
