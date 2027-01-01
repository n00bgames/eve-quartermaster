import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parseReport} from '../src/features/commander/reportImport.ts';

test('tabbed observations, date validation and unsupported schemas',()=>{
  const text='\uFEFFPilot name\tSystem name\tObserved UTC\tCategory\tLabel\tSchema\r\nAlpha One\tJita\t2026-01-01T00:00:00Z\tGroup A\tBlue\teqm.observations.v1\r\n';
  const r=parseReport(text);
  assert.equal(r.kind,'Observations');
  if(r.kind==='Observations')assert.equal(r.rows[0].system,'Jita');
  for(const bad of ['{}',text.replace('01-01','02-31'),text.replace('v1','v9'),text.replace('Alpha One','?')])
    assert.throws(()=>parseReport(bad));
});
test('mining summaries only, no raw notes or incomplete sessions',()=>{
  const data={Schema:'eqmcom.moon.v1',Running:false,Report:{FromUtc:'2026-01-01T12:00:00Z',ActiveSeconds:32,
    Pilots:[{Pilot:'Alpha One',Role:'Lasers',Units:40}]}};
  assert.equal(parseReport(JSON.stringify(data)).kind,'Moon mining');
  const speed={ActiveM3PerSecond:12.5,SessionM3PerSecond:8};
  const pilot={...data.Report.Pilots[0],Rates:{Total:speed,ByOre:{Sylvite:speed}}};
  const parsed=parseReport(JSON.stringify({...data,Report:{...data.Report,Pilots:[pilot]}}));
  assert.ok(parsed.kind==='Moon mining'&&parsed.rows[0].detail.includes('Sylvite 12.50 / 8.00'));
  assert.throws(()=>parseReport(JSON.stringify({...data,Running:true})));
  const report=parseReport(JSON.stringify({Schema:'eqmcom.mining.v1',Current:{Name:'Op',EndUtc:'2026-01-01 01:02:03',Notes:'secret'},
    Totals:{ActiveSeconds:40,Pilots:{a:{Name:'Alpha One',IdleSeconds:2,LaserSeconds:80}}}}));
  assert.equal(report.kind,'Mining');
  assert.ok(!JSON.stringify(report).includes('secret'));
});
test('combat and hauling omit private data, resource samples use resource parser',()=>{
  const combat={Schema:'eqmcom.combat.v1',Pilot:{Listener:'Alpha One',Damage:[{Line:1,Amount:50,Comment:'secret'}],History:'secret'}};
  const report=parseReport(JSON.stringify(combat));
  assert.equal(report.kind,'Combat');
  assert.ok(!JSON.stringify(report).includes('secret'));
  assert.equal(parseReport(JSON.stringify({...combat,Hauling:{Trips:[{Events:[{Kind:'Dock'}]}]}})).kind,'Combat & hauling');
  const line=JSON.stringify({Schema:'eqmcom.resources.v1',Utc:'2026-01-01T00:00:00Z',Ram:20,Available:10,Commit:5,Limit:12,
    Commander:10,PagesIn:null,PagesOut:null,Video:null,Shared:null,Clients:[]});
  assert.equal(parseReport(line+'\n'+line).kind,'Resources');
});
