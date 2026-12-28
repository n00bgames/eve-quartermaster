import {test} from 'node:test';
import assert from 'node:assert/strict';
import {cents,line,rowKey,type Hull} from '../src/features/ships/pricing.ts';
const q={sell:120,buy:80,split:100,at:'2026-12-28T15:00:00Z'};
const hull:Hull={name:'Raven',ship_class:'Battleship',quantity:5,type_id:638,empty:true};
test('sell, split and buy use the percentage of one hull before quantity',()=>{
  assert.equal(cents(q,'sell',100),12000);
  assert.equal(cents(q,'buy',120),9600);
  assert.equal(cents(q,'split',85),8500);
  assert.equal(cents({...q,sell:100.01,buy:100},'split',100),10001);
  assert.equal(cents({...q,buy:null},'split',100),null);
  assert.equal(cents(undefined,'buy',100),null);
  assert.equal(line({quantity:'4'},hull,cents(q,'sell',90))?.subtotal,43200);
});
test('manual fallback, invalid quantities, condition and facility keys',()=>{
  assert.equal(line({quantity:'2',price:'12.34'},hull,null)?.subtotal,2468);
  for(const price of ['0','-1','0.001','1e7','Infinity'])assert.equal(line({quantity:'1',price},hull,100),null);
  for(const quantity of ['0','-1','1.5','6',''])assert.equal(line({quantity},hull,100),null);
  const g={id:5,name:'Jita',rows:[hull]};
  assert.notEqual(rowKey(g,hull),rowKey(g,{...hull,empty:false}));
  assert.notEqual(rowKey(g,hull),rowKey({...g,id:6},hull));
});
