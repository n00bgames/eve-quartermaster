"""Capability-based intake and an account-private manufacturing queue."""
import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StrictBool, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer

from app.api.auth import get_current_user
from app.api.appearance import normalized_image
from app.db.session import get_db
from app.models import EveGroup, EveType, ManufacturingJob, ManufacturingJobItem, ShipDesk, ShipOrder, User
from app.services import build_planner, ship_invoice, ship_purchases
from app.services.quartermaster_access import oversight_scope
from app.services.ship_job_projects import customer_project, projects, utc
from app.services.permissions import can_view_section, quartermaster_read_only
from app.services.ship_hulls import CAPSULE_GROUP


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/ship-orders", tags=["Industry ship orders"], dependencies=[Depends(private)])
Id = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
ME = Annotated[int, Field(strict=True, ge=0, le=10)]
TE = Annotated[int, Field(strict=True, ge=0, le=20)]
ACTIVE = ("queued", "building", "ready")
JOB_STATUS = {"queued": "draft", "building": "running", "ready": "completed",
              "delivered": "completed", "cancelled": "cancelled"}


class Payload(BaseModel, extra="forbid"):
    pass


class Link(Payload):
    token: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")


class RequestShip(Link):
    product_id: Id
    quantity: int = Field(strict=True, ge=1, le=100)
    requester: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    contact: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


def permitted(user, db):
    return user and not user.deleted_at and can_view_section(user, "industry", db) and not quartermaster_read_only(user, db)


