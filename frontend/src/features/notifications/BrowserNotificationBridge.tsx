import {useEffect} from "react";
import {browserSupport, safeNotificationUrl, validCursor, type BrowserFeed} from "./browserNotifications";

type Api = <T>(path: string, options?: RequestInit) => Promise<T>;

export function BrowserNotificationBridge({api, userId}: {api: Api; userId: number}) {
  useEffect(() => {
    let stopped = false;
    let busy = false;
    let memoryCursor: number | null = null;
    const key = `eqm-notification-cursor:${userId}`;
    async function poll() {
      if (stopped || busy || browserSupport() || Notification.permission !== "granted") return;
      busy = true;
      async function collect() {
        if (stopped) return;
        let cursor = memoryCursor;
        try { cursor = validCursor(localStorage.getItem(key)) ?? cursor; } catch { /* Session-only fallback. */ }
        const result = await api<BrowserFeed>(`/notification-delivery/browser${cursor === null ? "" : `?after_id=${cursor}`}`);
        if (stopped) return;
        for (const alert of result.items) {
          if (cursor !== null && alert.id <= cursor) continue;
          try {
            const notice = new Notification(alert.title, {body: alert.body, tag: `eqm-${userId}-${alert.id}`});
            notice.onclick = () => { window.focus(); window.location.href = safeNotificationUrl(alert.url); notice.close(); };
          } catch { /* Some mobile browsers need Web Push; keep the server inbox. */ }
        }
        memoryCursor = result.cursor;
        try { localStorage.setItem(key, String(result.cursor)); } catch { /* Session-only fallback. */ }
      }
      try {
        if (navigator.locks) await navigator.locks.request(key, {ifAvailable: true}, async lock => { if (lock) await collect(); });
        else await collect();
      } catch { /* A failed poll never advances the cursor. */ }
      finally { busy = false; }
    }
    void poll();
    const timer = window.setInterval(() => void poll(), 15000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [api, userId]);
  return null;
}
