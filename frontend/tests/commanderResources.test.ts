import {test} from 'node:test';
import assert from 'node:assert/strict';
import {average,groups,project,readFrames} from '../src/features/commander/resources.ts';
const client={Slot:1,State:'Background',Private:4000,Resident:2000,Video:700,Shared:20,PrivateResident:1800,Cpu:2,Faults:0};
const frame={Schema:'eqmcom.resources.v1',Utc:'2026-01-01T16:00:00Z',Available:41000,Ram:98000,Limit:160000,
  Commit:85000,Video:9600,Shared:450,PagesIn:null,PagesOut:null,Commander:165,Clients:[client]};
const line=JSON.stringify(frame);
test('client focus is paired by slot and minimized samples stay separate',()=>{
  const frames=readFrames([line,JSON.stringify({...frame,Clients:[{...client,State:'Minimized'}]}),
    JSON.stringify({...frame,Clients:[{...client,State:'Focused',Resident:2300}]})].join('\n'));
  const [r]=groups(frames);
  assert.equal(r.mini.length,1);assert.equal(r.back.length,1);assert.equal(r.focus[0].Resident,2300);
  assert.equal(average([null]),null);
});
test('only background clients contribute to additional load',()=>{
  const [f]=readFrames(line);
  f.Clients.push({...f.Clients[0],Slot:2,Resident:6000,State:'Focused'});
  assert.deepEqual(project(f,11),{extra:9,available:23000,commit:121000,video:15900});
  assert.equal(project(f,12)?.available,21000);
  f.Clients[0].Video=null;assert.equal(project(f,12)?.video,null);
  f.Clients.shift();assert.equal(project(f,11),null);
});
test('invalid report or duplicate slot fails, following ignores a partial write',()=>{
  assert.throws(()=>readFrames('{}'));
  assert.throws(()=>readFrames(JSON.stringify({...frame,Clients:[client,client]})));
  assert.throws(()=>readFrames(JSON.stringify({...frame,Available:-1})));
  assert.equal(readFrames(line+'\r\n{',true).length,1);
});