def owner(user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not permitted(user, db):
        raise HTTPException(403, "Industry access required.")
    return user


def planner(user=Depends(owner), db: Session = Depends(get_db)):
    if not can_view_section(user, "manufacturing", db):
        raise HTTPException(403, "Manufacturing access required.")
    return user


def authorize(db, token, lock=False):
    query = select(ShipDesk).where(ShipDesk.token == token, ShipDesk.paused.is_(False))
    desk = db.scalar(query.with_for_update() if lock else query)
    if not desk or not permitted(db.get(User, desk.owner_id), db):
        raise HTTPException(404, "This order link is unavailable.")
    return desk


def ships():
    return (select(EveType.type_id.label("id"), EveType.name, EveGroup.name.label("group"))
            .join(EveGroup, EveGroup.group_id == EveType.group_id)
            .where(EveGroup.category_id == 6, EveGroup.published, EveType.published,
                   EveGroup.group_id != CAPSULE_GROUP, func.lower(EveGroup.name).notin_(["capsule", "capsules"])))


@router.post("/public/catalog")
def catalog(data: Link, db: Session = Depends(get_db)):
    authorize(db, data.token)
    return {"ships": db.execute(ships().order_by(EveType.name)).mappings().all()}


def active(owner_id):
    return select(ShipOrder).where(ShipOrder.owner_id == owner_id, ShipOrder.status.in_(ACTIVE))


def lock_desk(db, user):
    desk = db.scalar(select(ShipDesk).where(ShipDesk.owner_id == user.id).with_for_update())
    if not desk:
        raise HTTPException(404, "Create an order link first.")
    return desk


def tail(db, owner_id):
    position = db.scalar(active(owner_id).with_only_columns(func.max(ShipOrder.position)))
    return (position or 0) + 1


@router.post("/public/request", status_code=201)
def submit(data: RequestShip, db: Session = Depends(get_db)):
    desk = authorize(db, data.token, lock=True)
    now = datetime.now(timezone.utc)
    recent = db.scalar(select(func.count()).select_from(ShipOrder).where(
        ShipOrder.owner_id == desk.owner_id, ShipOrder.created >= now - timedelta(minutes=1)))
    if recent >= 10 or db.scalar(active(desk.owner_id).with_only_columns(func.count(ShipOrder.id))) >= 250:
        raise HTTPException(429, "Intake is busy. Try again later or contact the builder.")
    ship = db.execute(ships().where(EveType.type_id == data.product_id)).one_or_none()
    if not ship:
        raise HTTPException(422, "Choose a published ship from the catalog.")
    reference = secrets.token_hex(6).upper()
    db.add(ShipOrder(owner_id=desk.owner_id, reference=reference, created=now, hull=ship.name,
                     status="queued", position=tail(db, desk.owner_id), **data.model_dump(exclude={"token"})))
    db.commit()
    return {"reference": reference}


def job_info(job):
    if job:
        return {"id": job.id, "token": job.tracking_token, "project_count": len(job.shared_project_ids or [])}


def order_info(row, job):
    values = {key: getattr(row, key) for key in ("id", "reference", "product_id", "hull", "quantity",
              "requester", "contact", "notes", "status", "revision")}
    values["created"] = row.created if row.created.tzinfo else row.created.replace(tzinfo=timezone.utc)
    return {**values, "job": job_info(job)}


def overview(db, user):
    desk = db.get(ShipDesk, user.id)
    orders = []
    can_plan = can_view_section(user, "manufacturing", db)
    if desk:
        query = select(ShipOrder).where(ShipOrder.owner_id == user.id).options(defer(ShipOrder.plan))
        rows = db.scalars(query.where(ShipOrder.status.in_(ACTIVE)).order_by(ShipOrder.position, ShipOrder.id)).all()
        rows += db.scalars(query.where(ShipOrder.status.notin_(ACTIVE)).order_by(ShipOrder.id.desc()).limit(100)).all()
        jobs = {job.ship_order_id: job for job in db.scalars(select(ManufacturingJob).where(
            ManufacturingJob.ship_order_id.in_([row.id for row in rows]),
            ManufacturingJob.created_by_user_id == user.id))} if can_plan else {}
        orders = [order_info(row, jobs.get(row.id)) for row in rows]
    return {"token": desk.token if desk else None, "paused": bool(desk and desk.paused), "orders": orders,
            "can_plan": can_plan}


@router.get("")
def queue(user=Depends(owner), db: Session = Depends(get_db)):
    return overview(db, user)


@router.get("/jobs")
def industry_jobs(user=Depends(planner), db: Session = Depends(get_db)):
    # Include older closed jobs with active links so access can always be revoked.
    query = (select(ShipOrder, ManufacturingJob).join(ManufacturingJob, ManufacturingJob.ship_order_id == ShipOrder.id)
             .options(defer(ShipOrder.plan)).where(ShipOrder.owner_id == user.id,
                 ManufacturingJob.created_by_user_id == user.id,
                 ShipOrder.status.in_(ACTIVE) | ManufacturingJob.tracking_token.is_not(None))
             .order_by(ShipOrder.status.in_(ACTIVE).desc(), ShipOrder.position, ShipOrder.id))
    return [order_info(row, job) for row, job in db.execute(query)]


def linked_job(db, row):
    return db.scalar(select(ManufacturingJob).where(ManufacturingJob.ship_order_id == row.id,
                     ManufacturingJob.created_by_user_id == row.owner_id).execution_options(populate_existing=True))


def tracked_order(db, token):
    pair = db.execute(select(ShipOrder, ManufacturingJob)
        .join(ManufacturingJob, ManufacturingJob.ship_order_id == ShipOrder.id)
        .where(ManufacturingJob.tracking_token == token, ManufacturingJob.created_by_user_id == ShipOrder.owner_id)
        .options(defer(ShipOrder.plan)).execution_options(populate_existing=True)).one_or_none()
    user = db.get(User, pair[0].owner_id, populate_existing=True) if pair else None
    if not permitted(user, db) or not can_view_section(user, "manufacturing", db):
        raise HTTPException(404, "This job link is unavailable.")
    return pair


def component_list(job, *, private_view=False):
    return [{"name": item.item_name, "quantity": int(item.quantity), "completed_at": utc(item.completed_at),
             **({"hull_number": item.hull_number} if item.hull_number else {}),
             **({"type_id": item.item_type_id} if private_view else {})}
            for item in sorted(job.items, key=lambda item: item.item_name.casefold())]


@router.post("/public/tracking")
async def track(data: Link, db: Session = Depends(get_db)):
    row, job = tracked_order(db, data.token)
    details = []
    if job.shared_project_ids:
        scope = await oversight_scope(db, owner_id=row.owner_id, jobs_only=True)
        # Verification may refresh a corporate grant and commit. Recheck the capability afterwards.
        row, job = tracked_order(db, data.token)
        details = [customer_project(p) for p in projects(db, scope, job.shared_project_ids or [])]
    response = {key: getattr(row, key) for key in ("reference", "requester", "hull", "quantity", "status")}
    if details:
        response["projects"] = details
    if job.components_visible:
        response["components"] = component_list(job)
    if job.hull_progress:
        response["hulls"] = job.hull_progress
    if job.customer_invoice and not job.customer_invoice.get("hidden"):
        response["invoice"] = ship_purchases.view(db, job)
    return response


@router.post("/public/purchases/{key}/image")
def customer_purchase_image(key: str, data: Link, db: Session = Depends(get_db)):
    _, job = tracked_order(db, data.token)
    if not job.customer_invoice or job.customer_invoice.get("hidden"):
        raise HTTPException(404, "Screenshot unavailable.")
    return ship_purchases.screenshot(db, job, key)


@router.post("/link/{action}")
def manage(action: Literal["create", "rotate", "pause", "resume"], user=Depends(owner), db: Session = Depends(get_db)):
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    desk = db.scalar(select(ShipDesk).where(ShipDesk.owner_id == user.id).with_for_update())
    if action == "create" and not desk:
        db.add(ShipDesk(owner_id=user.id, token=secrets.token_urlsafe(32)))
    elif not desk:
        raise HTTPException(404, "Create an order link first.")
    elif action == "rotate":
        desk.token = secrets.token_urlsafe(32)
    elif action in ("resume", "pause"):
        desk.paused = action == "pause"
    db.commit()
    return overview(db, user)


class Priority(Payload):
    ids: list[Id] = Field(max_length=250)
    previous: list[Id] = Field(max_length=250)


@router.put("/priority")
def reorder(data: Priority, user=Depends(owner), db: Session = Depends(get_db)):
    lock_desk(db, user)
    rows = db.scalars(active(user.id).order_by(ShipOrder.position, ShipOrder.id)).all()
    if data.previous != [row.id for row in rows] or sorted(data.ids) != sorted(data.previous):
        raise HTTPException(409, "Queue changed. Refresh before reordering.")
    positions = {key: i for i, key in enumerate(data.ids, 1)}
    for row in rows:
        row.position = positions[row.id]
    db.commit()
    return overview(db, user)


def order_for(db, user, order_id, revision=None):
    query = select(ShipOrder).where(ShipOrder.owner_id == user.id, ShipOrder.id == order_id)
    row = db.scalar(query.with_for_update().execution_options(populate_existing=True) if revision else query)
    if not row:
        raise HTTPException(404, "Order unavailable.")
    if revision and revision != row.revision:
        raise HTTPException(409, "This order changed. Reopen it before saving.")
    return row


class Sharing(Payload):
    revision: Id


class ProjectSelection(Sharing):
    ids: list[Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,18}$")]] = Field(max_length=250)


def planned_order(db, user, order_id, revision=None):
    row = order_for(db, user, order_id, revision)
    job = linked_job(db, row)
    if not job:
        raise HTTPException(409, "Save the plan before sharing this job.")
    return row, job


class CheckComponent(Sharing):
    type_id: Id
    complete: StrictBool
    hull_number: Id | None = None


class HullStatus(Sharing):
    hull_number: Id
    stage: Literal["queued", "building", "ready", "delivered"]


class ChecklistVisibility(Sharing):
    visible: StrictBool


def checklist(row, job):
    return {"revision": row.revision, "visible": job.components_visible,
            "hulls": job.hull_progress,
            "components": component_list(job, private_view=True)}


@router.get("/{order_id}/components")
def components(order_id: int, user=Depends(planner), db: Session = Depends(get_db)):
    return checklist(*planned_order(db, user, order_id))


@router.put("/{order_id}/components")
def update_components(order_id: int, data: CheckComponent | ChecklistVisibility | HullStatus,
                      user=Depends(planner), db: Session = Depends(get_db)):
    row, job = planned_order(db, user, order_id, data.revision)
    if isinstance(data, ChecklistVisibility):
        job.components_visible = data.visible
    elif isinstance(data, HullStatus):
        progress = list(job.hull_progress or [])
        if data.hull_number > len(progress):
            raise HTTPException(404, "This build is unavailable.")
        if progress[data.hull_number - 1]["stage"] != data.stage:
            progress[data.hull_number - 1] = {"stage": data.stage, "updated": datetime.now(timezone.utc).isoformat()}
            job.hull_progress = progress
    else:
        item = next((item for item in job.items if item.item_type_id == data.type_id
                     and item.hull_number == data.hull_number), None)
        if not item:
            raise HTTPException(404, "Component is not part of this saved job.")
        if data.complete:
            if item.completed_at is None:
                item.completed_at = datetime.now(timezone.utc)
            if job.components_visible is None:
                job.components_visible = True
        else:
            item.completed_at = None
    row.revision += 1
    db.flush()
    result = checklist(row, job)
    db.commit()
    return result


@router.get("/{order_id}/projects")
async def available_projects(order_id: int, user=Depends(planner), db: Session = Depends(get_db)):
    row, job = planned_order(db, user, order_id)
    scope = await oversight_scope(db, owner_id=user.id, jobs_only=True)
    selected = set(job.shared_project_ids or [])
    rows = projects(db, scope, selected, picker=True)
    return {"revision": row.revision, "warnings": scope.warnings,
            "unavailable": len(selected.difference(p.job_id for p in rows)),
            "jobs": [{**customer_project(p), "id": str(p.job_id), "installer": p.installer_name,
                      "selected": p.job_id in selected} for p in rows]}


@router.put("/{order_id}/projects")
async def select_projects(order_id: int, data: ProjectSelection, user=Depends(planner), db: Session = Depends(get_db)):
    planned_order(db, user, order_id)
    ids = [int(key) for key in data.ids]
    if len(ids) != len(set(ids)) or any(key >= 2**63 for key in ids):
        raise HTTPException(422, "Select distinct Industry jobs.")
    scope = await oversight_scope(db, owner_id=user.id, jobs_only=True) if ids else None
    # Take the order lock only after any ESI access checks.
    row, job = planned_order(db, user, order_id, data.revision)
    if ids:
        allowed = {p.job_id for p in projects(db, scope, job.shared_project_ids or [], picker=True)}
        if not set(ids).issubset(allowed):
            raise HTTPException(422, "One or more jobs are unavailable. Refresh the job list.")
    job.shared_project_ids = ids
    row.revision += 1
    db.commit()
    return order_info(row, job)


@router.post("/{order_id}/tracking/{action}")
def sharing(order_id: int, action: Literal["create", "rotate", "revoke"], data: Sharing,
            user=Depends(planner), db: Session = Depends(get_db)):
    row, job = planned_order(db, user, order_id, data.revision)
    if action == "revoke":
        job.tracking_token = None
    elif action == "rotate" or not job.tracking_token:
        job.tracking_token = secrets.token_urlsafe(32)
    row.revision += 1
    db.commit()
    return order_info(row, job)


class Status(Payload):
    status: Literal["queued", "building", "ready", "delivered", "cancelled"]
    revision: Id


@router.put("/{order_id}/status")
def status(order_id: int, data: Status, user=Depends(owner), db: Session = Depends(get_db)):
    lock_desk(db, user)
    row = order_for(db, user, order_id, data.revision)
    if row.status not in ACTIVE and data.status in ACTIVE:
        if db.scalar(active(user.id).with_only_columns(func.count(ShipOrder.id))) >= 250:
            raise HTTPException(409, "The active queue is full.")
        row.position = tail(db, user.id)
    row.status = data.status
    job = linked_job(db, row)
    if job:
        job.status = JOB_STATUS[row.status]
    row.revision += 1
    db.commit()
    return overview(db, user)


@router.get("/types")
def types(q: str = Query(min_length=2, max_length=120), blueprint: bool = False,
          user=Depends(planner), db: Session = Depends(get_db)):
    name, term = func.lower(EveType.name), q.strip().lower()
    if len(term) < 2:
        return []
    query = (select(EveType.type_id.label("id"), EveType.name).join(EveGroup)
             .where(EveType.published, name.contains(term, autoescape=True),
                    EveGroup.category_id == 9 if blueprint else EveGroup.category_id != 9)
             .order_by((name == term).desc(), name.startswith(term, autoescape=True).desc(), name).limit(25))
    return db.execute(query).mappings().all()


class Names(Payload):
    names: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]] = Field(
        min_length=1, max_length=100)


