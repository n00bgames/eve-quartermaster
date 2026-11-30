import "./nextEventBanner.css";
import { CalendarClock, ChevronLeft, ChevronRight, MapPin, Pause, Play, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";

import { formatCountdown, formatDateTime, formatEveTime } from "../../lib/time";
import type { EventSummary } from "../../types/events";

type ApiClient = <T>(path: string, options?: RequestInit) => Promise<T>;
const ROTATION_MS = 4000;

export function NextEventBadge({ api, onOpen }: { api: ApiClient; onOpen: (eventId: number) => void }) {
  const [rows, setRows] = useState<EventSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [paused, setPaused] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [, setTick] = useState(0);
  const events = rows.filter(row => row.lifecycle_status === "scheduled" && Date.parse(row.start_at) >= Date.now()).slice(0, 5);
  const index = Math.max(0, events.findIndex(row => row.id === selectedId));
  const event = events[index];

  useEffect(() => {
    let active = true;
    const load = () => void api<EventSummary[]>("/events/upcoming")
      .then(value => { if (active) setRows(value); })
      .catch(() => { if (active) { setRows([]); setSelectedId(null); } });
    load();
    const refresh = window.setInterval(load, 60000);
    const tick = window.setInterval(() => setTick(value => value + 1), 30000);
    return () => { active = false; window.clearInterval(refresh); window.clearInterval(tick); };
  }, [api]);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReducedMotion(media.matches);
    update(); media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  // Depend on source rows, not the filtered array recreated on every render.
  useEffect(() => {
    if (!hovered || focused || paused || reducedMotion || rows.length < 2) return;
    const timer = window.setInterval(() => {
      if (document.hidden) return;
      const current = rows.filter(row => row.lifecycle_status === "scheduled" && Date.parse(row.start_at) >= Date.now()).slice(0, 5);
      if (current.length < 2) return;
      setSelectedId(id => current[(Math.max(0, current.findIndex(row => row.id === id)) + 1) % current.length].id);
    }, ROTATION_MS);
    return () => window.clearInterval(timer);
  }, [hovered, focused, paused, reducedMotion, rows]);

  useEffect(() => {
    if (!hovered && !focused) setSelectedId(null);
  }, [hovered, focused]);

  if (!event) return null;
  const time = event.formup_at || event.start_at;
  const location = event.formup_location;
  const systemName = location?.system_name || "Formup pending";
  const locationName = location?.location_name_snapshot || location?.location_name;
  const registrations = Object.values(event.registration_counts).reduce((total, count) => total + count, 0);
  const detailsId = `next-event-details-${event.id}`;
  const label = index === 0 ? "Next event" : "Upcoming event";
  const multiple = events.length > 1;
  const active = hovered || focused;
  const move = (direction: number) => setSelectedId(events[(index + direction + events.length) % events.length].id);

  return (
    <div className="next-event-shell" role="region" aria-roledescription="carousel" aria-label="Upcoming calendar events"
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocused(false); }}
      onKeyDown={e => {
        if (multiple && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { e.preventDefault(); move(e.key === "ArrowLeft" ? -1 : 1); }
      }}>
      <div className="next-event-banner">
        <button type="button" className="next-event-badge" aria-describedby={active ? detailsId : undefined}
          onClick={() => onOpen(event.id)} aria-label={`Open ${event.title}${multiple ? `, event ${index + 1} of ${events.length}` : ""}`}>
          <CalendarClock className="next-event-icon" size={18} />
          <span className="next-event-copy" aria-live="off">
            <small>{label}{multiple ? ` ${index + 1}/${events.length}` : ""} · {formatCountdown(time)}</small>
            <strong title={event.title}>{event.title}</strong>
          </span>
          <span className="next-event-location" title={systemName}><MapPin size={15} /><span>{systemName}</span></span>
        </button>
        {multiple && <div className="next-event-nav" role="group" aria-label="Browse upcoming events">
          <button type="button" aria-label="Previous scheduled event" onClick={() => move(-1)}><ChevronLeft size={17} /></button>
          <button type="button" aria-label="Next scheduled event" onClick={() => move(1)}><ChevronRight size={17} /></button>
        </div>}
      </div>
      <aside id={detailsId} className="next-event-popover" aria-label="Scheduled event preview">
        <span className="eyebrow">{label}{multiple ? ` ${index + 1} of ${events.length}` : ""} · {formatCountdown(time)}</span>
        <strong className="next-event-popover-title">{event.title}</strong>
        <div className="next-event-popover-facts">
          <div><CalendarClock size={17} /><span><small>{event.formup_at ? "Formup" : "Starts"}</small><b>{formatDateTime(time)}</b><em>{formatEveTime(time)}</em></span></div>
          <div><MapPin size={17} /><span><small>Location</small><b>{systemName}</b>{locationName && <em>{locationName}</em>}</span></div>
          <div><UsersRound size={17} /><span><small>Registered</small><b>{registrations}</b><em>{event.event_type}</em></span></div>
        </div>
        {multiple && <div className="next-event-rotation">
          <small>{reducedMotion ? "Automatic rotation off: reduced motion." : focused ? "Rotation pauses while controls have focus." : paused ? "Automatic rotation paused." : "Rotates every 4 seconds while hovered."}</small>
          {!reducedMotion && <button type="button" aria-label={paused ? "Resume event rotation" : "Pause event rotation"} aria-pressed={paused}
            onClick={e => { setPaused(value => !value); if (paused && e.detail > 0) e.currentTarget.blur(); }}>{paused ? <Play size={14} /> : <Pause size={14} />}{paused ? "Resume" : "Pause"}</button>}
        </div>}
        <small className="next-event-popover-hint">Click the event card to open its full briefing.{multiple ? " Use the arrows to browse." : ""}</small>
      </aside>
    </div>
  );
}
