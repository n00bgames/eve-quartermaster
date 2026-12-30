"""Deterministic reconstruction of organization PvP from public killmails."""
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import combinations
from statistics import median

from app.domain.intel import utc

CAPITALS = {30:"Titan", 485:"Dreadnought", 547:"Carrier", 659:"Supercarrier",
            1538:"Force auxiliary"}
ROLES = {**CAPITALS, 832:"Logistics", 1527:"Logistics", 894:"Interdiction",
         541:"Interdiction", 906:"Recon", 833:"Recon", 540:"Command", 1305:"Command",
         831:"Tackle", 648:"Covert ops", 893:"Electronic warfare", 834:"Bomber",
         898:"Black Ops", 963:"Strategic cruiser", 358:"Heavy assault cruiser",
         27:"Battleship", 900:"Marauder", 419:"Battlecruiser", 1201:"Attack battlecruiser",
         26:"Cruiser", 25:"Frigate", 324:"Assault frigate", 420:"Destroyer", 1309:"Tactical destroyer"}
SUPPORT = {832,1527,894,541,906,833,540,1305,831,648,893}
STRUCTURES = {365, 1003, 1012, 1025, 1404, 1406, 1408, 1657}
COMBAT_CAPITALS = {n.casefold() for n in CAPITALS.values()} | {"lancer dreadnought","command carrier"}


def capital(meta):
    name = meta.get("group_name")
    if name and name.casefold() in COMBAT_CAPITALS:
        return name
    return CAPITALS.get(meta.get("group_id"))
DAY = timedelta(days=1)


def space(f):
    region, sec = f.get("region_id"), f.get("security")
    if region == 10000070:
        return "Pochven"
    if 31000000 <= f["system_id"] < 32000000:
        return "Wormhole"
    if sec is None:
        return "Unknown"
    return "Highsec" if sec >= .45 else "Lowsec" if sec > 0 else "Nullsec"


def compact(facts, types, kind, eid, structure_groups):
    """Retain only organization pilots for fleet counts. Outside hulls never inflate them."""
    field = kind + "_id"
    for f in facts:
        if f["npc_only"]:
            continue
        victim = f["victim"]
        loss = victim.get(field) == eid
        ours = [p for p in f["attackers"] if p.get(field)==eid]
        kill = bool(ours) and not loss
        if not kill and not loss:
            continue
        others = {p[field] for p in f["attackers"] if p.get(field) and p[field]!=eid and p.get("character_id")}
        enemy = {victim[field]} if kill and victim.get(field) else set()
        pilots = set()
        smart = False
        for p in [*ours, *([victim] if loss else [])]:
            tid = p.get("ship_type_id")
            group = types.get(tid,{}).get("group_id")
            if p.get("character_id") and group != 29 and group not in structure_groups:
                pilots.add((p["character_id"],tid or 0))
            smart |= bool(p.get("smartbomb"))
        hull = victim.get("ship_type_id")
        group = types.get(hull,{}).get("group_id")
        partners = others if kill else set()
        support = {p[field] for p in f["attackers"] if p.get(field) in partners and
                   capital(types.get(p.get("ship_type_id"),{}))}
        yield dict(id=f["id"], at=f["time"].isoformat(), sid=f["system_id"], system=f["system_name"],
                   region=f.get("region_name") or "Unknown", space=space(f), loss=loss, isk=f.get("isk"),
                   pilots=sorted(pilots), partners=sorted(partners), enemies=sorted(others if loss else enemy),
                   support=sorted(support), victim=hull, structure=group in structure_groups,
                   unknown_target=group is None,
                   smart=smart, internal=loss and bool(ours))