@router.post("/resolve")
def resolve(data: Names, user=Depends(planner), db: Session = Depends(get_db)):
    names = [n.lower() for n in data.names]
    matches = {}
    for key, name in db.execute(select(EveType.type_id, EveType.name).join(EveGroup)
                                .where(EveType.published, EveGroup.category_id != 9,
                                       func.lower(EveType.name).in_(set(names)))):
        matches.setdefault(name.lower(), []).append({"id": key, "name": name})
    for name, key in zip(data.names, names):
        if len(matches.get(key, [])) != 1:
            raise HTTPException(422, f"No unique SDE match for “{name}”. Check the spelling or use search.")
    return [matches[n][0] for n in names]


class Part(Payload):
    id: Id
    quantity: Id


class Recipe(Payload):
    product: Id
    blueprint_id: Id | None = None
    output: Id
    seconds: Id | None = None
    inputs: list[Part] = Field(min_length=1, max_length=150)


class Recipes(Payload):
    manual: list[Recipe] = Field(default_factory=list, max_length=150)


class Copy(Payload):
    runs: Id
    me: ME
    te: TE
    source: Id | None = None


class Build(Payload):
    rootME: ME
    rootTE: TE
    componentME: ME
    componentTE: TE
    modes: dict[int, Literal["build", "buy", "exclude"]] = Field(max_length=2000)
    efficiencies: dict[int, ME] = Field(max_length=2000)
    times: dict[int, TE] = Field(max_length=2000)
    copies: dict[int, list[Copy]] = Field(max_length=150)


