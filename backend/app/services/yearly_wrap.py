"""Private annual ledger. A year is a half-open UTC interval, never a rolling lookback."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import case, func, select

from app.models import (
    CharacterFitting, ExchangeTransaction, JourneyShipSegment, MiningOperation,
    MiningOperationParticipant, SkillPlan,
    CharacterWalletJournalEntry as Journal, CombatRecording, EveCharacter, EveContract,
    EveGroup, EveType, Event, EventAttendanceEntry, HyperNetAnalyticsPreference,
    HyperNetOffer, HyperNetParticipation, JourneyTracker, JourneyVisit, Killmail,
    KillmailAttacker, ManufacturingJob, MiningLedgerEntry, MiningSettlement,
    MiningSettlementParticipant, PlanetaryProductionSnapshot, PlexTransaction,
    ResearchProject, ShipOrder, SnapshotMetric, SrpRequest, ZkillEnrichment,
)
from app.services.permissions import effective_permissions
from app.services.research_projects import RESEARCH_ACTIVITY_NAMES


class Sheet:
    def __init__(self, name, pilot_id=None):
        self.name, self.pilot_id = name, pilot_id
        self.sections = {}
        self.unique = defaultdict(set)
        self.months = [Counter() for _ in range(12)]
        self.highlights = {}
        self.hulls = defaultdict(Counter)

    def add(self, group, label, value=1, unit=""):
        if value is None:
            return
        cell = self.sections.setdefault(group, {}).setdefault(label, {"value": 0, "unit": unit})
        cell["value"] += value

    def distinct(self, group, label, value):
        if value is not None:
            self.unique[group, label].add(value)

    def interval(self, group, first, last):
        for key, stamp, compare in [("First record", first, min), ("Last record", last, max)]:
            if stamp is not None:
                day = stamp.date().isoformat() if isinstance(stamp, datetime) else stamp.isoformat()
                cell = self.sections.setdefault(group, {}).setdefault(key, {"value": day, "unit": "date"})
                cell["value"] = compare(day, cell["value"])

    def result(self):
        for (group, label), values in self.unique.items():
            self.add(group, label, len(values))
        for side, hulls in self.hulls.items():
            for name, count in hulls.most_common(5):
                self.add(side, name, count)
        return dict(id=self.pilot_id, name=self.name, sections=self.sections, months=self.months,
                    highlights=self.highlights)


def combat(db, pilots, account, start, end):
    # Character IDs in killmails are public EVE IDs. Use a single row per killmail
    # and fan out to each involved pilot once, even when alts share a target.
    k, a, z = Killmail, KillmailAttacker, ZkillEnrichment
    involved = defaultdict(dict)
    for kid, pid, final in db.execute(select(a.killmail_id, a.character_id, a.final_blow)
            .join(k, k.killmail_id == a.killmail_id)
            .where(a.character_id.in_(pilots), k.killmail_time >= start, k.killmail_time < end)):
        involved[kid][pid] = final or involved[kid].get(pid, False)
    query = (select(k.killmail_id, k.killmail_time, k.victim_character_id, EveType.name,
                    EveType.group_id, EveGroup.category_id, z.estimated_total_value, z.solo,
                    z.raw_enrichment_payload["destroyedValue"].as_string(),
                    z.raw_enrichment_payload["droppedValue"].as_string())
             .outerjoin(EveType, EveType.type_id == k.victim_ship_type_id)
             .outerjoin(EveGroup, EveGroup.group_id == EveType.group_id)
             .outerjoin(z, z.killmail_id == k.killmail_id)
             .where(k.killmail_time >= start, k.killmail_time < end,
                    k.victim_character_id.in_(pilots) |
                    k.killmail_id.in_(select(a.killmail_id).where(a.character_id.in_(pilots)))))
    for kid, when, victim, hull, group, category, total, solo, destroyed, dropped in db.execute(query):
        attackers = involved[kid]
        sides = [(pilots[pid], "kills", final) for pid, final in attackers.items()]
        if attackers:
            sides.append((account, "kills", any(attackers.values())))
        if victim in pilots:
            sides.extend([(pilots[victim], "losses", False), (account, "losses", False)])
        for sheet, side, final in sides:
            section = "Ship " + side
            if category != 6 or group == 29:
                kind = "Capsule" if group == 29 else "Other" if category else "Unclassified"
                sheet.add("Other killmails", kind + " " + side)
                sheet.add("Other killmails", kind + " " + side + " value", total, "ISK")
                continue
            sheet.add(section, "Ships")
            sheet.interval(section, when, when)
            month = sheet.months[when.month - 1]
            month[side] += 1
            sheet.hulls["Most frequent hulls · " + side][hull] += 1
            if side == "kills":
                sheet.add(section, "Final blows", int(final))
                if solo is not None:
                    sheet.add(section, "Solo kills", int(solo))
                if sheet is account:
                    sheet.add(section, "Shared by your pilots", int(len(attackers) > 1))
                    sheet.add(section, "Own pilots as victims", int(victim in pilots))
            if total is None:
                sheet.add(section, "Unpriced mails")
                continue
            sheet.add(section, "Total value", total, "ISK")
            month[side + "_isk"] += total
            if destroyed is not None and dropped is not None:
                destroyed_amount = Decimal(str(destroyed))
                month[side + "_destroyed"] += destroyed_amount
                sheet.add(section, "Destroyed", destroyed_amount, "ISK")
                sheet.add(section, "Dropped", Decimal(str(dropped)), "ISK")
            else:
                sheet.add(section, "Missing value split")
            if side not in sheet.highlights or sheet.highlights[side]["value"] < total:
                sheet.highlights[side] = dict(id=kid, value=total, name=hull, day=when.date().isoformat())


def snapshots(db, ids, wallets, targets, start, end, access):
    # Gauge values are sampled, never summed over time. Partition before rolling
    # up so a long-lived pilot cannot supply another pilot's baseline.
    m = SnapshotMetric
    keys = {}
    if access.get("skills"):
        keys.update({"skill_points.total": ("Skill points", "SP"),
                     "skill_points.unallocated": ("Unallocated", "SP"),
                     "skills.count": ("Skills", ""), "skill_queue.count": ("In queue", "")})
    if access.get("assets"):
        keys.update({"assets.rows": ("Asset stacks", ""), "assets.units": ("Asset units", ""),
                     "blueprints.count": ("Blueprints", ""), "ships.total": ("Hulls", ""),
                     "ships.subcapital_total": ("Subcapitals", "")})
    keys["character_wallet.balance"] = ("Wallet", "ISK")
    dim = []
    if access.get("characters"):
        dim.append("standings.base")
    if access.get("skills"):
        dim.append("skill_points.category")
    series = case((m.metric_key.in_(dim), m.series_key), else_="")
    partition = (m.owner_id, m.metric_key, series)
    order = (m.recorded_at, m.id)
    samples = select(m.owner_id.label("pid"), m.metric_key.label("key"), series.label("series"),
                     m.dimensions_json.label("dims"), m.metric_value.label("amount"),
                     m.recorded_at.label("at"),
                     func.row_number().over(partition_by=partition, order_by=order).label("first"),
                     func.row_number().over(partition_by=partition, order_by=[c.desc() for c in order]).label("last")
                     ).where(m.owner_type == "character", m.owner_id.in_(ids),
                             m.recorded_at >= start, m.recorded_at < end, m.metric_value.is_not(None),
                             m.metric_key.in_([*keys, *dim]),
                             (m.metric_key != "character_wallet.balance") | m.owner_id.in_(wallets),
                             ~m.metric_key.in_(dim) | m.series_key.is_not(None)).subquery()
    query = select(samples).where((samples.c.first == 1) | (samples.c.last == 1))
    pairs = defaultdict(dict)
    for pid, key, series_key, dims, amount, at, first, last in db.execute(query):
        pair = pairs[pid, key, series_key]
        if first == 1:
            pair["first"] = (at, amount)
        if last == 1:
            pair["last"] = (at, amount, dims)
    for (pid, key, _), pair in pairs.items():
        first, opening = pair["first"]
        last, closing, dims = pair["last"]
        for sheet in targets(pid):
            if key == "standings.base":
                sheet.add("Standings", "Series tracked")
                if last > first:
                    sheet.add("Standings", "Improved", int(closing > opening))
                    sheet.add("Standings", "Declined", int(closing < opening))
            elif key == "skill_points.category":
                if last > first and closing != opening:
                    sheet.add("SP change by category", (dims or {}).get("category") or "Other", closing-opening, "SP")
            else:
                label, unit = keys[key]
                sheet.interval("Last observations", first, last)
                sheet.add("Last observations", label, closing, unit)
                if last > first:
                    sheet.add("Observed change", label, closing-opening, unit)

def yearly_wrap(db, user, year, now):
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    end = min(now, datetime(year + 1, 1, 1, tzinfo=timezone.utc))
    access = effective_permissions(user, db)
    chars = db.scalars(select(EveCharacter).where(EveCharacter.owner_user_id == user.id)
                       .order_by(EveCharacter.name, EveCharacter.id)).all()
    by_id = {c.id: Sheet(c.name, c.character_id) for c in chars}
    public = {c.character_id: by_id[c.id] for c in chars}
    ids = list(by_id)
    wallets = [c.id for c in chars if not c.wallet_history_opt_out and not c.sync_opt_out]
    account = Sheet("Account")
    sources = []

    def targets(pid):
        return by_id[pid], account

    def period(column):
        return (column >= start) & (column < end)

    def rows(model, column, *fields, filters=()):
        return db.execute(select(model.character_id, *fields).where(
            model.character_id.in_(ids), period(column), *filters))

    if access.get("killboard"):
        sources.append("Killboard")
        combat(db, public, account, start, end)
    sources.extend(["Snapshots", "Wallet"])
    snapshots(db, ids, wallets, targets, start, end, access)

    j = Journal
    amounts = (select(j.character_id, j.reference_type, func.count(), func.count(j.amount),
                      func.sum(case((j.amount > 0, j.amount), else_=0)),
                      func.sum(case((j.amount < 0, -j.amount), else_=0)),
                      func.min(j.occurred_at), func.max(j.occurred_at))
               .where(j.character_id.in_(wallets), period(j.occurred_at))
               .group_by(j.character_id, j.reference_type))
    for pid, kind, count, priced, income, outgo, first, last in db.execute(amounts):
        for s in targets(pid):
            s.interval("Wallet", first, last)
            s.add("Wallet", "Journal entries", count)
            if count > priced:
                s.add("Wallet", "Entries without amounts", count-priced)
            if not priced:
                continue
            s.add("Wallet", "Inflow", income, "ISK")
            s.add("Wallet", "Outflow", outgo, "ISK")
            s.add("Wallet", "Net flow", income-outgo, "ISK")
            s.add("Journal by type", kind.replace("_", " ").capitalize(), income-outgo, "ISK")
            if kind == "bounty_prizes":
                s.add("Wallet", "Bounty prizes", income, "ISK")
            if kind in ("agent_mission_reward", "agent_mission_time_bonus_reward"):
                s.add("Wallet", "Mission rewards & bonuses", income, "ISK")
            if kind == "market_transaction":
                s.add("Wallet", "Market sales", income, "ISK")
                s.add("Wallet", "Market purchases", outgo, "ISK")

    if access.get("skills"):
        sources.append("Skill plans")
        for pid, in rows(SkillPlan, SkillPlan.created_at, filters=(SkillPlan.owner_user_id == user.id,)):
            for s in targets(pid):
                s.add("Training", "Plans created")
    if access.get("fittings"):
        sources.append("Fittings")
        for pid, hull in rows(CharacterFitting, CharacterFitting.created_at, CharacterFitting.ship_type_id):
            for s in targets(pid):
                s.add("Fittings", "Fits added to EQM")
                s.distinct("Fittings", "Hull types", hull)
    if access.get("mining"):
        sources.append("Mining")
        op = MiningOperationParticipant
        for pid, oid in db.execute(select(op.character_id, op.operation_id)
                .join(MiningOperation, op.operation_id == MiningOperation.id)
                .where(op.character_id.in_(ids), period(MiningOperation.start_at))):
            for s in targets(pid):
                s.distinct("Mining", "Operations", oid)
        m = MiningLedgerEntry
        for pid, day, system, ore, quantity, volume, residue, value in db.execute(
                select(m.character_id, m.mined_date, m.solar_system_id, m.ore_type_id, m.quantity,
                       m.volume, m.residue_volume, m.estimated_price)
                .where(m.character_id.in_(ids), m.mined_date >= start.date(),
                       m.mined_date < datetime(year+1, 1, 1).date(), m.mined_date <= now.date())):
            for s in targets(pid):
                s.interval("Mining", day, day)
                s.distinct("Mining", "Mining days", day)
                s.distinct("Mining", "Systems", system)
                s.distinct("Mining", "Ore types", ore)
                s.add("Mining", "Recovered", volume, "m³")
                s.add("Mining", "Units", quantity)
                s.add("Mining", "Recorded residue", residue, "m³")
                s.add("Mining", "Estimated value", value, "ISK")
        part = MiningSettlementParticipant
        for pid, payout in db.execute(select(part.character_id, part.payout_isk)
                .join(MiningSettlement, part.settlement_id == MiningSettlement.id)
                .where(part.character_id.in_(ids), period(MiningSettlement.finalized_at))):
            for s in targets(pid):
                s.add("Mining", "Finalized payouts", payout, "ISK")

    if access.get("industry"):
        sources.append("Industry")
        p = ResearchProject
        for pid, activity, runs, cost, began in rows(p, p.start_date, p.activity_id, p.runs, p.cost, p.start_date):
            for s in targets(pid):
                s.interval("Industry", began, began)
                s.add("Industry", "Jobs started")
                s.add("Industry", "Runs started", runs)
                s.add("Industry", "Job costs", cost, "ISK")
                s.add("Jobs by activity", RESEARCH_ACTIVITY_NAMES.get(activity, "Other"))
        for pid, count in db.execute(select(p.character_id, func.count()).where(
                p.character_id.in_(ids), period(p.completed_date)).group_by(p.character_id)):
            for s in targets(pid):
                s.add("Industry", "Jobs completed", count)

    if access.get("planetary_industry"):
        sources.append("Planetary industry")
        pi = PlanetaryProductionSnapshot
        for pid, planet, kind, units, volume in db.execute(select(
                pi.character_id, pi.planet_id, pi.source_kind, func.sum(pi.estimated_units_since_previous),
                func.sum(pi.estimated_units_since_previous*pi.unit_volume))
                .where(pi.character_id.in_(ids), period(pi.captured_at))
                .group_by(pi.character_id, pi.planet_id, pi.source_kind)):
            label = "Extracted" if kind == "extractor" else "Factory output"
            for s in targets(pid):
                s.distinct("Planetary industry", "Planets", planet)
                s.add("Planetary industry", label+" units", units)
                s.add("Planetary industry", label+" volume", volume, "m³")

    if access.get("contracts"):
        sources.append("Contracts")
        c = EveContract
        for pid, contract, kind in rows(c, c.date_issued, c.contract_id, c.contract_type,
                filters=(c.owner_user_id == user.id, c.scope_type == "character")):
            for s in targets(pid):
                s.distinct("Contracts", "Personal records issued", contract)
                s.distinct("Contracts", kind.replace("_", " ").capitalize(), contract)

    if access.get("navigation"):
        sources.extend(["Journey", "Combat logs"])
        v, t = JourneyVisit, JourneyTracker
        for pid, system, first, last, visits in db.execute(
                select(t.character_id, v.system_id, func.min(v.first_seen_at), func.max(v.first_seen_at), func.count())
                .join(t, t.id == v.tracker_id).where(t.user_id == user.id, t.character_id.in_(ids),
                    period(v.first_seen_at)).group_by(t.character_id, v.system_id)):
            for s in targets(pid):
                s.interval("Journey", first, last)
                s.distinct("Journey", "Systems visited", system)
                s.add("Journey", "Visits", visits)
        seg = JourneyShipSegment
        for pid, hull in db.execute(select(t.character_id, seg.ship_type_id).select_from(seg)
                .join(v, v.id == seg.visit_id).join(t, t.id == v.tracker_id)
                .where(t.user_id == user.id, t.character_id.in_(ids), period(seg.first_seen_at)).distinct()):
            for s in targets(pid):
                s.distinct("Journey", "Ship types flown", hull)
        log = CombatRecording
        for pid, dealt, taken, outgoing, incoming in rows(log, log.first_at, log.dealt, log.taken,
                log.hits_out, log.hits_in, filters=(log.user_id == user.id,)):
            for s in targets(pid):
                s.add("Combat logs", "Recordings")
                s.add("Combat logs", "Damage dealt", dealt)
                s.add("Combat logs", "Damage taken", taken)
                s.add("Combat logs", "Hits dealt", outgoing)
                s.add("Combat logs", "Hits taken", incoming)

    if access.get("calendar_events"):
        sources.append("Events")
        e = EventAttendanceEntry
        for pid, eid in db.execute(select(e.character_id, e.event_id).join(Event, Event.id == e.event_id)
                .where(e.character_id.in_(ids), e.attendance_status == "attended",
                       (e.linked_user_id == user.id) | e.linked_user_id.is_(None), period(Event.start_at))):
            for s in targets(pid):
                s.distinct("Events", "Events attended", eid)
    if access.get("srp"):
        sources.append("SRP")
        request = SrpRequest
        for when, amount, label in [(request.submitted_at, request.requested_reimbursement_amount, "Submitted"),
                                    (request.paid_at, request.paid_reimbursement_amount, "Paid")]:
            for pid, value in rows(request, when, amount, filters=(request.requesting_user_id == user.id,)):
                for s in targets(pid):
                    s.add("SRP", label+" claims")
                    s.add("SRP", label+" value", value, "ISK")

    if access.get("hypernet"):
        opt = HyperNetAnalyticsPreference
        consent = select(opt.character_id).where(opt.user_id == user.id, opt.enabled.is_(True),
                                                 opt.character_id.in_(ids))
        sources.append("HyperNet (opt-in)")
        o = HyperNetOffer
        for pid, nodes, profit in db.execute(select(o.seller_character_id, o.nodes_sold, o.final_profit)
                .where(o.owner_user_id == user.id, o.seller_character_id.in_(consent), period(o.completed_at))):
            for s in targets(pid):
                s.add("HyperNet", "Completed offers")
                s.add("HyperNet", "Nodes sold", nodes)
                s.add("HyperNet", "Recorded profit", profit, "ISK")
        h = HyperNetParticipation
        for pid, spent, won, net in rows(h, h.completed_at, h.total_spent, h.won, h.profit_loss,
                filters=(h.user_id == user.id, h.character_id.in_(consent))):
            for s in targets(pid):
                s.add("HyperNet", "Completed entries")
                s.add("HyperNet", "Wins", int(bool(won)))
                s.add("HyperNet", "Spent", spent, "ISK")
                s.add("HyperNet", "Participation result", net, "ISK")

    if access.get("exchange"):
        sources.append("Exchange")
        x = ExchangeTransaction
        for column, side in [(x.seller_user_id, "Seller"), (x.buyer_user_id, "Buyer")]:
            for status, count in db.execute(select(x.status, func.count())
                    .where(column == user.id, period(x.created_at)).group_by(x.status)):
                account.add("Exchange · account only", f"{side} · {status}", count)
    if access.get("plex"):
        sources.append("PLEX")
        p = PlexTransaction
        for kind, units in db.execute(select(p.kind, func.sum(p.quantity)).where(
                p.owner_user_id == user.id, period(p.occurred_at)).group_by(p.kind)):
            account.add("PLEX · account only", kind.replace("_", " ").capitalize(), units, "PLEX")
    if access.get("manufacturing"):
        sources.append("Build orders")
        for quantity in db.scalars(select(ShipOrder.quantity).where(ShipOrder.owner_id == user.id,
                                                                  period(ShipOrder.created))):
            account.add("Build orders · account only", "Orders received")
            account.add("Build orders · account only", "Hulls requested", quantity)
        jobs = db.scalar(select(func.count()).select_from(ManufacturingJob).where(
            ManufacturingJob.created_by_user_id == user.id, period(ManufacturingJob.created_at)))
        if jobs:
            account.add("Build orders · account only", "Ledger jobs created", jobs)

    return dict(year=year, generated_at=now, sources=sources, account=account.result(),
                pilots=[p.result() for p in by_id.values()])
