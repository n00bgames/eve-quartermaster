"""Permission-checked delivery adapters; no network calls while holding DB leases."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import logging
import smtplib
import ssl
from uuid import uuid4
from sqlalchemy import and_, exists, or_, select, update
from sqlalchemy.exc import IntegrityError
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.domain.intel import utc
from app.models import AuditEvent, EveCharacter, EveType, Event, EventUserResponse, PrivateMessage, User
from app.models.notification_delivery import NotificationDelivery as Delivery, NotificationPreference as Preference, UndockRule, UndockTracker
from app.services.permissions import can_view_section

SOURCES = {'structure', 'calendar', 'private_message'}
_task = None


def now():
    return datetime.now(timezone.utc)


def reporter_access(user, db):
    return bool(user and not user.deleted_at and can_view_section(user, 'undocked_reporter', db))


def source_access(user, source, db):
    if not user or user.deleted_at:
        return False
    if source == 'undocked':
        return reporter_access(user, db)
    return can_view_section(user, {'structure': 'structures', 'calendar': 'calendar_events', 'private_message': 'profile'}[source], db)


def smtp_ready():
    s = get_settings()
    return bool(s.smtp_host and s.smtp_from)


def email_address(user):
    address = (user.email or '').strip()
    return address if '@' in address and not address.endswith(('.invalid', '@eve.local')) and not any(c in address for c in '\r\n') else None


def preference(db, user_id, source):
    return db.scalar(select(Preference).where(Preference.user_id == user_id, Preference.source == source))


def channels(db, delivery):
    if delivery.source == 'undocked':
        rule = db.get(UndockRule, delivery.source_id, populate_existing=True)
        return (rule.browser, rule.email) if rule and rule.enabled and rule.user_id == delivery.user_id else (False, False)
    pref = preference(db, delivery.user_id, delivery.source)
    return (pref.browser, pref.email) if pref and pref.enabled else (False, False)


def payload(db, delivery, live=True):
    """Resolve the source afresh: stored delivery IDs never grant access."""
    user = db.get(User, delivery.user_id, populate_existing=True)
    if not source_access(user, delivery.source, db):
        return None
    context = delivery.context
    if live and context.get('expires_at') and now() >= utc(datetime.fromisoformat(context['expires_at'])):
        return None
    if delivery.source == 'private_message':
        message = db.get(PrivateMessage, delivery.source_id, populate_existing=True)
        if not message or message.recipient_user_id != user.id or message.recipient_deleted_at:
            return None
        if live and message.is_read:
            return None
        # Keep PM contents out of lock-screen/email previews.
        return {'title': 'New EQM private message', 'body': message.subject[:200], 'url': '/#profile'}
    if delivery.source == 'calendar':
        from app.services.events import event_is_visible
        from app.services.structure_timers import managed_timer
        event = db.get(Event, delivery.source_id, populate_existing=True)
        if not event or managed_timer(event, db) or not event_is_visible(event, user, db):
            return None
        if live and (event.lifecycle_status != 'scheduled' or utc(event.start_at).isoformat() != context['start_at']):
            return None
        pref = preference(db, user.id, 'calendar')
        if live and (not pref or not calendar_interested(db, event, user, pref)):
            return None
        return {'title': f'Upcoming event: {event.title}'[:255],
                'body': f"Starts {utc(event.start_at).strftime('%Y-%m-%d %H:%M UTC')}", 'url': f'/#events/{event.id}'}
    if delivery.source == 'structure':
        from app.models.structure_timer import StructureTimer, StructureTimerDelivery
        from app.services.structure_timers import visible
        original = db.get(StructureTimerDelivery, delivery.source_id, populate_existing=True)
        timer = db.get(StructureTimer, original.timer_id, populate_existing=True) if original else None
        if not original or original.user_id != user.id or not timer or not visible(timer, user, db):
            return None
        if live and (original.dismissed or original.generation != timer.generation):
            return None
        notice = db.get(AuditEvent, original.notice_id)
        if not notice or notice.recipient_user_id != user.id:
            return None
        return {'title': notice.title, 'body': (notice.body or '')[:1000], 'url': '/#structures'}
    if delivery.source == 'undocked':
        character = db.get(EveCharacter, context['character_id'], populate_existing=True)
        if not character or character.owner_user_id != user.id or character.sync_opt_out:
            return None
        if live:
            from app.services.undocked import character_token
            tracker = db.scalar(select(UndockTracker).where(UndockTracker.user_id == user.id, UndockTracker.character_id == character.id))
            if not tracker or not tracker.enabled or tracker.state != 'undocked' or tracker.episode != context['episode'] or not tracker.last_seen_at or (now()-utc(tracker.last_seen_at)).total_seconds() > 120 or not character_token(db, user.id, character.id):
                return None
        ship = db.get(EveType, context['ship_type_id'])
        return {'title': f'{character.name} is still undocked'[:255],
                'body': f"{ship.name if ship else 'Ship '+str(context['ship_type_id'])} · observed undocked for at least {context['minutes']} minutes. Tethered/cloaked ships also count.", 'url': '/#characters'}
    return None


def queue(db, user_id, source, source_id, key, context, browser, email, notice=None):
    if db.scalar(select(Delivery.id).where(Delivery.user_id == user_id, Delivery.source == source, Delivery.delivery_key == key)):
        return None
    try:
        with db.begin_nested():
            d = Delivery(user_id=user_id, source=source, source_id=source_id, delivery_key=key, context=context,
                browser=browser, email_state='pending' if email else 'disabled', attempts=0, created_at=now(), next_attempt_at=now())
            db.add(d); db.flush()
            content = payload(db, d)
            if not content:
                db.delete(d)
                return None
            if source in {'calendar', 'undocked'}:
                notice = AuditEvent(event_kind=source+'_reminder', recipient_user_id=user_id,
                    title=content['title'], body=content['body'], is_read=False)
                db.add(notice); db.flush()
            d.notice_id = notice.id if notice else None
            db.flush()
            return d
    except IntegrityError:
        return None  # The durable key also covers concurrent workers/restarts.


def calendar_interested(db, event, user, pref):
    if pref.calendar_scope == 'visible' or event.created_by_user_id == user.id:
        return True
    return bool(db.scalar(select(EventUserResponse.id).where(EventUserResponse.event_id == event.id,
        EventUserResponse.user_id == user.id, EventUserResponse.status.in_(['going', 'maybe']))))


def collect(db, at):
    """Bounded source scans; opt-in time excludes historical PM/structure floods."""
    from app.models.structure_timer import StructureTimer, StructureTimerDelivery
    from app.models.calendar_import import CalendarImportPreview
    from sqlalchemy import delete
    db.execute(delete(CalendarImportPreview).where(CalendarImportPreview.expires_at < at))
    from app.services.events import event_is_visible
    from app.services.structure_timers import managed_timer
    preferences = db.scalars(select(Preference).where(Preference.enabled.is_(True)).order_by(Preference.id)).all()
    for pref in preferences:
        user = db.get(User, pref.user_id, populate_existing=True)
        if not source_access(user, pref.source, db):
            continue
        if pref.source == 'calendar':
            events = db.scalars(select(Event).where(Event.lifecycle_status == 'scheduled', Event.start_at > at,
                Event.start_at <= at+timedelta(minutes=pref.lead_minutes)).order_by(Event.start_at, Event.id).limit(200)).all()
            for event in events:
                if managed_timer(event, db) or not event_is_visible(event, user, db) or not calendar_interested(db, event, user, pref):
                    continue
                stamp = utc(event.start_at).isoformat()
                queue(db, user.id, 'calendar', event.id, f'{event.id}:{stamp}:{pref.lead_minutes}',
                    {'start_at': stamp, 'expires_at': stamp}, pref.browser, pref.email)
        elif pref.source == 'private_message':
            query = select(PrivateMessage).where(PrivateMessage.recipient_user_id == user.id,
                PrivateMessage.recipient_deleted_at.is_(None), PrivateMessage.is_read.is_(False),
                PrivateMessage.created_at >= max(utc(pref.enabled_since), at-timedelta(days=1)))
            messages = db.scalars(query.where(~exists(select(Delivery.id).where(Delivery.user_id == user.id,
                Delivery.source == 'private_message', Delivery.source_id == PrivateMessage.id))).order_by(PrivateMessage.id).limit(100)).all()
            for message in messages:
                queue(db, user.id, 'private_message', message.id, str(message.id),
                    {'expires_at': (utc(message.created_at)+timedelta(days=1)).isoformat()}, pref.browser, pref.email)
        elif pref.source == 'structure':
            originals = db.execute(select(StructureTimerDelivery, AuditEvent).join(AuditEvent, AuditEvent.id == StructureTimerDelivery.notice_id)
                .where(StructureTimerDelivery.user_id == user.id, AuditEvent.created_at >= max(utc(pref.enabled_since), at-timedelta(days=1)),
                    ~exists(select(Delivery.id).where(Delivery.user_id == user.id, Delivery.source == 'structure', Delivery.source_id == StructureTimerDelivery.id)))
                .order_by(StructureTimerDelivery.id).limit(100)).all()
            for original, notice in originals:
                timer = db.get(StructureTimer, original.timer_id)
                if timer and timer.deadline:
                    queue(db, user.id, 'structure', original.id, str(original.id),
                        {'expires_at': utc(timer.deadline).isoformat()}, pref.browser, pref.email, notice)
    db.commit()


def notice_visible(db, user, notice):
    """Keep private reminders out of the staff audit feed after access changes."""
    if notice.event_kind.startswith("private_calendar_"):
        return bool(notice.recipient_user_id == user.id and can_view_section(user, "calendar_events", db))
    if notice.event_kind == 'structure_timer':
        from app.models.structure_timer import StructureTimer, StructureTimerDelivery
        from app.services.structure_timers import visible
        original = db.scalar(select(StructureTimerDelivery).where(StructureTimerDelivery.notice_id == notice.id))
        timer = db.get(StructureTimer, original.timer_id) if original else None
        return bool(notice.recipient_user_id == user.id and timer and visible(timer, user, db))
    if notice.event_kind in {'undocked_reminder', 'calendar_reminder'}:
        d = db.scalar(select(Delivery).where(Delivery.notice_id == notice.id, Delivery.user_id == user.id))
        return bool(d and payload(db, d, live=False))
    return True


def send_email(address, content):
    s = get_settings()
    if not smtp_ready():
        raise RuntimeError('SMTP unavailable')
    message = EmailMessage()
    message['Subject'] = content['title'].replace('\r', ' ').replace('\n', ' ')[:200]
    message['From'] = s.smtp_from
    message['To'] = address
    message.set_content(content['body']+'\n\nOpen EQM: '+s.frontend_url.rstrip('/')+content['url'])
    context = ssl.create_default_context()
    client = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=10, context=context) if s.smtp_ssl else smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10)
    with client:
        if not s.smtp_ssl:
            client.starttls(context=context)
        if s.smtp_username:
            client.login(s.smtp_username, s.smtp_password)
        client.send_message(message)


async def deliver_email(delivery_id, factory=SessionLocal, send=send_email):
    lease = str(uuid4()); at = now()
    with factory() as db:
        claimed = db.execute(update(Delivery).where(Delivery.id == delivery_id, Delivery.email_state.in_(['pending', 'retry']),
            Delivery.next_attempt_at <= at, or_(Delivery.lease_until.is_(None), Delivery.lease_until <= at))
            .values(lease_token=lease, lease_until=at+timedelta(seconds=90)))
        db.commit()
        if claimed.rowcount != 1:
            return
        d = db.get(Delivery, delivery_id, populate_existing=True)
        content = payload(db, d); user = db.get(User, d.user_id, populate_existing=True)
        address = email_address(user) if user else None
        if not content or not channels(db, d)[1] or not address:
            d.email_state = 'skipped'; d.lease_token = None; d.lease_until = None; db.commit()
            return
        db.commit()
    succeeded = False
    try:
        await asyncio.to_thread(send, address, content)
        succeeded = True
    except Exception:
        logging.getLogger(__name__).warning('EQM notification email failed; check SMTP configuration')
    with factory() as db:
        d = db.scalar(select(Delivery).where(Delivery.id == delivery_id, Delivery.lease_token == lease).with_for_update())
        if not d:
            return
        d.attempts += 1; d.lease_token = None; d.lease_until = None
        d.email_state = 'sent' if succeeded else 'failed' if d.attempts >= 3 else 'retry'
        d.next_attempt_at = now()+timedelta(seconds=60*2**d.attempts)
        db.commit()


async def loop():
    while True:
        try:
            with SessionLocal() as db:
                collect(db, now())
                ids = db.scalars(select(Delivery.id).where(Delivery.email_state.in_(['pending', 'retry']),
                    Delivery.next_attempt_at <= now(), or_(Delivery.lease_until.is_(None), Delivery.lease_until <= now()))
                    .order_by(Delivery.id).limit(10)).all()
            for delivery_id in ids:
                await deliver_email(delivery_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger(__name__).warning('Notification dispatcher unavailable; retrying')
        await asyncio.sleep(15)


def start_worker():
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(loop())


async def stop_worker():
    global _task
    if _task:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
        _task = None
