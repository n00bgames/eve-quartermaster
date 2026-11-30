# Notifications and Undocked Reporter

EQM 2.4.8 adds opt-in browser and SMTP delivery for private undock reminders, existing structure timer alerts, calendar reminders and private messages. Configure **Profile → Notifications & undocked reporter**. Source preferences and rules are off until explicitly enabled. Every generated undock/calendar reminder also appears in the account's EQM inbox.

## Undocked rules

An account needs the **Undocked Reporter** section permission. Administrators can grant or revoke it independently. Rules target one of your linked characters or all your linked characters, with any ship, a specific SDE hull or an SDE ship class, a threshold of 0–10,080 minutes, and per-rule browser/email choices. There are at most 30 rules per account. Only that account can read, change or delete its rules; staff do not get access to someone else's tracking.

Tracking requires explicit read-only EVE consent for `esi-location.read_location.v1`, `esi-location.read_online.v1` and `esi-location.read_ship_type.v1`. Authorize the selected linked pilot from the reporter. This does not grant EVE write access, enroll Journey or record a route. A character with sync opted out cannot be enrolled. Losing ownership, scopes, a live token or the section permission stops collection and queued delivery.

The sampler starts timing at the first online, undocked observation. It checks about every 15 seconds, honoring ESI cache lifetimes. A station/structure docking response, an offline response, a hull change, an error or an observation gap over two minutes breaks continuity. Each rule produces one alert per observed undock episode. Pausing all applicable rules stops collection; re-enabling starts a new observation. A first observation is not proof of the actual undock instant, and brief dock/undock or logoff cycles between cached samples may be missed. Tethered and cloaked ships count as undocked; ESI does not expose that distinction here. Only current hull/timer state is stored, not system, station/structure coordinates, ship item ID or ship name.

## Other sources and permissions

- **Structures:** forwards the existing fuel/reinforcement notices already generated for that recipient. It preserves selected roles, Structures and Calendar section access, current source authorization and the existing timer generation. It neither scans enemy structures nor detects attacks. Dismissed, obsolete, inaccessible or expired reminders do not receive new external delivery. Manual moon-drill plans use the calendar source described below.
- **Calendar:** configurable 1–1,440-minute warning before an event's **start**. The default is events you created or RSVP'd to as going/maybe; “all events I can view” is an explicit option. It observes lifecycle, corporation/alliance/invitation audience and source-specific visibility. Rescheduling invalidates queued reminders for the old start time. Existing managed structure timers are excluded to avoid double notifications. Moon-drill plans retain their Structures and selected-role restrictions. No past event is backfilled as a new reminder.
- **Private messages:** only new, unread, non-deleted EQM PMs addressed to the account, with Profile permission. Alerts contain the subject, never the PM body. This is not EVE mail. Enabling a source does not flood the user with historical messages or structure notices.

Source permission, current ownership/audience and source state are checked when queuing, immediately before SMTP dispatch, and whenever browser or recent-delivery data is read. Changing delivery preferences suppresses queued channels. A delivered email or already displayed OS notification cannot be recalled. In-app private reminder/audit visibility also follows current source access; general Audit permission does not expose another account's undocked notices.

## Browser delivery

Use **Enable browser notifications** to request permission in a user gesture. This version requires an open authenticated EQM tab. The server keeps the timers independently, but browser suspension and background throttling can delay the tab's poll. The initial browser poll establishes a baseline rather than replaying old messages. A per-account cursor, notification tags and Web Locks where supported reduce duplicate alerts across tabs; browsers without shared locks/storage have a session-only fallback.

HTTPS is required except on localhost. A plain `http://192.168.x.x` LAN address is not an adequate browser notification origin. Unsupported browsers and Android WebViews retain the inbox/email options. Closed-browser delivery is **planned, not implemented**: see [Web Push plan](web-push-plan.md).

## SMTP setup

Email uses the existing operator configuration: `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, optional `SMTP_USERNAME` / `SMTP_PASSWORD`, and `SMTP_SSL`. Port 587 uses STARTTLS by default; set `SMTP_SSL=true` for implicit TLS, usually 465. Configure a real account email in Profile; SSO placeholder/invalid email addresses cannot be used. Credentials stay server-side and never appear in the preferences API. No SMTP installation or credentials are supplied by the feature.

Email is sent by the server even with all browser tabs closed. The outbox survives restarts, uses shared DB leases, and records pending/sent/retry/failed/skipped status. There are at most three delivery attempts; permission is rechecked on retry. Exception bodies and credentials are not logged. SMTP has no universal idempotent send operation: a crash after the relay accepts a message but before the receipt is committed can cause a repeated email. Timely expired notices are dropped rather than sent as stale warnings. The release tests use mocks and do not send real messages.

## Windows / LAN migration

No Windows service, Linux cron/systemd unit or local fixed IP is required by these additions. The two background dispatch loops start with the API; multiple API processes coordinate through DB leases and unique delivery keys. Keep the API running for collection and delivery. Apply migration **0113_notification_delivery** before starting matching API/worker/frontend builds.

For the existing EQM stack on Windows, Docker Desktop with WSL2/Linux containers preserves the application's PostgreSQL/Redis/RQ deployment assumptions. Back up the database and existing secrets/volumes, including token encryption and authentication keys. Set `FRONTEND_URL`, EVE's exact SSO callback and allowed CORS origins for the new host; preserve the public HTTPS hostname where possible. Do not change network addresses in source files. If SMTP runs on the Windows host while EQM is containerized, use a reachable host address such as `host.docker.internal`, not container-local `localhost`. Maintain a trusted HTTPS origin for browser notifications and future push subscriptions.

ESI has character calendar **read** and **RSVP** scopes, not event creation/editing or separate corporation/alliance calendar-write APIs. This release schedules EQM events only; it does not mirror them into EVE. [CCP's current ESI specification](https://esi.evetech.net/meta/openapi.json), [browser notification requirements](https://developer.mozilla.org/en-US/docs/Web/API/Notifications_API).
