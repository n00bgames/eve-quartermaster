# Header event carousel

The header event card shows the nearest future scheduled calendar event available to your account. Hover over it to rotate through up to **five events**, once every **four seconds**. The event counter, countdown, location, registrations and expanded preview follow the displayed event. Click the main card to open that event's full briefing.

Use the previous/next arrow buttons to browse manually on desktop or touch devices. With focus in the widget, keyboard Left/Right arrows also browse and Enter activates the focused button. Keyboard focus pauses automatic rotation. The preview provides a Pause/Resume control; mouse Resume releases that button's focus to resume hover rotation. Browsers configured for reduced motion never rotate automatically. When neither mouse nor focus is inside the widget, it returns to the nearest event. No rotation occurs while the page is hidden.

Events are ordered by formup time (or start time when formup is absent), then start time and ID. The feed includes only `scheduled` events whose start is still in the future. Draft, cancelled, completed and in-progress entries are excluded. One event needs no carousel controls; an empty permitted schedule displays no card. Refresh is every 60 seconds, with countdown/expiry updates every 30 seconds. A failed refresh clears the widget until a successful refresh.

`GET /api/events/upcoming` requires authenticated Calendar access and returns at most five summaries with `Cache-Control: private, no-store`. Visibility is checked before the five-item limit, including across candidate pages. Existing corporation/alliance/invitation rules, private imported-copy permissions and structure/moon-plan restrictions apply. This introduces no new permission, ESI scope, dependency or database migration. The existing `/api/events/next` response is retained for other consumers.

This is a follow-up after 2.4.8, scheduled for the next numbered release. Matching API/frontend builds are required; the current Android wrapper loads the updated web interface from its configured server without a new APK. Synthetic component captures and validation provenance are in [the gallery](screenshots.md).
