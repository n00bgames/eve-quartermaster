# Moon-drill plans and calendar events

In **Structures → Moon-drill plans & calendar scheduling**, plan either **start the extraction** or **fracture the chunk / moon pop**. The refinery can still be anchoring or not yet online: a structure name and moon/location are sufficient; its ESI structure ID is optional.

Enter a local firing time, optionally a known chunk-ready time, a calendar briefing and the selected audience roles. EQM stores UTC. A fracture cannot be planned before the supplied chunk-ready time. EQM does not guess extraction duration, natural decay, fuel/power availability or actual online state, and it does not operate the drill in EVE.

Saving creates one linked mining event in EQM's Calendar. **Edit / reschedule** updates the same event; stale concurrent edits require a refresh. **Cancel plan** cancels it, and **Mark completed** completes it. These source-managed events are edited from Structures rather than independently in the calendar. Their next-event banner and calendar reminders follow the same current permission checks.

Creation requires Structures plus calendar event-creation permission. Only the owner manages the plan. Viewing requires both Structures and Calendar access and either ownership or a selected role; unselected staff get no automatic bypass. Leave all roles unchecked for owner only. Losing source-owner eligibility or a viewer's role/section access removes visibility and suppresses pending delivery.

Enable **Calendar event reminders** under Profile notifications to receive browser or SMTP reminders. For invited viewers, RSVP as going/maybe or explicitly choose the “all events I can view” notification option. Existing fuel/reinforcement alerts keep their own Structure timer preferences. [Notification setup](notification-delivery.md).

These are **EQM calendar events**, not EVE client events: ESI currently provides character calendar reads and RSVP updates but no event creation/editing operation or separate corporation/alliance calendar-write scope. Migration **0113_notification_delivery** is required.
