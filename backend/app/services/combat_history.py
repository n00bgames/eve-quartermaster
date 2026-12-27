"""Archive EQMCom v1 damage events. Resolve context only from this owner's sampled history."""
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Literal
from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, StrictBool, model_validator
from sqlalchemy import select
from sqlalchemy.orm import undefer

from app.domain.intel import utc
from app.models import CombatRecording, EveCharacter, EveSystem, EveType
from app.models.journey import JourneyShipSegment, JourneyTracker, JourneyVisit


class Event(BaseModel, extra="forbid"):
    Line: int = Field(strict=True, gt=0, le=2147483647)
    At: AwareDatetime


class Hit(Event):
    Amount: int = Field(strict=True, gt=0, le=2147483647)
    Outgoing: StrictBool
    SystemName: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9 -]+$")


# Ignore the client's calculated totals. Only validated event fields enter the archive.
class PilotLog(BaseModel):
    Listener: str = Field(min_length=1, max_length=100)
    Start: AwareDatetime
    Last: AwareDatetime
    Damage: list[Hit] = Field(max_length=80000)
    Other: list[Event] = Field(default_factory=list, max_length=80000)


class TravelEvent(BaseModel):
    At: AwareDatetime
    Kind: Literal["Undock", "Jump", "Dock"]
    Line: int | None = Field(default=None, strict=True, gt=0, le=2147483647)
    From: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9 -]*$")
    To: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9 -]*$")


class TravelTrip(BaseModel):
    Events: list[TravelEvent] = Field(min_length=1, max_length=5000)


class TravelLog(BaseModel):
    Trips: list[TravelTrip] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def bounded(self):
        if sum(len(t.Events) for t in self.Trips) > 5000:
            raise ValueError("Choose a recording with at most 5,000 travel events.")
        return self


class Recording(BaseModel):
    Schema: Literal["eqmcom.combat.v1"]
    StartedUtc: AwareDatetime
    SavedUtc: AwareDatetime
    State: Literal["Stopped","Recording","Interrupted"]
    IncompleteLastLine: StrictBool
    Pilot: PilotLog
    Hauling: TravelLog | None = None

    @model_validator(mode="after")
    def has_activity(self):
        if not self.Pilot.Damage and not self.Hauling:
            raise ValueError("Recording has no damage or travel events.")
        return self


class Labels(BaseModel, extra="forbid"):
    operation: str = Field(max_length=80)
    activity: str = Field(max_length=40)


def scoped(uid):
    return (select(CombatRecording, EveCharacter.name)
            .join(EveCharacter, CombatRecording.character_id == EveCharacter.id)
            .where(CombatRecording.user_id == uid, EveCharacter.owner_user_id == uid,
                   CombatRecording.eve_id == EveCharacter.character_id))


def get(db, uid, rid):
    result = db.execute(scoped(uid).where(CombatRecording.id == rid)).first()
    if not result:
        raise HTTPException(404, "Recording not found")
    return result


def travel_data(body, used):
    """Derive leg and trip times from raw events, never from recorder totals."""
    if not body.Hauling:
        return None, None
    trips = []
    previous = None
    jumps = completed = duration = 0
    for trip in body.Hauling.Trips:
        events = []
        for index, e in enumerate(trip.Events):
            if (e.At.microsecond or not body.Pilot.Start <= e.At <= max(body.Pilot.Last, body.SavedUtc)
                    or (previous and e.At < previous.At) or e.Line in used
                    or (e.Kind == "Jump" and (not e.Line or not e.From or not e.To or e.From == e.To))
                    or (e.Kind != "Jump" and e.From is not None)
                    or (e.Kind == "Undock" and index != 0)
                    or (e.Kind == "Dock" and (index == 0 or index != len(trip.Events)-1))
                    or (index == 0 and e.Kind == "Jump" and previous and previous.Kind != "Dock")):
                raise HTTPException(422, "Invalid travel event, time, or trip boundary.")
            if e.Line is not None:
                used.add(e.Line)
            gap = bool(index and e.From and previous.To and previous.To.casefold() != e.From.casefold())
            leg = int((e.At - previous.At).total_seconds()) if index and not gap else None
            events.append(dict(at=int(e.At.timestamp()), kind=e.Kind, line=e.Line,
                               origin=e.From, destination=e.To, leg=leg, gap=gap))
            previous = e
        seconds = None
        if events[0]["kind"] == "Undock" and events[-1]["kind"] == "Dock":
            seconds = events[-1]["at"] - events[0]["at"]
            duration += seconds
            completed += 1
        count = sum(e["kind"] == "Jump" for e in events)
        jumps += count
        trips.append(dict(events=events, jumps=count, seconds=seconds))
    return trips, dict(jumps=jumps, trips=len(trips), completed=completed,
                       seconds=duration if completed else None,
                       first=trips[0]["events"][0]["at"], last=trips[-1]["events"][-1]["at"])


