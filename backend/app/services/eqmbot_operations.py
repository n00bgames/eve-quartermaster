"""Registry-backed EQM API client and bounded Discord result formatting."""
import json
import re
import httpx
from app.services.eqmbot_registry import COMMANDS
from app.services.pi_resource_catalog import RESOURCE_NAMES,normalized


class BotError(Exception):
    def __init__(self,message,status=0,retry_after=60):
        self.status=status;self.retry_after=retry_after
        super().__init__(message)


class EQMClient:
    def __init__(self, token, app=None):
        if app is None:
            from app.main import app
        # Call the same ASGI API with the real scoped credential. No network
        # host/URL supplied by Discord can receive that credential.
        from app.core.config import get_settings
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://eqmbot.internal'+get_settings().api_prefix+'/integrations/v1/',
            headers={'Authorization':'Bearer '+token},timeout=80,follow_redirects=False)

    async def close(self):await self.client.aclose()

    async def request(self,method,path,body=None,params=None):
        if path.startswith('/') or '://' in path or '..' in path:raise BotError('Invalid registered EQM operation')
        response=await self.client.request(method,path,json=body,params=params)
        if response.status_code==429:
            try:delay=max(1,min(3600,int(response.headers.get('Retry-After','60'))))
            except ValueError:delay=60
            raise BotError(f'EQM is rate-limiting this key. Retry after {delay} seconds.',429,delay)
        if response.status_code in [401,403]:raise BotError('This EQM key is expired, revoked or missing a current permission. Relink your account or ask the bot administrator to review its public key.',response.status_code)
        if response.status_code==404:raise BotError('The selected target or owned dataset is unavailable. Check your selection and current EVE consent.')
        if response.status_code==422:
            detail=response.json().get('detail')
            if isinstance(detail,str):raise BotError('EQM: '+clean(detail),422)
        if response.status_code>=400:raise BotError(f'EQM could not complete this operation ({response.status_code}). Check the inputs and try later.',response.status_code)
        return response.json()


def comma_names(value,maximum):
    names=[v.strip() for v in str(value or '').split(',') if v.strip()]
    if len(names)>maximum:raise BotError(f'Provide at most {maximum} systems')
    return names


async def character(client,query,dataset):
    rows=(await client.request('GET','personal/characters',params={'dataset':dataset}))['characters']
    if query:matches=[r for r in rows if r['name'].casefold()==query.strip().casefold()]
    else:matches=rows
    if len(matches)!=1:
        choices=', '.join(r['name'] for r in rows[:20]) or 'No active owned characters with current dataset consent'
        raise BotError('Choose an exact owned character: '+choices)
    return matches[0]


