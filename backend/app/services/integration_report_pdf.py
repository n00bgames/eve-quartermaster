"""Readable scoped report files. Inputs are server-built public projections only."""
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from fastapi import HTTPException, Response

MAX_BYTES = 2*1024*1024


def render(kind, payload):
    data = payload.get('result', payload)
    if kind == 'intel':
        return intel_pdf(data)
    from app.services import dscan_pdf, local_scan_pdf
    from app.main import app
    snapshot = {**data, 'application_version': app.version, 'account_name':'Scoped API',
        'created_at':datetime.now(timezone.utc).isoformat(), 'expires_at':'Not saved by EQM',
        'system':None}
    # Reuse the normal scan layouts without fetching logos or applying private
    # standings. These ephemeral exports create no database record/public token.
    return (dscan_pdf if kind == 'dscan' else local_scan_pdf).render_pdf(snapshot, {})


def pdf_response(kind, payload):
    raw = render(kind, payload)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, 'Report exceeds 2 MiB; narrow the input or report window')
    return Response(raw, media_type='application/pdf', headers={
        'Content-Disposition':f'attachment; filename="eqm-{kind}-report.pdf"',
        'Cache-Control':'private, no-store', 'X-Content-Type-Options':'nosniff'})


def intel_pdf(payload):
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.graphics.shapes import Drawing, Rect, String
    font_dir = Path(rl_config.__file__).parent/'fonts'
    for name, filename in [('EQM','Vera.ttf'),('EQMBold','VeraBd.ttf')]:
        if name not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont(name,str(font_dir/filename)))
    base = ParagraphStyle('report-body',fontName='EQM',fontSize=8,leading=11,textColor=colors.HexColor('#263347'),splitLongWords=True)
    heading = ParagraphStyle('report-heading',parent=base,fontName='EQMBold',fontSize=12,leading=16,spaceBefore=12,spaceAfter=6,keepWithNext=True)
    note = ParagraphStyle('report-note',parent=base,fontSize=7,leading=10,spaceAfter=5)
    def p(value,style=base):return Paragraph(escape(str(value if value is not None else 'Unknown')),style)
    def stamp(value):
        if not value:return 'Unknown'
        try:return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        except (ValueError,TypeError,AttributeError):return str(value)
    report = payload['report']; summary = report['summary']; profile = payload.get('profile',{})
    target = report['target']; window = report['window']; refresh = payload.get('refresh',{})
    width,height = A4; margin=34; usable=width-2*margin
    banner_height = 112 if len(target['name']) > 130 else 96
    stream=BytesIO()
    doc=SimpleDocTemplate(stream,pagesize=A4,leftMargin=margin,rightMargin=margin,topMargin=banner_height+16,bottomMargin=38,
        title='EQM Public Intel Report',author='EVE Quartermaster')
    def header(canvas,document):
        canvas.setFillColor(colors.HexColor('#172336'));canvas.rect(0,height-banner_height,width,banner_height,fill=1,stroke=0)
        logo=Path(__file__).resolve().parents[1]/'assets'/'eqm-logo.png'
        if logo.exists():canvas.drawImage(ImageReader(str(logo)),margin,height-45,width=27,height=27,preserveAspectRatio=True,mask='auto')
        canvas.setFillColor(colors.white);canvas.setFont('EQMBold',15);canvas.drawString(margin+36,height-33,'Public Intel Report')
        title=p(f"{target['name']} | {target['kind'].title()} {target['eve_id']}",ParagraphStyle('banner',parent=base,textColor=colors.white,fontSize=10,leading=13))
        _,h=title.wrap(usable,40);title.drawOn(canvas,margin,height-46-h)
        canvas.setFont('EQM',7);canvas.drawString(margin,height-banner_height+10,'Generated '+report['generated_at'][:19].replace('T',' ')+' UTC')
        canvas.setFillColor(colors.HexColor('#586477'));canvas.drawString(margin,21,'Public evidence only | Not a statement of safety or current location')
        canvas.drawRightString(width-margin,21,f'Page {document.page}')
    story=[]
    def section(title):story.append(p(title,heading))
    def table(headers,rows,widths):
        if not rows:story.append(p('No observations available in this sample.',note));return
        t=Table([[p(h) for h in headers],*[[v if isinstance(v,Paragraph) else p(v) for v in row] for row in rows]],colWidths=[usable*f for f in widths],repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8edf4')),('VALIGN',(0,0),(-1,-1),'TOP'),
            ('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#d9dfe8'))]))
        story.append(KeepTogether([t]) if len(rows) <= 4 else t)
    section('Evidence and freshness')
    story.append(p('Evidence status: '+payload.get('evidence_status','unknown'),heading))
    story.append(p(f"Window: {stamp(window['from_at'])} to {stamp(window['to_at'])}",note))
    story.append(p(f"Last refresh: {stamp(refresh.get('finished_at'))} | State: {refresh.get('status') or 'Unknown'} | Next eligible: {stamp(refresh.get('next_refresh_at'))}",note))
    for warning in [payload.get('notice'),payload.get('refresh_policy',{}).get('notice'),refresh.get('notice'),profile.get('notice'),report.get('name_resolution',{}).get('notice')]:
        if warning:story.append(p(warning,note))
    pd=profile.get('data',{})
    member=pd.get('member_count')
    identity_rows=[(k,pd[k]) for k in ('name','ticker','birthday','date_founded') if k in pd]
    identity_rows += [(kind.title(),f"{pd.get(kind+'_name') or 'Name unavailable'} (ID {pd[kind+'_id']})") for kind in ('corporation','alliance') if pd.get(kind+'_id')]
    if pd.get('executor_corporation_id'):identity_rows.append(('Executor corporation',f"{pd.get('executor_corporation_name') or 'Name unavailable'} (ID {pd['executor_corporation_id']})"))
    table(['Public identity','Value'],identity_rows+
        [('Corporation members (public ESI)',member if member is not None else 'Unknown / not applicable'),
        ('Profile fetched',stamp(profile.get('fetched_at'))),('Profile stale',profile.get('stale',False))],[.40,.60])
    section('Observed combat in this window')
    table(['Measure','Observed count'],[(k.replace('_',' ').title(),summary.get(k)) for k in ('kills','losses','combat_pilots','systems','pvp_killmails','npc_killmails')],[.65,.35])
    story.append(p(report['coverage']['notice'],note))
    fleet = report.get("fleet")
    if fleet:
        section("Fleet intelligence | 180 days")
        story.append(p("In development. Use as an intelligence signal only. Check the killmails and confirm with current scouting before committing a fleet."))
        if payload.get("refresh_policy",{}).get("fleet_status")=="pending":
            story.append(p("Collection in progress. Run the command again later for updated figures.",note))
        checked = sum(row["status"]=="checked" for row in fleet["coverage"])
        story.append(p(f'{stamp(fleet["start"])} to {stamp(fleet["end"])} | {checked}/{len(fleet["coverage"])} months checked | {fleet["confidence"]} confidence',note))
        if fleet["limited"]:story.append(p("Analysis limit reached. Counts are partial.",note))
        story.append(p(" ".join(fleet["summary"])))
        story.append(p(fleet["notice"],note))
        def isk(value):
            return f"{value:,.0f}" if value is not None else "Unknown"
        table(["Days","Kills","Lost","ISK destroyed","ISK lost","Efficiency","Unpriced"],
            [(r["days"],r["kills"],r["losses"],isk(r["destroyed"]),isk(r["lost"]),
              str(r["efficiency"])+"%" if r["efficiency"] is not None else "-",r["missing"]) for r in fleet["windows"]],
            [.09,.09,.09,.23,.21,.15,.14])
        section("Independent 30-day periods")
        table(["From UTC","Fights","Median pilots","Capitals¹","Structures²","Leading hull"],
            [(r["start"][:10],r["engagements"],r["median"],r["capitals"],r["structures"],
              r["leading"][0]["name"] if r["leading"] else "-") for r in fleet["periods"]],[.18,.1,.15,.13,.16,.28])
        story.append(p("1. Engagements with observed capitals. 2. Structure kills. Median counts groups of two or more.",note))
        section("Observed compositions")
        table(["Lead hull","180 / 90 / 60 / 30 days","Trend","Hulls and typical counts when present"],
            [(c["name"]," / ".join(map(str,c["counts"])),c["trend"],
              ", ".join(f'{s["name"]} x {s["typical"]:g}' for s in c["ships"][:6])) for c in fleet["compositions"]],[.19,.19,.21,.41])
        story.append(p("Each pilot contributes one representative hull per engagement. Trends compare the last two independent periods.",note))
        for title,key in [("Systems","areas"),("Targets","targets"),("Structure kills","structures"),("Capital classes","capitals"),
                          ("Co-attackers","partners"),("Opponents","enemies"),("Capital co-attackers","support")]:
            story.append(p(title+" · "+(", ".join(f'{r["name"]} ({r["count"]})' for r in fleet[key]) or "None observed"),note))
        section("Recent reconstructed engagements")
        table(["Start UTC","Systems","Pilots","Lead hull","Kills / losses","Evidence"],
            [(stamp(b["start"]),", ".join(b["systems"][:4]),b["size"] or "?",b["name"],
              f'{b["stats"]["kills"]} / {b["stats"]["losses"]}',
              Paragraph(f'<link href="https://zkillboard.com/kill/{int(b["evidence"][0])}/" color="#176a85">{int(b["evidence"][0])}</link>',base))
              for b in fleet["battles"][:12]],[.22,.23,.09,.18,.13,.15])
    section('Activity hours (UTC)')
    story.append(p(report['activity_hours']['notice']+f" Sample: {report['activity_hours']['sample_size']} PvP killmails.",note))
    drawing=Drawing(usable,100); values=[r['killmails'] for r in report['utc_hours']]; maximum=max(values,default=0) or 1
    for hour,value in enumerate(values):
        x=hour*usable/24;bar=60*value/maximum
        drawing.add(Rect(x+2,24,usable/24-4,bar,fillColor=colors.HexColor('#2796b2'),strokeColor=None))
        drawing.add(String(x+usable/48,10,f'{hour:02}',fontName='EQM',fontSize=6,textAnchor='middle'))
        if value:drawing.add(String(x+usable/48,28+bar,str(value),fontName='EQM',fontSize=6,textAnchor='middle'))
    story.append(drawing)
    analysis=report.get('combat_analysis') or {}
    table(['Combat tendency','Value'],[('Observed solo kills',analysis.get('solo_kills')),('Mean recorded attackers per kill',analysis.get('average_recorded_attacker_count')),
        ('Confirmed smartbomb kills',(analysis.get('smartbomb') or {}).get('confirmed_kills'))],[.65,.35])
    section('Common hulls and active systems')
    table(['Hull','Appearances'],[(r['name'],r['appearances']) for r in report['common_hulls']],[.75,.25])
    story.append(Spacer(1,8))
    table(['System','Killmails'],[(r['name'],r['killmails']) for r in report['active_systems']],[.75,.25])
    section('Observed associates')
    story.append(p(report['association_notice'],note))
    for kind in ('character','corporation','alliance'):
        rows=[r for r in report['associates'] if r['kind']==kind]
        story.append(p(kind.title()+'s',heading))
        table(['Name / EVE ID','Shared kills','Days','Engagements','Evidence IDs'],
            [(r['name']+f" ({r['id']})",r['kills'],r['distinct_days'],r['estimated_engagements'],
                Paragraph(', '.join(f'<link href="https://zkillboard.com/kill/{int(kid)}/" color="#176a85">{int(kid)}</link>' for kid in r['evidence']),base)) for r in rows],[.40,.12,.08,.13,.27])
    section('Observed combat pilots')
    table(['Pilot','Appearances','Days','Last observed UTC'],[(r['name'],r['appearances'],r['distinct_days'],stamp(r['last_seen'])) for r in report['combat_pilots']],[.38,.16,.10,.36])
    section('Recent public killmails')
    table(['Killmail / UTC time','System','Victim / hull','Value (ISK)'],[(Paragraph(f'<link href="https://zkillboard.com/kill/{int(r["killmail_id"])}/" color="#176a85">{int(r["killmail_id"])}</link> / '+escape(stamp(r['time'])),base),r['system_name'],r['victim_name']+' / '+r['hull_name'],f"{r['value']:,.0f}" if r['value'] is not None else 'Unknown') for r in report['recent_killmails']],[.30,.20,.34,.16])
    story.append(p('Evidence links: https://zkillboard.com/kill/ID/ . Killmail limits, source errors and gaps remain part of this report. No private notes or internal sightings are included.',note))
    doc.build(story,onFirstPage=header,onLaterPages=header)
    return stream.getvalue()