def assemble(body, pilot):
    log = body.Pilot
    if log.Listener.strip().casefold() != pilot.name.casefold():
        raise HTTPException(403, "Select the linked pilot named in this recording.")
    if body.SavedUtc < body.StartedUtc or log.Last < log.Start or log.Start.year < 2003:
        raise HTTPException(422, "Invalid recording time range.")
    used = set()
    for hit in (*log.Damage, *log.Other):
        if hit.Line in used or not log.Start <= hit.At <= log.Last or hit.At.microsecond:
            raise HTTPException(422, "Repeated line number or invalid event time.")
        used.add(hit.Line)
    events = sorted((int(h.At.timestamp()), h.Line, h.Amount, h.Outgoing, h.SystemName) for h in log.Damage)
    trips, stats = travel_data(body, used)
    # Preserve the original damage fingerprint so later imports can add missing routes.
    identity = [e[:4] for e in events] if events else ["hauling", trips]
    fingerprint = sha256(json.dumps([log.Start.timestamp(), identity]).encode()).hexdigest()
    return events, fingerprint, trips, stats


def save(db, uid, pilot, body, source):
    events, fingerprint, trips, stats = assemble(body, pilot)
    # Serialize overlapping checkpoint imports for the same linked character.
    locked = db.scalar(select(EveCharacter.id).where(EveCharacter.id == pilot.id,
        EveCharacter.owner_user_id == uid, EveCharacter.character_id == pilot.character_id).with_for_update())
    if not locked:
        raise HTTPException(404, "Linked character not found")
    first = datetime.fromtimestamp(events[0][0] if events else stats["first"], timezone.utc)
    last = datetime.fromtimestamp(events[-1][0] if events else stats["last"], timezone.utc)
    same_log = select(CombatRecording).where(CombatRecording.user_id == uid,
        CombatRecording.character_id == pilot.id, CombatRecording.log_start == body.Pilot.Start)
    prior = db.scalar(same_log.where(CombatRecording.fingerprint == fingerprint))
    if trips and (not prior or not prior.haul_summary):
        # Earlier rows can include trips already sent by another recording of this log.
        def identifiers(data):
            return {("line", e["line"]) if e["line"] else (e["kind"], e["at"])
                    for t in data for e in t["events"]}
        markers = identifiers(trips)
        for other in db.scalars(same_log.where(CombatRecording.haul_summary.is_not(None))):
            if (other.haul_summary["last"] >= stats["first"] and other.haul_summary["first"] <= stats["last"]
                    and identifiers(other.hauling) & markers):
                raise HTTPException(409, "Overlapping hauling trips. Review the saved recording first.")
    if prior:
        added = bool(trips and not prior.haul_summary)
        if trips and prior.haul_summary and prior.hauling != trips:
            raise HTTPException(409, "This combat recording already has different trips.")
        if added:
            prior.hauling, prior.haul_summary = trips, stats
            prior.activity = prior.activity or "Hauling"
        if prior.partial and body.State == "Stopped" and not body.IncompleteLastLine:
            prior.partial = False
        db.commit()
        return {"id":prior.id,"duplicate":not added,"hauling_saved":bool(trips)}
    lines = {e[1] for e in events}
    for other in db.scalars(same_log.options(undefer(CombatRecording.events)).where(
            CombatRecording.last_at >= first, CombatRecording.first_at <= last)):
        if any(e[1] in lines for e in other.events):
            raise HTTPException(409, "Overlapping recording. Review the saved session before replacing it.")
    outgoing = [e[2] for e in events if e[3]]
    incoming = [e[2] for e in events if not e[3]]
    row = CombatRecording(user_id=uid, character_id=pilot.id, eve_id=pilot.character_id,
        log_start=body.Pilot.Start, fingerprint=fingerprint, first_at=first, last_at=last,
        partial=body.State!="Stopped" or body.IncompleteLastLine, source=source, events=events,
        hauling=trips, haul_summary=stats, activity="Hauling" if trips else "",
        dealt=sum(outgoing), taken=sum(incoming), hits_out=len(outgoing), hits_in=len(incoming),
        largest_out=max(outgoing,default=0), largest_in=max(incoming,default=0), other=len(body.Pilot.Other))
    db.add(row)
    db.flush()
    rid = row.id
    db.commit()
    return {"id":rid,"duplicate":False,"hauling_saved":bool(trips)}


