# Import your EVE calendar

Open **Calendar & Events → Import from EVE calendar**. Choose one of your linked pilots, authorize **calendar read**, and select **Pre-import preview**. The EVE developer application must allow `esi-calendar.read_calendar_events.v1`. This optional consent never requests calendar-response permission or writes to EVE.

The preview shows up to 50 source events. Select up to 20 and **Load selected details**, then either:

- **Import selected as private drafts** to finish the metadata later.
- **Enrich & finalize** one event using EQM's normal event editor: type, dates, formup and destination, area and route notes, lead, doctrine, voice, audience, participant limits, roles and ship requirements, briefing and links. Scheduling still requires the normal formup location and validation.

Only the selected events are finalized. Fetching previews and details does not create EQM calendar events. Source dates are interpreted as UTC; the editor displays your local timezone. EVE markup becomes plain text. Previews expire after 30 minutes. **Next 50 EVE events** reads another page; finish your current selection first.

Copies are private to their importer by default, including private audit notices. No administrator or director browsing bypass exposes another account's private copies. To share, explicitly select **Use this event's selected EQM audience** during enrichment or in the previously imported list. The event's ordinary lifecycle, audience and section permissions then apply. Shared copies remain managed by their importer. Revoking sharing hides the copy from other users again. Sharing is a deliberate disclosure of that event's briefing and metadata.

Finalizing requires EQM's calendar event creation permission. Read previews are available to users with Calendar access and their own pilot's consent. The server verifies current ownership, sync opt-out, permissions, scope, selected source IDs and preview expiry before reads or finalization. New reads stop after consent is revoked. Finalized copies are EQM snapshots and remain until removed through EQM; this is not a continuous mirror or automatic deletion on ESI revocation.

EQM recognizes a previously imported source event across your own pilots and links to the existing copy. Repeating a bulk import does not overwrite edits. Use the normal event editor for later changes. Previews and imported-event references are account-private; source descriptions are not copied into shared server logs.

ESI exposes a character's visible calendar, which can include corporation and alliance events. There are no separate corporation/alliance calendar scopes or create/edit/delete-calendar endpoints in the current ESI specification. EQM does not send an RSVP or create events inside EVE. Reference: [CCP ESI specification](https://esi.evetech.net/meta/openapi.json).

Deploy API, worker and frontend together after migration `0113_notification_delivery`. This migration adds expiring preview and imported-copy mapping tables along with notification and moon-plan storage. Automated tests use synthetic ESI responses; a real pilot consent/import should be checked after operator application-scope configuration.
