import assert from 'node:assert/strict';
import test from 'node:test';
import {surveyCsv} from '../src/features/industry/piResourceTypes.ts';

test('survey CSV preserves explicit zero and excludes untouched fields',()=>{
  assert.equal(surveyCsv(40000002,{base_metals:'0',felsic_magma:'',heavy_metals:'45.5'}),
    'Planet ID,Resource,Density\n40000002,"base_metals","0"\n40000002,"heavy_metals","45.5"');
});
test('CSV escaping does not turn unexpected quotes into a second observation',()=>{
  assert.equal(surveyCsv(40000002,{base_metals:'5"6'}),
    'Planet ID,Resource,Density\n40000002,"base_metals","5""6"');
});
