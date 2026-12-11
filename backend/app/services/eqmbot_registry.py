"""Approved command registry. New commands opt into scopes and disclosure policy."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Command:
    name: str
    description: str
    scopes: tuple[str, ...]
    personal: bool = False
    options: tuple[dict, ...] = ()


def text(name, description, required=False, choices=None, max_length=255):
    result = dict(type=3, name=name, description=description, required=required, max_length=max_length)
    if choices:result['choices'] = [dict(name=v, value=v) for v in choices]
    return result


def integer(name, description, minimum=1, maximum=90):
    return dict(type=4, name=name, description=description, min_value=minimum, max_value=maximum)


def boolean(name, description):return dict(type=5, name=name, description=description)


COMMANDS = {c.name:c for c in [
    Command('help', 'Show approved EQMBot commands and data limits', ()),
    Command('link', 'Link your Discord identity using a one-time code from EQM Profile', (), True,
        (text('code','One-time pairing code from your own EQM account',True,max_length=100),)),
    Command('intel', 'Public intel report with activity hours, associates and a PDF attachment', ('intel:resolve','intel:read'), False,
        (text('name','Exact character/corporation/alliance/system name',True),text('kind','Disambiguate entity type',choices=['any','character','corporation','alliance','system']),integer('days','Report window in days',1,90),boolean('refresh','Default: auto-refresh if permitted; false: cached only; true: require refresh scope'))),
    Command('price','Look up NPC-hub prices for an SDE item',('market:read',),False,
        (text('item','Exact SDE item name',True),text('hub','Trade hub',choices=['jita','amarr','hek','dodixie','rens']),integer('quantity','Quantity to appraise',1,1000000000))),
    Command('route','Plan a gate route with safety and avoidance settings',('navigation:route',),False,
        (text('origin','Starting system',True),text('destination','Destination system',True),boolean('highsec','Require highsec'),boolean('safer','Prefer safer systems'),text('avoid','Comma-separated avoided systems',max_length=2000))),
    Command('jump','Plan jump range, fuel and public docking/open-space guidance',('navigation:jump',),False,
        (text('origin','Starting system',True),text('destination','Destination system',True),text('ship','Ship profile, e.g. Rhea or Nyx'),text('routing','Docking/cyno routing; Keepstar uses a private paired scope',choices=['green','non-red','any_station','keepstar','pos_safe']),integer('calibration','Jump Drive Calibration level (default V)',0,5),integer('conservation','Jump Fuel Conservation level (default V)',0,5),text('waypoints','Comma-separated required cyno systems',max_length=2000),text('avoid','Comma-separated avoided systems',max_length=2000))),
    Command('gatecheck','Check public danger along a proposed gate route',('navigation:intel',),False,
        (text('origin','Starting system',True),text('destination','Destination system',True),integer('hours','Recent activity window in hours',1,24),boolean('highsec','Require highsec'),text('avoid','Comma-separated avoided systems',max_length=2000))),
    Command('system','Check public system PvP or industrial intel',('navigation:intel',),False,
        (text('name','Solar system',True),text('mode','Analysis mode',choices=['pvp','industrial']))),
    Command('dscan','Analyze pasted D-scan clipboard rows',('scans:dscan',),False,
        (text('text','Pasted tab-separated D-scan results',True,max_length=6000),)),
    Command('local','Resolve public affiliations for pasted pilot names',('scans:local',),False,
        (text('text','One pilot name per line or fleet clipboard rows',True,max_length=6000),)),
    Command('sde','Search static EVE types, blueprints, skills or systems',('sde:read',),False,
        (text('query','Search text',True),text('kind','SDE category',choices=['item','blueprint','skill','system']))),
    Command('pi','Show your own current cached/projection PI state',('pi:read',),True,
        (text('character','Your exact pilot name; omit for all owned eligible pilots'),)),
    Command('planets','Rank nearby planets by resource; public replies use community data only',('pi:resources',),False,
        (text('near','Center system',True),text('resource','P0 resource, e.g. Base Metals',True),integer('jumps','Maximum gate jumps (default 3)',0,20),integer('count','Number of planets to return (default 5)',1,20),text('metric','Comparison metric',choices=['density','measured']),text('sec','Security band filter',choices=['high','low','null','no null']))),
    Command('planet','Full resource list; private surveys by default, community data with public:true',('pi:resources',),False,
        (text('name','Exact planet name, e.g. Dudreda I',True),)),
    Command('skills','Show your own queue, SP totals or skill categories',('skills:read',),True,
        (text('character','Your exact pilot name'),text('view','Skill information',choices=['queue','points','categories','skills']))),
    Command('esi','Read allowlisted public ESI metadata',('intel:read',),False,
        (text('kind','Public ESI object',True,choices=['character','corporation','alliance','type','system']),dict(type=4,name='id',description='EVE object ID',required=True,min_value=1,max_value=2147483647))),
]}


def required_scopes(command, options):
    result = list(COMMANDS[command].scopes)
    if command in ['planet','planets'] and options.get('public'):result = ['pi:resources:public']
    if command == 'intel' and options.get('refresh'):result.append('intel:refresh')
    if command == 'jump' and options.get('routing')=='keepstar':result.append('navigation:keepstar')
    if command == 'esi' and options.get('kind') in ['type','system']:result = ['sde:read']
    return result


def private_reply(command, options):
    if command in ['planet','planets']:return not options.get('public',False)
    return COMMANDS[command].personal or (command=='jump' and options.get('routing')=='keepstar')


def parse_options(command, raw):
    """Validate signed interaction values again before queueing; no arbitrary routes."""
    if command not in COMMANDS:raise ValueError('Unknown EQMBot command')
    spec = COMMANDS[command]
    if not isinstance(raw,list) or len(raw)>len(spec.options)+1:raise ValueError('Invalid command options')
    allowed = {p['name']:p for p in spec.options}
    if not spec.personal and command != 'help':allowed['public'] = boolean('public','Share public-data results in this channel if permitted')
    result = {}
    for value in raw:
        if not isinstance(value,dict) or value.get('name') not in allowed or value['name'] in result:raise ValueError('Unknown or repeated command option')
        name = value['name'];parameter = allowed[name];item = value.get('value')
        if parameter['type']==3:
            if not isinstance(item,str) or not 1<=len(item)<=parameter.get('max_length',255):raise ValueError('Invalid text option')
            if 'choices' in parameter and item not in {r['value'] for r in parameter['choices']}:raise ValueError('Invalid choice')
        elif parameter['type']==4:
            if type(item) is not int or not parameter.get('min_value',1)<=item<=parameter.get('max_value',2147483647):raise ValueError('Invalid integer option')
        elif type(item) is not bool:raise ValueError('Invalid boolean option')
        result[name] = item
    if any(p.get('required') and p['name'] not in result for p in spec.options):raise ValueError('Missing required command option')
    return result


def discord_command():
    options = []
    for c in COMMANDS.values():
        fields = [dict(p) for p in c.options]
        if not c.personal and c.name != 'help':fields.append(boolean('public','Share public-data results in this channel if allowed'))
        options.append(dict(type=1,name=c.name,description=c.description[:100],options=fields))
    return dict(name='eqm',description='Scoped EVE Quartermaster tools',type=1,contexts=[0,1],integration_types=[0],options=options)


def manifest():
    return [dict(name=c.name,description=c.description,scopes=c.scopes,personal=c.personal) for c in COMMANDS.values()]