def summary(row, name):
    span = 1 + int((utc(row.last_at)-utc(row.first_at)).total_seconds()) if row.hits_in or row.hits_out else 0
    return dict(id=row.id, pilot=name, eve_id=row.eve_id, character_id=row.character_id,
        first=utc(row.first_at), last=utc(row.last_at), span=span, source=row.source, partial=row.partial,
        operation=row.operation, activity=row.activity, dealt=row.dealt, taken=row.taken, hauling=row.haul_summary,
        dps=row.dealt/span if span>1 else None, hits_out=row.hits_out, hits_in=row.hits_in,
        largest_out=row.largest_out, largest_in=row.largest_in, other=row.other)


def lookup(intervals):
    # Never carry the previous sample across a gap, ship swap or system transition.
    starts = [utc(item.first_seen_at).timestamp() for item in intervals]
    ends = [utc(item.last_seen_at).timestamp() for item in intervals]

    def covering(second):
        i = bisect_right(starts, second)-1
        if i < 0 or ends[i] < second or (i and ends[i-1] >= second):
            return None
        return intervals[i]
    return covering


def breakdown(db, row, offset, systems=None):
    if not row.hits_in and not row.hits_out:
        return dict(segments=[], hits=[], offset=offset)
    visits = db.scalars(select(JourneyVisit).join(JourneyTracker).where(
        JourneyTracker.user_id==row.user_id, JourneyTracker.character_id==row.character_id,
        JourneyVisit.first_seen_at<=row.last_at, JourneyVisit.last_seen_at>=row.first_at)
        .order_by(JourneyVisit.first_seen_at)).all()
    visit_at = lookup(visits)
    ships = defaultdict(list)
    for ship in db.scalars(select(JourneyShipSegment).join(JourneyVisit).join(JourneyTracker).where(
            JourneyTracker.user_id==row.user_id, JourneyTracker.character_id==row.character_id,
            JourneyShipSegment.first_seen_at<=row.last_at, JourneyShipSegment.last_seen_at>=row.first_at)
            .order_by(JourneyShipSegment.first_seen_at)):
        ships[ship.visit_id].append(ship)
    ship_at = {key:lookup(value) for key,value in ships.items()}
    types = {s.ship_type_id for items in ships.values() for s in items}
    hulls = dict(db.execute(select(EveType.type_id,EveType.name).where(EveType.type_id.in_(types))).all())
    if systems is None:
        systems = dict(db.execute(select(EveSystem.system_id,EveSystem.name)).all())
    valid = set(systems.values())
    # Report contiguous runs separately, even when a pilot revisits the same system.
    segments, hits = [], []
    interval = None
    for index,(second,line,amount,out,hint) in enumerate(row.events):
        visit = visit_at(second)
        ship = ship_at[visit.id](second) if visit and visit.id in ship_at else None
        hull = hulls.get(ship.ship_type_id, f"Type {ship.ship_type_id}") if ship else None
        if visit:
            system, source = systems.get(visit.system_id, f"System {visit.system_id}"), "ESI"
        elif hint and hint in valid:
            system, source = hint, "Recorder"
        else:
            system, source = None, "Unknown"
        context = dict(system=system, source=source, ship=hull)
        key = (visit.id if visit else None, ship.id if ship else None, system)
        if interval != key:
            interval = key
            segments.append(dict(**context, first=second, last=second, dealt=0,taken=0,hits=0))
        segment = segments[-1]
        segment["last"] = second
        segment["dealt" if out else "taken"] += amount
        segment["hits"] += 1
        if offset <= index < offset+100:
            hits.append(dict(**context, at=second, line=line, amount=amount, outgoing=out))
    for part in segments:
        span = part["last"]-part["first"]+1
        part["dps"] = part["dealt"]/span if span>1 else None
    return dict(segments=segments, hits=hits, offset=offset)


def compare(db, rows, group):
    """Combine displayed damage spans without double-counting concurrent pilots."""
    groups = defaultdict(list)
    systems = None
    if group != "pilot":
        systems = dict(db.execute(select(EveSystem.system_id,EveSystem.name)).all())
    for row, pilot in rows:
        if not row.hits_in and not row.hits_out:
            continue
        if group == "pilot":
            groups[pilot].append((int(utc(row.first_at).timestamp()), int(utc(row.last_at).timestamp()),
                                  row.dealt, row.taken))
        else:
            for run in breakdown(db, row, -100, systems)["segments"]:
                groups[run[group] or "Unknown"].append((run["first"],run["last"],run["dealt"],run["taken"]))
    results = []
    for label, spans in groups.items():
        end = seconds = dealt = taken = 0
        for first, last, outgoing, incoming in sorted(spans):
            seconds += max(0, last + 1 - max(first, end))
            end = max(end,last + 1)
            dealt += outgoing
            taken += incoming
        results.append(dict(label=label,seconds=seconds,dealt=dealt,taken=taken,dps=dealt/seconds if seconds>1 else None))
    return sorted(results,key=lambda r:(-r["dealt"],r["label"]))