class Plan(Build, Recipes):
    other_builds: list[Build] = Field(default_factory=list, max_length=99)
    selected: list[Annotated[str, Field(max_length=150)]] = Field(max_length=5)
    destination: str = Field(max_length=150)


class Save(Payload):
    revision: Id
    plan: Plan
    invoice: ship_invoice.Draft | None = None
    publish_quantities: ship_invoice.Quantities | None = Field(default=None, max_length=2000)
    publish_stock: ship_invoice.Quantities = Field(default_factory=dict, max_length=2000)
    keep_quoted_materials: StrictBool = False


def chain(db, product, manual):
    overrides = {}
    if manual:
        ids = {item.product for item in manual}
        ids.update(line.id for item in manual for line in item.inputs)
        ids.update(item.blueprint_id for item in manual if item.blueprint_id)
        if len(ids) > 2000:
            raise HTTPException(422, "Too many distinct materials.")
        lookup = {r.type_id: r for r in db.execute(select(EveType.type_id, EveType.name, EveGroup.category_id)
                  .join(EveGroup).where(EveType.type_id.in_(ids), EveType.published))}
        if len(lookup) != len(ids):
            raise HTTPException(422, "Choose published names from the SDE.")
        for item in manual:
            bp = lookup.get(item.blueprint_id)
            inputs = {line.id for line in item.inputs}
            if (item.product in overrides or item.product in inputs or len(inputs) != len(item.inputs)
                    or (bp and bp.category_id != 9) or any(lookup[i].category_id == 9 for i in inputs | {item.product})):
                raise HTTPException(422, "Check for duplicate inputs, circular recipes or incorrect blueprint names.")
            overrides[item.product] = {"blueprint_id": item.blueprint_id, "manual": True,
                "blueprint": bp.name if bp else lookup[item.product].name + " · manual recipe",
                "seconds": item.seconds, "output": item.output, "inputs": [line.model_dump() for line in item.inputs]}
    root, items = build_planner.recipe_graph(db, None, product_id=product, overrides=overrides)
    graph = {i["id"]: i["recipe"] for i in items}
    if overrides.keys() - graph.keys():
        raise HTTPException(422, "Remove disconnected custom recipes before changing the parent recipe.")
    seen = set()
    def visit(key, route):
        if key in route or len(route) > 80:
            raise HTTPException(422, "This chain contains a cycle or exceeds 80 levels.")
        if key in seen or not graph[key]:
            return
        for line in graph[key]["inputs"]:
            visit(line["id"], route | {key})
        seen.add(key)
    visit(root, set())
    return root, items