def reconstruct(events, gates, types):
    active = []
    for e in events:
        at, sid = e["time"], e["sid"]
        pilots = {pid for pid, _ in e["pilots"]}
        enemies = set(e["enemies"])
        best = None
        score = None
        keep = []
        for b in active:
            gap = at-b["end"]
            if gap > timedelta(minutes=30) or at-b["start"] > timedelta(hours=6):
                yield finish(b, types)
                continue
            keep.append(b)
            same = sid == b["last"]
            common = len(pilots & b["pilots"])
            opposition = len(enemies & b["enemies"])
            if same:
                if not common and not opposition:
                    continue
            elif (b["last"],sid) not in gates or gap>timedelta(minutes=10) or common<2:
                continue
            rank = (common, opposition, same, b["end"])
            if score is None or rank>score:
                score, best = rank, b
        active = keep
        if best is None:
            best = dict(start=at, pilots=set(), enemies=set(), events=[])
            active.append(best)
        best.update(end=at,last=sid)
        best["pilots"].update(pilots)
        best["enemies"].update(enemies)
        best["events"].append(e)
    for b in active:
        yield finish(b, types)


def finish(b, types):
    events = b["events"]
    # One best-supported hull per pilot. Repeated kills and reships cannot inflate fleet size.
    votes = defaultdict(Counter)
    caps = set()
    first_cap = None
    for e in events:
        for pid, tid in e["pilots"]:
            cap = capital(types.get(tid,{}))
            if cap:
                caps.add(cap)
                first_cap = first_cap or e["time"]
            if tid:
                votes[pid][tid]+=1
    hulls = Counter(min(v, key=lambda t:(-v[t],t)) for v in votes.values())
    line = Counter({t:c for t,c in hulls.items() if types.get(t,{}).get("group_id") not in SUPPORT})
    main = min(line,key=lambda t:(-line[t],t)) if line else None
    if main and line[main]*2 > sum(line.values()):
        label = types.get(main,{}).get("name") or f"Type {main}"
    else:
        label = "Mixed hulls" if hulls else "Unidentified"
    if len(b["pilots"]) < 2:
        label = "Single pilot" if b["pilots"] else "Unidentified"
    b.update(hulls=hulls, label=label, caps=caps, size=len(b["pilots"]),
             escalation=int((first_cap-b["start"]).total_seconds()//60) if first_cap else None,
             partners={p for e in events for p in e["partners"]},
             support={p for e in events for p in e["support"]},
             structures={e["victim"] for e in events if e["structure"] and not e["loss"]})
    return b


def metrics(events, fights, days):
    kills = [e for e in events if not e["loss"]]
    losses = [e for e in events if e["loss"]]
    def amount(rows):
        values = [e["isk"] for e in rows if e["isk"] is not None]
        return round(sum(values),2) if values or not rows else None
    destroyed, lost = amount(kills), amount(losses)
    missing = sum(e["isk"] is None for e in events)
    fleets = [b for b in fights if b["size"]>=2]
    return dict(days=days, kills=len(kills), losses=len(losses), destroyed=destroyed, lost=lost, missing=missing,
                efficiency=round(100*destroyed/(destroyed+lost),1) if not missing and destroyed+lost else None,
                engagements=len(fights), fleets=len(fleets), median=median(b["size"] for b in fleets) if fleets else None,
                capitals=sum(bool(b["caps"]) for b in fights), structures=sum(e["structure"] for e in kills),
                structures_lost=sum(e["structure"] for e in losses), smartbombs=sum(e["smart"] for e in kills),
                internal=sum(e["internal"] for e in losses))


def rank(values, limit=8):
    counts = Counter(values)
    return [{"name":k,"count":counts[k]} for k in sorted(counts, key=lambda k:(-counts[k],k))[:limit]]


def analyze(events, types, gates, end, checked):
    def hull(tid):
        meta = types.get(tid,{})
        return dict(id=tid,name=meta.get("name") or (f"Type {tid}" if tid else "Unknown"),
                    role=ROLES.get(meta.get("group_id"),meta.get("group_name") or "Other"))
    for e in events:
        e["time"] = utc(e["at"])
    events.sort(key=lambda e:(e["time"],e["id"]))
    battles = sorted(reconstruct(events,gates,types),key=lambda b:b["start"])
    def sample(days, offset=0):
        start, stop = end-DAY*(days+offset), end-DAY*offset
        rows = [e for e in events if start<=e["time"]<stop]
        bs = [b for b in battles if start<=b["start"]<stop]
        data = metrics(rows,bs,days)
        data.update(start=start.isoformat(),end=stop.isoformat(),systems=rank((e["system"] for e in rows),3),
                    leading=rank((b["label"] for b in bs if b["size"]>=2),3))
        return data
    windows = [sample(n) for n in (180,90,60,30)]
    periods = [sample(30,n) for n in (150,120,90,60,30,0)]
    fleets = [b for b in battles if b["size"]>=2]
    groups = defaultdict(list)
    pairs = Counter()
    for b in fleets:
        groups[b["label"]].append(b)
        # Limit pair combinations in giant mixed battles, never their pilot totals.
        pairs.update(combinations(sorted(t for t,_ in b["hulls"].most_common(24)),2))
    comps = []
    for name, bs in groups.items():
        counts = defaultdict(list)
        for b in bs:
            for tid, count in b["hulls"].items():
                counts[tid].append(count)
        ships = [dict(**hull(t),seen=len(v),typical=median(v),low=min(v),high=max(v))
                 for t,v in sorted(counts.items(),key=lambda kv:(-len(kv[1]),-sum(kv[1]),kv[0]))[:12]]
        def count(a,z=0):
            return sum(end-DAY*a<=b["start"]<end-DAY*z for b in bs)
        total = [count(d) for d in (180,90,60,30)]
        series = [count(n,n-30) for n in (180,150,120,90,60,30)]
        shares = [round(100*n/w["fleets"],1) if w["fleets"] else None for n,w in zip(total,windows)]
        prev, recent = periods[-2:]
        trend = "Insufficient evidence"
        if checked and min(prev["fleets"],recent["fleets"])>=5 and sum(series[-2:])>=3:
            delta = series[-1]/recent["fleets"] - series[-2]/prev["fleets"]
            trend = "Increasing" if delta>=.1 else "Declining" if delta<=-.1 else "Steady"
        if name in ("Mixed hulls","Unidentified"):
            trend = "Unclassified"
        comps.append(dict(name=name,counts=total,shares=shares,series=series,trend=trend,ships=ships,
            median=median(b["size"] for b in bs),first=bs[0]["start"].isoformat(),last=bs[-1]["end"].isoformat(),
            evidence=[b["events"][0]["id"] for b in bs[-5:][::-1]]))
    comps.sort(key=lambda c:(-c["counts"][0],c["name"]))
    # Keep emerging and disappearing hulls visible alongside historical leaders.
    leaders = comps[:8]+sorted(comps[8:],key=lambda c:-sum(c["series"][-2:]))[:8]
    def detail(b):
        rows = b["events"]
        return dict(start=b["start"].isoformat(),end=b["end"].isoformat(),systems=list(dict.fromkeys(e["system"] for e in rows)),
            system_id=rows[0]["sid"],name=b["label"],size=b["size"],capitals=sorted(b["caps"]),
            capital_delay=b["escalation"],structure=any(e["structure"] for e in rows),
            evidence=[e["id"] for e in rows[:40]], stats=metrics(rows,[b],0),
            timeline=[dict(at=e["at"],system=e["system"],id=e["id"],loss=e["loss"],
                           hull=hull(e["victim"])["name"],isk=e["isk"]) for e in rows[:40]],
            confidence="Single record" if len(rows)==1 else "Repeated contacts" if len(rows)<5 else "Sustained contact",
            ships=[dict(**hull(t),count=c) for t,c in b["hulls"].most_common(20)],
            partners=sorted(b["partners"])[:10],enemies=sorted(b["enemies"])[:10])
    def orgs(key):
        return [dict(id=r["name"],count=r["count"]) for r in rank(p for b in battles for p in b[key])]
    areas = rank(e["system"] for e in events)
    for area in areas:
        rows = [e for e in events if e["system"]==area["name"]]
        area.update(region=rows[0]["region"],space=rows[0]["space"],hours=[sum(e["time"].hour==h for e in rows) for h in range(24)])
    sizes = [{"name":name,"count":sum(lo<=b["size"]<=hi for b in battles)}
             for name,lo,hi in [("Unknown",0,0),("1",1,1),("2–5",2,5),("6–15",6,15),("16–50",16,50),("51+",51,10**9)]]
    totals = windows[0]
    structure_fights = [b for b in battles if b["structures"]]
    structure_targets = rank(enemy for b in structure_fights for e in b["events"]
                             if e["structure"] and not e["loss"] for enemy in e["enemies"])
    delayed = [b["escalation"] for b in battles if b["escalation"] and b["escalation"]>0]
    summary = []
    if events:
        summary.append(f'{len(events):,} killmails suggest {len(battles):,} engagements, with the most activity in {areas[0]["name"]} ({areas[0]["count"]:,} killmails).')
        if fleets:
            summary.append(f'The median observed group had {totals["median"]:g} pilots.')
        if leaders and leaders[0]["counts"][0]>=2 and leaders[0]["name"] not in ("Unidentified","Mixed hulls"):
            first = leaders[0]
            summary.append(f'{first["name"]} led {first["counts"][0]} of {len(fleets)} multi-pilot fights.')
        for c in [c for c in leaders if c["trend"] in ("Increasing","Declining")][:3]:
            direction = "rose" if c["trend"]=="Increasing" else "fell"
            summary.append(f'The share of groups led by {c["name"]} {direction} from {100*c["series"][-2]/periods[-2]["fleets"]:.0f}% to {c["shares"][-1]:.0f}% over the last two 30-day periods.')
        if checked and periods[-1]["systems"] and periods[-2]["systems"]:
            previous, current = (p["systems"][0] for p in periods[-2:])
            if previous["name"]!=current["name"] and min(previous["count"],current["count"])>=5:
                summary.append(f'The busiest system shifted from {previous["name"]} to {current["name"]}.')
        summary.append(f'The last 30 days show {windows[-1]["structures"]} structure kills and {windows[-1]["capitals"]} engagements with capitals.')
    else:
        summary.append("No retained PvP evidence for these dates. Activity is unknown.")
    return dict(summary=summary, windows=windows, periods=periods, compositions=leaders,
        unknown_targets=sum(e["unknown_target"] for e in events),
        structure_fights=len(structure_fights), structure_capitals=sum(bool(b["caps"]) for b in structure_fights),
        structure_groups=rank(b["label"] for b in structure_fights),
        structure_targets=[dict(id=r["name"],count=r["count"]) for r in structure_targets],
        capital_systems=rank(b["events"][0]["system"] for b in battles if b["caps"]),
        delayed_capitals=len(delayed), median_delay=median(delayed) if delayed else None,
        pairs=[dict(a=hull(a)["name"],b=hull(b)["name"],count=n) for (a,b),n in pairs.most_common(12) if n>=2],
        areas=areas, sizes=sizes, regions=rank(e["region"] for e in events),space=rank(e["space"] for e in events),
        weekdays=rank(e["time"].strftime("%A") for e in events), hours=rank(e["time"].hour for e in events),
        capitals=rank(c for b in battles for c in b["caps"]),
        capital_hours=rank(b["start"].hour for b in battles if b["caps"]),
        structure_hours=rank(e["time"].hour for e in events if e["structure"]),
        targets=rank(hull(e["victim"])["name"] for e in events if not e["loss"]),
        structures=rank(hull(e["victim"])["name"] for e in events if e["structure"] and not e["loss"]),
        partners=orgs("partners"), enemies=orgs("enemies"), support=orgs("support"),
        battles=[detail(b) for b in battles[-50:][::-1]])
