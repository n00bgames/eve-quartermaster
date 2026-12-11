"""Export only the deployed scoped integration routes; no DB/network access.

Run with the backend's Python dependencies installed:
  python scripts/export-integration-openapi.py
For another installation set --base-url to its scoped API URL.
"""
import argparse
import json
from pathlib import Path
import sys


def generate(root, base_url):
    sys.path.insert(0, str(root/'backend'))
    from app.core.config import Settings, get_settings
    # A repository-root .env is commonly a Compose file with host-only keys.
    # Schema export needs defaults/environment, not deployment secrets/dotenv.
    Settings.model_config = {**Settings.model_config, 'env_file': None}
    from app.main import app
    from fastapi.openapi.utils import get_openapi
    from fastapi.routing import APIRoute
    prefix = get_settings().api_prefix+'/integrations/v1'
    routes = [r for r in app.routes if isinstance(r,APIRoute) and r.path.startswith(prefix+'/')]
    spec = get_openapi(title='EVE Quartermaster Scoped Integration API', version=app.version, routes=routes,
        description='Scoped EQM API for external integrations. Create a key in Profile → Integration API keys. '
        'Authenticate with Authorization: Bearer YOUR_EQM_API_KEY. Scopes are selected per key and intersect the owner’s current permissions. '
        'No website/session/admin endpoints are part of this contract. Personal endpoints require explicit owner-bound scopes. '
        'Honor 429 Retry-After. Intel collection, Local Scan and navigation intel also share a heavy-operation budget. '
        'Intel auto-refresh requires intel:refresh; missing/partial public evidence does not establish zero activity or safety. '
        'See https://github.com/n00bgames/eve-quartermaster/blob/main/docs/integrations-v1.md for coverage and field semantics.')
    spec['servers']=[{'url':base_url.rstrip('/'),'description':'EQM scoped API base URL'}]
    spec['externalDocs']={'description':'API guide and data/coverage limits','url':'https://github.com/n00bgames/eve-quartermaster/blob/main/docs/integrations-v1.md'}
    spec['components']['securitySchemes']={'EQMApiKey':{'type':'http','scheme':'bearer','bearerFormat':'EQM scoped API key',
        'description':'Paste the EQM API key only. The client sends Authorization: Bearer <key>. This is not a Discord bot token or EVE SSO token.'}}
    spec['security']=[{'EQMApiKey':[]}]
    spec['paths']={path[len(prefix):]:value for path,value in spec['paths'].items()}
    def scopes(dependant):
        result=set()
        for dep in dependant.dependencies:
            if dep.call and dep.call.__name__=='dependency':
                closure=dict(zip(dep.call.__code__.co_freevars,[c.cell_contents for c in (dep.call.__closure__ or [])]))
                if closure.get('scope'):result.add(closure['scope'])
            result.update(scopes(dep))
        return sorted(result)
    for route in routes:
        path=route.path[len(prefix):]
        for method in route.methods:
            op=spec['paths'][path][method.lower()]
            op['parameters']=[p for p in op.get('parameters',[]) if not (p['in']=='header' and p['name'].lower()=='authorization')]
            op['security']=[{'EQMApiKey':[]}]
            op['x-required-scopes']=scopes(route.dependant)
            notes=[]
            if path=='/personal/characters':notes.append('Required scope: pi:read for dataset=pi; skills:read for dataset=skills.')
            if path.startswith('/esi/public/'):
                notes.append('Required scope: sde:read for type/system; intel:read for character/corporation/alliance.')
            if path=='/capabilities':notes.append('Accepts any usable key; returns its current effective scopes and budgets.')
            if path=='/intel/report':
                notes.append('JSON includes report, profile, refresh, refresh_policy and evidence_status. Default refresh_mode=auto collects new/stale combat evidence only with intel:refresh; never uses cached combat only; always requires refresh scope but respects shared cooldowns. Quota/capacity blocks can return retained evidence and refresh_policy.blocked_status on HTTP200. profile.data.member_count is ESI membership, not online/combat pilots. Missing referenced corporation/alliance names are repaired using bounded shared public identity lookups under intel:read; report.name_resolution describes unresolved IDs/limits. profile.data includes available corporation_name/alliance_name/executor_corporation_name. format=pdf shows names with IDs retained as references. format=discord returns a Discord-ready message plus an authenticated PDF URL; it does not return the raw report envelope for posting.')
                op['x-optional-scopes']=['intel:refresh']
            if path=='/navigation/jump/route':
                notes.append('routing selects green, non-red, any_station, keepstar or pos_safe. Keepstar requires navigation:keepstar in addition to navigation:jump and returns private=true; use a private paired key/reply. No shared bot key may contain the private scope. Other choices use public data. POS-safe checks range only, not tower/access; green/non-red are station geometry guidance, not system safety.')
                op['x-optional-scopes']=['navigation:keepstar']
            if path in ['/navigation/route','/navigation/jump/route']:
                notes.append('include_activity=true adds activity.systems for every distinct route system, including origin. Jumps, ship_kills and pod_kills aggregate the latest three reported ESI hours with separate window timestamps and coverage. Incomplete/stale total is null; observed_total is partial evidence only. recent_kills lists up to three latest known public killmails (possibly older than the window). Cached public activity is available with the route scope; bounded fresh kill lookup additionally requires navigation:intel and a heavy-operation allowance. Refresh caps/cooldowns/timeouts retain cached output with explicit statuses.')
                op['x-optional-scopes']=[*op.get('x-optional-scopes',[]),'navigation:intel']
            if path.startswith('/personal/'):
                notes.append('Personal data is limited to the key owner and current dataset consent. Replies must remain private.')
            if path in ['/pi/resources','/personal/pi/resources']:
                notes.append('Resource accepts a canonical key or P0 display name, e.g. base_metals or Base Metals. center is an exact SDE system; jumps=0..20 bounds shortest stargate distance before ranking; limit=1..50 controls returned rows. security=high|low|null|no_null filters by SDE security band before ranking; no_null includes high-sec and low-sec only. metric=density sorts known percentages descending; metric=measured sorts pooled yield indices, with samples. Ties prefer fewer jumps; unknown is null and last, not zero. Only resource-capable planet types are included. q plus exact=true matches a full planet name before the limit and returns its complete applicable resource list. Response includes origin, filters, count/total, known_count/unknown_count, rank, per-planet jumps/security, cells, sources/dates, cache fetched times/staleness and separate SDE radius/diameter versus reported size. Cached reads only; no live ESI, provider refresh, character location or waypoint action.')
                if path=='/pi/resources':notes.append('Shareable public-community projection requires pi:resources:public and PI view permission. No personal/shared manual survey rows, notes or reported sizes are queried. private=false; data_scope=public_community. Existing keys are not automatically granted the new scope.')
            if path in ['/intel/report','/scans/dscan','/scans/local']:
                notes.append('format=json returns the structured JSON result. format=pdf downloads an ephemeral readable PDF, at most 2 MiB, with Content-Disposition attachment; no saved report/public token is created.')
                op['responses']['200']['content']['application/pdf']={'schema':{'type':'string','format':'binary'}}
            if op['x-required-scopes']:notes.insert(0,'Required scope(s): '+', '.join(op['x-required-scopes'])+'.')
            op['description']='\n\n'.join(filter(None,[op.get('description'),*notes]))
            for status,description in [('401','Missing/invalid/expired/revoked API key or owner credentials.'),('403','Missing selected scope or current owner permission.'),('429','Request/heavy-operation quota, target cooldown or shared capacity reached; honor Retry-After.')]:
                op['responses'][status]={'description':description,'content':{'application/json':{'schema':{'type':'object','properties':{'detail':{}}}}}}
            op['responses']['429']['headers']={'Retry-After':{'description':'Seconds to wait when supplied.','schema':{'type':'string'}}}
    return spec


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--base-url',default='https://eqm.easyduneadmin.app/api/integrations/v1')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args();root=args.root.resolve()
    output=args.output or root/'static/integrations-openapi.json'
    data=generate(root,args.base_url)
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(output),'version':data['info']['version'],'paths':len(data['paths']),'servers':data['servers']}))