def snapshot(db, user, row, recipes):
    root, items = chain(db, row.product_id, recipes)
    return build_planner.with_inventory(db, user, root, items)


@router.get("/{order_id}/plan")
def load_plan(order_id: int, user=Depends(planner), db: Session = Depends(get_db)):
    row = order_for(db, user, order_id)
    plan = Plan.model_validate(row.plan) if row.plan else None
    job = linked_job(db, row)
    return {"revision": row.revision, "order": order_info(row, job),
            "invoice": job.invoice_draft if job else None, "shared": ship_purchases.view(db, job),
            "plan": row.plan, "data": snapshot(db, user, row, plan.manual if plan else [])}


class Purchase(Sharing):
    entries: list[ship_purchases.PurchaseLine] = Field(max_length=150)
    image: str | None = Field(default=None, min_length=1, max_length=6990508)


def billing_update(db, row, job):
    row.revision += 1
    db.flush()
    result = {"revision": row.revision, "shared": ship_purchases.view(db, job)}
    db.commit()
    return result


@router.post("/{order_id}/purchases")
def add_purchase(order_id: int, data: Purchase, user=Depends(planner), db: Session = Depends(get_db)):
    planned_order(db, user, order_id)
    image = normalized_image(data.image)
    row, job = planned_order(db, user, order_id, data.revision)
    ship_purchases.record(db, job, data.entries, image)
    return billing_update(db, row, job)