async def execute(client,command,options):
    if command=='intel':
        resolved=await client.request('POST','intel/resolve',{'name':options['name'],'kind':options.get('kind','any')})
        if len(resolved['rows'])!=1:return resolved
        target=resolved['rows'][0]
        return await client.request('GET','intel/report',params={'kind':target['kind'],'eve_id':target['eve_id'],'days':options.get('days',30),
            'fleet_history':target['kind'] in ('corporation','alliance') and options.get('refresh') is not False,
            'refresh_mode':'always' if options.get('refresh') else 'never' if options.get('refresh') is False else 'auto'})
    if command=='price':return await client.request('POST','market/prices',{'text':options['item']+' '+str(options.get('quantity',1)),'hubs':[options.get('hub','jita')]})
    if command=='route':return await client.request('POST','navigation/route',{'origin':options['origin'],'destination':options['destination'],
        'highsec_only':options.get('highsec',False),'prefer_safer':options.get('safer',True),'avoid_systems':comma_names(options.get('avoid'),50),'include_activity':True})
    if command=='jump':return await client.request('POST','navigation/jump/route',{'origin':options['origin'],'destination':options['destination'],
        'ship':options.get('ship','Rhea'),'jump_drive_calibration':options.get('calibration',5),'jump_fuel_conservation':options.get('conservation',5),
        **({'routing':options['routing']} if options.get('routing') else {}),
        'waypoints':comma_names(options.get('waypoints'),10),'avoid_systems':comma_names(options.get('avoid'),50),'include_activity':True})
    if command=='gatecheck':return await client.request('POST','navigation/gatecheck',{'origin':options['origin'],'destination':options['destination'],
        'hours':options.get('hours',1),'highsec_only':options.get('highsec',False),'avoid_systems':comma_names(options.get('avoid'),50)})
    if command=='system':return await client.request('GET','navigation/system-intel',params={'system':options['name'],'mode':options.get('mode','pvp')})
    if command in ['dscan','local']:return await client.request('POST','scans/'+command,{'text':options['text']})
    if command=='sde':return await client.request('GET','sde/lookup',params={'q':options['query'],'kind':options.get('kind','item')})
    if command=='esi':return await client.request('GET',f'esi/public/{options["kind"]}/{options["id"]}')
    if command=='pi':
        params={}
        if options.get('character'):params['character_id']=(await character(client,options['character'],'pi'))['id']
        return await client.request('GET','personal/pi',params=params)
    if command in ['planet','planets']:
        params={'limit':options.get('count',5) if command=='planets' else 1}
        if command=='planet':params.update(q=options['name'],exact=True)
        else:
            aliases={normalized(k):k for k in RESOURCE_NAMES}|{normalized(v):k for k,v in RESOURCE_NAMES.items()}
            resource=aliases.get(normalized(options['resource']))
            if not resource:raise BotError('Choose a P0 resource: '+', '.join(RESOURCE_NAMES.values()))
            security=options.get('sec')
            params.update(center=options['near'],jumps=options.get('jumps',3),resource=resource,metric=options.get('metric','density'),
                **({'security':security.replace(' ','_')} if security else {}))
        path='pi/resources' if options.get('public') else 'personal/pi/resources'
        result=await client.request('GET',path,params=params)
        if command=='planet':
            exact=[p for p in result['planets'] if p['name'].casefold()==options['name'].strip().casefold()]
            if len(exact)!=1:raise BotError('Choose an exact planet name. Matches: '+', '.join(p['name'] for p in result['planets'][:15]))
            result['planets']=exact
        return result
    if command=='skills':
        pilot=await character(client,options.get('character'),'skills')
        result=await client.request('GET',f'personal/skills/{pilot["id"]}')
        view=options.get('view','queue');result['view']=view
        if view=='queue':result.pop('skills',None);result.pop('categories',None)
        elif view in ['points','categories']:result.pop('skills',None);result.pop('queue',None)
        return result
    raise BotError('This command has no approved operation')


def clean(value):
    return re.sub(r'([*_`~|\\])',r'\\\1',str(value or '')).replace('@','@\u200b')[:500]


def contains_personal(result):
    return bool(isinstance(result,dict) and (result.get('private') or (isinstance(result.get('result'),dict) and result['result'].get('private'))))


