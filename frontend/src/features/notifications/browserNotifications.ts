export type BrowserAlert = {id: number; source: string; title: string; body: string; url: string};
export type BrowserFeed = {cursor: number; items: BrowserAlert[]};

export function browserSupport(): string | null {
  if (!window.isSecureContext) return "Desktop notifications need HTTPS (or localhost). Use an HTTPS hostname on your LAN.";
  if (!("Notification" in window)) return "Desktop notifications are unavailable in this browser. Inbox and email still work.";
  return null;
}

export function validCursor(value: string | null): number | null {
  if (value === null || !/^\d+$/.test(value)) return null;
  const number = Number(value);
  return Number.isSafeInteger(number) && number >= 0 ? number : null;
}

export function safeNotificationUrl(value: string): string {
  // Source adapters return same-origin routes; never navigate to an alert-supplied host.
  return /^\/#(?:profile|characters|structures|events\/\d+)$/.test(value) ? value : "/#profile";
}