@router.get("/{order_id}/purchases/{key}/image")
def purchase_image(order_id: int, key: str, user=Depends(planner), db: Session = Depends(get_db)):
    _, job = planned_order(db, user, order_id)
    return ship_purchases.screenshot(db, job, key)


@router.delete("/{order_id}/purchases/{key}")
def remove_purchase(order_id: int, key: str, data: Sharing, user=Depends(planner), db: Session = Depends(get_db)):
    row, job = planned_order(db, user, order_id, data.revision)
    db.delete(ship_purchases.purchase(db, job, key))
    return billing_update(db, row, job)


@router.put("/{order_id}/invoice/{action}")
def invoice_visibility(order_id: int, action: Literal["hide","show"], data: Sharing,
                       user=Depends(planner), db: Session = Depends(get_db)):
    row, job = planned_order(db, user, order_id, data.revision)
    if not job.customer_invoice:
        raise HTTPException(409, "Share an estimate first.")
    job.customer_invoice = {**job.customer_invoice, "hidden": action == "hide"}
    return billing_update(db, row, job)


@router.post("/{order_id}/chain")
def preview_chain(order_id: int, data: Recipes, user=Depends(planner), db: Session = Depends(get_db)):
    row = order_for(db, user, order_id)
    return snapshot(db, user, row, data.manual)