def planet_lines(command, data):
    """Use the same complete source output for Discord and the readable attachment."""
    lines=[]
    filters=data.get('filters',{});resource=data.get('resource') or {}
    resource_name=resource.get('name') or RESOURCE_NAMES.get(filters.get('resource'),'Planet resources')
    if command=='planets':
        lines.append('**'+clean(resource_name)+'** · near **'+clean(filters.get('center'))+'** · within '+str(filters.get('jumps',3))+' gate jumps')
        if filters.get('security'):
            lines.append('Security filter: '+clean(str(filters['security']).replace('_',' ')))
        lines.append(f"Returned {len(data.get('planets',[]))} / {data.get('total',len(data.get('planets',[])))} eligible planets · "+('measured yield index' if filters.get('metric')=='measured' else 'density')+' ranking')
        if data.get('unknown_count'):
            noun='planet has' if data['unknown_count']==1 else 'planets have'
            lines.append(f"{data['unknown_count']} eligible {noun} unknown readings for this metric; listed after known values.")
    if not data.get('planets'):lines.append('No eligible planets matched this search. Try a larger jumps range or an exact SDE system/planet name.')
    for index,p in enumerate(data.get('planets',[]),1):
        distance=(f"{p['jumps']} gate jump"+('' if p['jumps']==1 else 's')) if p.get('jumps') is not None else p.get('system','')
        security=p.get('security');security_text=f' · sec {security:.1f}' if isinstance(security,(int,float)) else ''
        lines.append((f'{index}. ' if command=='planets' else '')+'**'+clean(p['name'])+'** · '+clean(p.get('planet_type',''))+' · '+clean(distance)+security_text)
        for key,cell in p['cells'].items():
            if command=='planets' and filters.get('resource') not in [None,'',key]:continue
            density,measured=cell.get('density'),cell.get('measured');parts=[]
            if density is not None:
                value=f'{density["value"]:g}% ({density["source"]})'
                if density.get('observed_on'):value+=' · surveyed '+str(density['observed_on'])
                parts.append(value)
            if measured is not None:parts.append(f'yield index {measured["index"]:g} (n={measured["samples"]})')
            lines.append('  '+clean(RESOURCE_NAMES[key])+': '+clean(' · '.join(parts) or 'unknown'))
        if command=='planet':
            dimensions=[]
            for key,label in [('radius_km','SDE radius'),('diameter_km','SDE diameter')]:
                if p.get(key) is not None:dimensions.append(f'{label} {p[key]:,.0f} km')
            size=p.get('reported_size')
            if size:dimensions.append(f'Reported size {size["value"]:,.0f} km ({size["basis"]})')
            if dimensions:lines.append('  '+' · '.join(dimensions))
        if p.get('provider_fetched_at'):
            from datetime import datetime,timezone
            stamp=datetime.fromtimestamp(p['provider_fetched_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
            lines.append('  Community cache: '+stamp+(' · stale' if p.get('provider_stale') else ''))
    lines.append('Private survey view (owner/shared/community precedence).' if data.get('private') else 'Public community/SDE data only; manual surveys excluded.')
    lines.append('Density % and measured yield indices differ; community observation dates are unknown.')
    return lines


def planet_resource_text(command,result):
    data=result.get('result',result)
    return 'EQM planet resources\n'+'\n'.join(planet_lines(command,data))+'\n'


def jump_route_text(result):
    data=result.get('result',result)
    legs=data.get('jumps',[]); origin=data.get('origin',{}).get('name','Unknown')
    names=[origin,*[leg.get('to_system',{}).get('name','Unknown') for leg in legs]]
    lines=['EQM jump route', ' -> '.join(names),
        'Routing: '+str(data.get('station_safety',{}).get('label') or data.get('station_safety',{}).get('mode') or 'Planner default'),
        'Ship: '+str(data.get('ship',{}).get('name','Unknown')),
        f"JDC {data.get('skills',{}).get('jump_drive_calibration','unknown')} / JFC {data.get('skills',{}).get('jump_fuel_conservation','unknown')}"]
    for i,leg in enumerate(legs,1):
        lines.append(f"{i}. {leg.get('from_system',{}).get('name','Unknown')} -> {leg.get('to_system',{}).get('name','Unknown')} | {leg.get('distance_ly','unknown')} LY | {leg.get('fuel_units','unknown')} fuel units"+(' | required waypoint' if leg.get('required_waypoint') else ''))
        for station in leg.get('stations',[]):lines.append('   Docking reference: '+str(station.get('name') or station.get('station_id')))
    lines.append(f"Total: {data.get('jump_count',len(legs))} jumps | {data.get('total_distance_ly','unknown')} LY | {data.get('total_fuel_units','unknown')} fuel units")
    lines.extend(str(n) for n in data.get('notes',[]))
    lines.extend(activity_text(data))
    return '\n'.join(lines)+'\n'


def activity_count(value):
    if value.get('status')=='complete':return str(value['total'])
    count=value.get('observed_total'); status=value.get('status','unavailable')
    return 'unknown' if count is None else f"{count} observed ({value.get('hours_observed',0)}/3h, {status})"


def activity_text(data):
    activity=data.get('activity')
    if not activity:return []
    lines=['','SYSTEM ACTIVITY — latest 3 reported hours (UTC)',str(activity.get('notice',''))]
    if activity.get('refresh',{}).get('notice'):lines.append(str(activity['refresh']['notice']))
    for system in activity.get('systems',[]):
        lines.extend(['',system['name']+f" ({system['system_id']})"])
        for field,label in [('jumps','Gate jumps'),('ship_kills','Ship kills'),('pod_kills','Pod kills')]:
            value=system.get(field,{})
            lines.append(f"  {label}: {activity_count(value)} | report window: {value.get('window_start') or 'unknown'} -> {value.get('window_end') or 'unknown'}")
        lines.append('  Latest 3 known public kills (may predate the 3h window):')
        for kill in system.get('recent_kills',[]):
            value=f" | {kill['value']:,.0f} ISK" if kill.get('value') is not None else ''
            lines.append(f"    {kill['time']} | {kill['hull_name']} | {kill['victim_name']}"+value+' | '+kill['url'])
        if not system.get('recent_kills'):lines.append('    No retained public killmails; activity is unknown.')
        lines.append(f"  Kill lookup: {system.get('recent_kills_status','unknown')} | fetched: {system.get('recent_kills_fetched_at') or 'unknown'}"+(' | stale/unrefreshed' if system.get('recent_kills_stale') else ''))
    return lines


def gate_route_text(result):
    data=result.get('result',result)
    lines=['EQM gate route', ' -> '.join(s.get('name','Unknown') for s in data.get('systems',[])),
           f"Gate jumps: {data.get('jump_count','unknown')}"]
    lines.extend(activity_text(data))
    return '\n'.join(lines)+'\n'


def activity_reply(lines,data,limit=1660):
    activity=data.get('activity')
    if not activity:return
    lines.append('**System activity · 3 reported hours** (J jumps / K ships / P pods)')
    systems=activity.get('systems',[]);shown=0
    for system in systems:
        line=clean(system['name'])[:80]+': '+ ' / '.join(label+' '+activity_count(system.get(field,{})) for field,label in [('jumps','J'),('ship_kills','K'),('pod_kills','P')])
        if len('\n'.join(lines))+len(line)>limit-130:break
        lines.append(line);shown+=1
    if shown<len(systems):lines.append(f'{len(systems)-shown} more systems in attached route text.')
    for system in systems:
        kills=system.get('recent_kills',[])
        if not kills:continue
        block=['**Latest known kills · '+clean(system['name'])[:80]+'**'+(' (stale/cache)' if system.get('recent_kills_stale') else '')]
        block.extend(clean(k['time'])[:16].replace('T',' ')+' UTC · '+clean(k['hull_name'])[:65]+' · '+k['url'] for k in kills)
        if len('\n'.join(lines+block))>limit-100:break
        lines.extend(block)
    lines.append('Reported-hour snapshots; gaps stay unknown. All systems + last 3 known kills/system in TXT/JSON.')


def gate_reply(data):
    lines=['**EQMBot · route**',clean(data.get('origin',{}).get('name'))[:120]+' → '+clean(data.get('destination',{}).get('name'))[:120],
           f"Jumps: {data.get('jump_count','unknown')}"]
    chain=' → '.join(clean(s.get('name'))[:80] for s in data.get('systems',[]))
    if len(chain)<650:lines.append(chain)
    else:lines.append('Complete system chain in attached route text.')
    activity_reply(lines,data)
    lines.append('Full route text and detailed JSON attached. Automatic mentions are disabled.')
    return '\n'.join(lines)


def jump_reply(data):
    legs=data.get('jumps',[])
    short=lambda value:clean(value)[:120]
    lines=['**EQMBot · jump**',short(data.get('origin',{}).get('name'))+' → '+short(data.get('destination',{}).get('name')),
        'Routing: '+short(data.get('station_safety',{}).get('label') or data.get('station_safety',{}).get('mode') or 'Planner default'),
        f"Jumps: {data.get('jump_count',len(legs))} · {data.get('total_distance_ly','unknown')} LY · {data.get('total_fuel_units','unknown')} fuel units",
        'Ship: '+short(data.get('ship',{}).get('name') or 'Unknown')+f" · JDC {data.get('skills',{}).get('jump_drive_calibration','?')} / JFC {data.get('skills',{}).get('jump_fuel_conservation','?')}"]
    chain=' → '.join(short(n) for n in [data.get('origin',{}).get('name'),*[leg.get('to_system',{}).get('name') for leg in legs]])
    if len(chain)<=700 and len('\n'.join(lines))+len(chain)<1200:lines.append('**Route:** '+chain)
    else:lines.append('**Route:** full system chain in attached route text.')
    shown=0
    for i,leg in enumerate(legs,1):
        line=f"{i}. {short(leg.get('from_system',{}).get('name'))} → {short(leg.get('to_system',{}).get('name'))} · {leg.get('distance_ly','?')} LY · {leg.get('fuel_units','?')} fuel"+(' · required' if leg.get('required_waypoint') else '')
        if len('\n'.join(lines))+len(line)>(850 if data.get('activity') else 1450):break
        lines.append(line);shown+=1
    if shown<len(legs):lines.append(f'{len(legs)-shown} more legs in the complete attached route text.')
    if not legs:lines.append('No jumps required for this route.')
    if data.get('station_safety',{}).get('mode') in ['pos','pos_safe']:lines.append('Range geometry only; no tower, force-field access or cyno placement verified.')
    else:lines.append('Verify docking/tether rights and cyno placement before jumping.')
    activity_reply(lines,data)
    lines.append('Full route text and detailed JSON attached. Automatic mentions are disabled.')
    return '\n'.join(lines)


def render(command,result):
    """A useful summary plus a bounded JSON attachment for complete inspection."""
    data=result.get('result',result) if isinstance(result,dict) else result
    if command in ['jump','route'] and isinstance(data,dict):
        raw=json.dumps(result,ensure_ascii=False,default=str,indent=2).encode()
        if len(raw)>2*1024*1024:raw=b'{"notice":"JSON result exceeds 2 MiB; see the route text."}'
        return (jump_reply(data) if command=='jump' else gate_reply(data)),raw
    lines=[f'**EQMBot · {command}**']
    if isinstance(data,dict):
        if 'report' in data:
            report=data['report'];summary=report.get('summary',{});lines.append(clean(report.get('target',{}).get('name')))
            if command=='intel' and report.get('fleet'):
                from app.services.integration_report_text import fleet_lines
                lines.extend(fleet_lines(data))
                lines.append("Fleet assessment attached in eqm-intel-report.pdf.")
                lines.append(f"Selected window · {data.get('days',30)} days")
            lines.append('Evidence: '+clean(data.get('evidence_status','unknown')))
            if data.get('evidence_status') == 'uncollected':lines.append('Combat data has not been collected. Missing evidence is unknown, not zero activity.')
            else:lines.append(f"Observed kills: {summary.get('kills',0):,} · losses: {summary.get('losses',0):,} · combat pilots: {summary.get('combat_pilots',0):,}")
            profile=data.get('profile',{});members=profile.get('data',{}).get('member_count')
            if report.get('target',{}).get('kind')=='corporation':lines.append(f'Corporation members (public ESI): {members:,}' if isinstance(members,int) else 'Corporation members (public ESI): unknown')
            if profile.get('stale'):lines.append('Public identity metadata is stale/unavailable.')
            if data.get('refresh_policy',{}).get('notice'):lines.append(clean(data['refresh_policy']['notice']))
            if data.get('refresh',{}).get('notice'):lines.append(clean(data['refresh']['notice']))
            peaks=report.get('activity_hours',{}).get('peak_hours',[])[:3]
            if peaks:lines.append('Observed peak combat hours (UTC): '+', '.join(f"{r['hour']:02}:00 ({r['killmails']})" for r in peaks))
            associates=report.get('associates',[])[:3]
            if associates:lines.append('Co-attacker observations: '+', '.join(clean(r['name'])+f" ({r['kills']})" for r in associates))
            lines.extend('• '+clean(h.get('name'))+': '+str(h.get('appearances',0))+' appearances' for h in report.get('common_hulls',[])[:5])
            lines.append('Public killmail observations only; coverage is incomplete.')
        elif command=='skills':
            lines.append(clean(data.get('character',{}).get('name')))
            for k,label in [('total_skill_points','Trained SP'),('unallocated_skill_points','Unallocated SP')]:
                v=data.get(k);lines.append(f'{label}: {v:,}' if isinstance(v,int) else label+': unknown')
            if data.get('view')=='queue':lines.extend('• '+clean(q['skill_name'])+' '+str(q['finished_level'])+' · '+str(q.get('finish_date') or 'paused/unknown finish') for q in data.get('queue',[])[:8])
            elif data.get('view')=='categories':lines.extend('• '+clean(c['name'])+f": {c['skill_points']:,} SP" for c in data.get('categories',[])[:12])
            lines.append('Cached skill/queue observations; see timestamps in the attached result.')
        elif command in ['planets','planet']:
            lines.extend(planet_lines(command,data))
        elif command=='pi':
            s=data.get('summary',{});lines.append(f"Colonies: {s.get('colonies',0)} · expired extractors: {s.get('expired_extractors',0)} · starved factories: {s.get('starved_factories',0)}")
            lines.extend('• '+clean(c.get('character_name'))+' · '+clean(c.get('planet_name')) for c in data.get('colonies',[])[:10])
            lines.append('Cached ESI checkpoints with current EQM projections; no live ESI refresh.')
        elif command in ['route','jump']:
            lines.append(clean(data.get('origin',{}).get('name'))+' → '+clean(data.get('destination',{}).get('name')))
            lines.append(f"Jumps: {data.get('jump_count','unknown')}")
            if command=='jump':lines.append(f"Distance: {data.get('total_distance_ly','unknown')} LY · fuel: {data.get('total_fuel_units','unknown')} units. Skill assumptions are in the attached route; default calibration/conservation V.")
            else:lines.append(' → '.join(clean(s.get('name')) for s in data.get('systems',[])[:25]))
            lines.append('Planning guidance is not a guarantee of travel, docking or cyno safety.')
        elif command=='system':
            lines.append(clean(data.get('system',{}).get('name'))+' · '+clean(data.get('risk_label') or 'unrated'))
            count=data.get('total_kills',data.get('total_industrial_kills'))
            lines.append('Observed retained killmails: '+str(count if count is not None else 'unknown'))
            lines.append('Observation window: '+str(data.get('days','unknown'))+' days · source fetched '+str(data.get('cache',{}).get('fetched_at') or 'unknown'))
            lines.append('Coverage is incomplete; no observed kills does not establish safety.')
        elif command=='gatecheck':
            lines.append('Public route activity analysis; inspect the per-system details and source errors in the attached result before travel.')
        elif command=='price':
            for item in data.get('items',[])[:5]:
                lines.append(clean(item.get('type_name') or item.get('name')))
                for hub,prices in item.get('hubs',{}).items():lines.append(f'{clean(hub)} · buy {prices.get("buy")} · sell {prices.get("sell")} ISK/unit')
        elif command=='local':
            lines.append(f"Pilots resolved: {data.get('character_count',0)} / {data.get('input_count',0)}")
            lines.extend('• '+clean(p.get('name'))+' · '+clean(p.get('corporation_name') or 'unknown corporation')+' · '+clean(p.get('alliance_name') or 'no known alliance') for p in data.get('pilots',[])[:10])
        elif command=='dscan':
            lines.append(f"Objects: {data.get('object_count',0)} · ships: {data.get('ship_count',0)}")
            lines.extend('• '+clean(c.get('name'))+': '+str(c.get('count')) for c in data.get('classes',[])[:10])
        elif isinstance(data.get('rows'),list):lines.extend('• '+clean(r.get('name'))+' · '+str(r.get('eve_id',r.get('type_id',r.get('system_id','')))) for r in data['rows'][:12])
        elif command=='esi':lines.append(clean(data.get('name') or result.get('result',{}).get('name')))
        if data.get('notice'):lines.append(clean(data['notice']))
    raw=json.dumps(result,ensure_ascii=False,default=str,indent=2).encode()
    if len(raw)>2*1024*1024:
        raw=json.dumps({'notice':'Result exceeds the 2 MiB Discord attachment limit; request one character or a narrower report.'}).encode()
        lines.append('Full result too large: narrow the request to one character/target.')
    readable = command in ['dscan','local'] or (command == 'intel' and isinstance(data,dict) and 'report' in data)
    lines.append(('Readable PDF and detailed JSON attached.' if readable else 'Complete planet list and detailed JSON attached.' if command in ['planet','planets'] else 'Detailed JSON attached.')+' Automatic mentions are disabled.')
    if command in ['planet','planets'] and len('\n'.join(lines))>1850:
        budget=1750;shown=[]
        for line in lines:
            if len('\n'.join(shown+[line]))>budget:break
            shown.append(line)
        return '\n'.join(shown)+'\nFull requested list is in eqm-planet-resources.txt and eqm-result.json.',raw
    return '\n'.join(lines)[:1850],raw
