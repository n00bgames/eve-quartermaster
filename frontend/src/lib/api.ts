import {ApiError,httpErrorMessage} from './apiErrors';
const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

function formatApiError(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const maybeMessage = (detail as { message?: unknown }).message;
    if (typeof maybeMessage === "string") return maybeMessage;
    const nestedDetail = (detail as { detail?: unknown }).detail;
    if (typeof nestedDetail === "string") return nestedDetail;
    return JSON.stringify(detail);
  }
  return "Request failed";
}

function requestTimeoutMs(path: string): number {
  if (path === "/commander/imports") return 60000;
  if (path === "/planetary-industry/resources/refresh") return 60000;
  if (path.startsWith("/intel-reports/")) return 90000;
  if (/^\/esi\/sync\/(?:characters\/all|character-skills\/all)\/[^/?]+/.test(path)) return 15000;
  if (path.startsWith("/quartermaster/assets-page?") && new URLSearchParams(path.split("?")[1]).get("all_records") === "true") return 120000;
  if (path.startsWith("/industry-reports") || path.startsWith("/inventory-reports")) return 120000;
  if (path === "/local-scans/color-settings" || path === "/d-scans/color-settings") return 120000;
  if (path === "/local-scans" || path === "/d-scans") return 120000;
  if (path.startsWith("/quartermaster-oversight")) return 180000;
  if (path.startsWith("/esi/sync/")) return 1800000;
  if (path.startsWith("/structures/tokens/")) return 120000;
  if (path.startsWith("/jump-clones/sync/")) return 300000;
  if (path.startsWith("/sde/import-status")) return 20000;
  if (path.startsWith("/app-update/")) return 5000;
  if (path.startsWith("/sde/import")) return 1800000;
  if (path.startsWith("/navigation/gatecheck")) return 180000;
  if (path.startsWith("/navigation/industrial-threat")) return 180000;
  if (path.startsWith("/navigation/pvp-intel")) return 180000;
  if (path.startsWith("/navigation/local-threat")) return 600000;
  if (path.startsWith("/navigation/jump-freighter")) return 180000;
  if (path.startsWith("/market/appraise")) return 180000;
  if (path.startsWith("/market/items/")) return 60000;
  if (path.startsWith("/doctrines/") && path.endsWith("/appraise")) return 180000;
  if (path.startsWith("/manufacturing/appraise")) return 180000;
  if (path.startsWith("/contracts/sync/")) return 180000;
  if (path.startsWith("/client-links/")) return 60000;
  if (path.startsWith("/mail/")) return 60000;
  return 20000;
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem("eq_access_token");
  const controller = new AbortController();
  const abortFromCaller = () => controller.abort();
  options?.signal?.addEventListener("abort", abortFromCaller, { once: true });
  if (options?.signal?.aborted) controller.abort();
  const timer = window.setTimeout(() => controller.abort(), requestTimeoutMs(path));
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      credentials: "include",
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options?.headers },
    });
    const contentType = response.headers.get("content-type") ?? "";
    const payload = contentType.includes("application/json") ? await response.json() : await response.text();
    if (!response.ok) throw new ApiError(response.status,httpErrorMessage(response.status,typeof payload==='string'?payload:payload?.detail??payload?.message??response.statusText));
    if (typeof payload === "string") throw new Error(`Unexpected non-JSON response from ${path}. Please retry shortly.`);
    return payload;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw new Error(`Request timed out while calling ${path}.`);
    throw err;
  } finally {
    window.clearTimeout(timer);
    options?.signal?.removeEventListener("abort", abortFromCaller);
  }
}

// File downloads bypass JSON parsing and never put authentication in a URL.
export async function downloadApiFile(path: string, filename: string): Promise<void> {
  const token=localStorage.getItem("eq_access_token");
  const controller=new AbortController();
  const timer=window.setTimeout(()=>controller.abort(),120000);
  try {
    const response=await fetch(`${API_BASE}${path}`,{credentials:"include",signal:controller.signal,headers:token?{Authorization:`Bearer ${token}`}:{}});
    if(!response.ok){const payload=await response.json().catch(()=>null);throw new Error(formatApiError(payload?.detail??`Download failed (${response.status})`));}
    const blob=await response.blob();
    const url=URL.createObjectURL(blob);const link=document.createElement("a");
    link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();
    window.setTimeout(()=>URL.revokeObjectURL(url),60000);
  } catch(error){if(error instanceof DOMException&&error.name==="AbortError")throw new Error("Export timed out. Try a narrower filter.");throw error;}
  finally{window.clearTimeout(timer);}
}