def save_job(db, row, plan, items):
    by_id = {item["id"]: item for item in items}
    recipe = by_id[row.product_id]["recipe"]
    if not recipe:
        raise HTTPException(422, "Enter a hull recipe before saving a manufacturing job.")
    job = linked_job(db, row)
    if not job:
        job = ManufacturingJob(ship_order_id=row.id, created_by_user_id=row.owner_id,
            output_type_id=row.product_id, output_quantity=row.quantity, status=JOB_STATUS[row.status],
            name=f"{row.reference} · {row.hull}"[:255])
        db.add(job)
    if job.hull_progress and not plan.other_builds:
        raise HTTPException(409, "Reopen the split plan before saving.")
    finished = {(item.hull_number, item.item_type_id, item.quantity): item.completed_at
                for item in job.items if item.completed_at}
    # The ledger records gross hull inputs. The linked plan handles sub-builds and stock.
    splitting = plan.other_builds and not job.hull_progress
    if splitting:
        job.hull_progress = [{"stage": "queued", "updated": None} for _ in range(row.quantity)]
    lines = []
    for number, build in enumerate([plan, *plan.other_builds], 1):
        hull = number if plan.other_builds else None
        inputs = ship_invoice.inputs_for(build, row.product_id, 1 if hull else row.quantity, recipe, hull=True)
        lines.extend(ManufacturingJobItem(category="component" if by_id[key]["recipe"] else "item",
            item_type_id=key, item_name=by_id[key]["name"], quantity=quantity, hull_number=hull,
            completed_at=finished.get((hull, key, quantity))) for key, quantity in inputs.items())
    if splitting and finished:
        # A checked batch covered every hull only when the combined requirement still matches.
        totals = Counter()
        for item in lines:
            totals[item.item_type_id] += item.quantity
        for item in lines:
            item.completed_at = finished.get((None, item.item_type_id, totals[item.item_type_id]))
    job.items = lines
    return job


@router.put("/{order_id}/plan")
def save_plan(order_id: int, data: Save, user=Depends(planner), db: Session = Depends(get_db)):
    row = order_for(db, user, order_id, data.revision)
    builds = [data.plan, *data.plan.other_builds]
    if len(builds) not in (1, row.quantity):
        raise HTTPException(422, "Include one build per ordered hull.")
    sources = [copy.source for build in builds for copies in build.copies.values() for copy in copies if copy.source]
    if len(builds) > 1 and len(set(sources)) != len(sources):
        raise HTTPException(422, "Assign each Industry BPC to only one build.")
    if sum(len(c) for b in builds for c in b.copies.values()) > 500 or len(set(data.plan.selected)) != len(data.plan.selected):
        raise HTTPException(422, "Use distinct stock sources and at most 500 copies.")
    _, items = chain(db, row.product_id, data.plan.manual)
    shared = None
    if data.publish_quantities is not None:
        if not data.invoice:
            raise HTTPException(422, "Include invoice prices before sharing.")
        previous = None
        if data.keep_quoted_materials:
            existing = linked_job(db, row)
            if not existing or not existing.customer_invoice:
                raise HTTPException(409, "Share an estimate before revising its prices.")
            previous = existing.customer_invoice
        stock = build_planner.with_inventory(db, user, row.product_id, items)["stock"] if data.plan.selected and previous is None else []
        shared = ship_invoice.publish(row, data.plan, items, stock, data.invoice,
                                      data.publish_quantities, data.publish_stock, previous=previous)
    job = save_job(db, row, data.plan, items)
    if data.invoice is not None:
        job.invoice_draft = data.invoice.model_dump(mode="json")
    if shared is not None:
        if job.customer_invoice:
            ship_purchases.revise(db, job, shared)
        job.customer_invoice = shared
    row.plan = data.plan.model_dump(mode="json", exclude=set() if data.plan.other_builds else {"other_builds"})
    row.revision += 1
    db.commit()
    return {"revision": row.revision, "job": job_info(job), "shared": ship_purchases.view(db, job)}
